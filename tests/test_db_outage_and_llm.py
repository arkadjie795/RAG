"""
Regression tests for Priority 3 (PostgreSQL outage handling without HTTP 500 or
answer fabrication) and Priority 4 (LLM provider configuration & error reporting).
"""
import json
from unittest.mock import MagicMock, patch
import psycopg2
import pytest
from fastapi.testclient import TestClient

from chatbot import api as api_module
from chatbot.config import ChatbotConfig, bot_config
from chatbot.llm_client import LLMClient
from config.database import DatabaseUnavailableError
from modules.retrieval.hybrid_search import HybridRetriever


def test_hybrid_retriever_raises_database_unavailable_on_operational_error(monkeypatch):
    retriever = HybridRetriever(embedder=MagicMock(generate_embeddings=lambda texts: [[0.1] * 384]))

    def boom():
        raise psycopg2.OperationalError("connection to server at '10.133.21.24', port 5433 failed: timeout expired")

    monkeypatch.setattr("modules.retrieval.hybrid_search.get_db_connection", boom)

    with pytest.raises(DatabaseUnavailableError):
        retriever.search("jumlah penduduk demak 2024", top_k=4)


def test_hybrid_retriever_preserves_dense_fallback_for_non_connection_errors(monkeypatch):
    retriever = HybridRetriever(embedder=MagicMock(generate_embeddings=lambda texts: [[0.1] * 384]))

    class BrokenQueryConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def cursor(self):
            raise ValueError("syntax error in tsquery")

    monkeypatch.setattr("modules.retrieval.hybrid_search.get_db_connection", lambda: BrokenQueryConn())
    expected = [{"chunk_id": "c1", "score": 0.9, "representasi_teks": "ok", "metadata": {}}]
    with patch("modules.storage.postgres_store.PostgresVectorStore.search_with_prefilter", return_value=expected) as mock_dense:
        res = retriever.search("jumlah penduduk", top_k=4)
        assert res == expected
        mock_dense.assert_called_once()


def test_api_chat_returns_503_without_fabricating_answer_on_db_outage(monkeypatch):
    client = TestClient(api_module.app)
    fake_bot = MagicMock()
    fake_bot.ask.side_effect = DatabaseUnavailableError("Layanan basis data statistik sedang tidak tersedia.")
    monkeypatch.setattr(api_module, "get_chatbot", lambda: fake_bot)

    resp = client.post("/api/chat", json={"message": "Berapa jumlah penduduk Kecamatan Demak tahun 2024?", "session_id": "s1"})
    assert resp.status_code == 503
    body = resp.json()
    assert "basis data statistik" in body["detail"].lower()
    assert "psycopg2" not in body["detail"].lower()
    assert "10.133.21.24" not in body["detail"]
    fake_bot.llm.generate.assert_not_called()


def test_api_chat_stream_emits_error_event_without_llm_call_on_db_outage(monkeypatch):
    client = TestClient(api_module.app)
    from chatbot.bot import BPSChatbot

    bot = object.__new__(BPSChatbot)
    bot.session_manager = MagicMock()
    bot.session_manager.get_or_create.return_value = MagicMock(history=[], format_for_prompt=lambda: "")
    bot._resolve_followup_query = lambda q, h: q
    bot.feeder = MagicMock()
    bot.feeder.feed_context.side_effect = DatabaseUnavailableError("Layanan basis data statistik sedang tidak tersedia.")
    bot.llm = MagicMock()

    monkeypatch.setattr(api_module, "get_chatbot", lambda: bot)

    resp = client.post("/api/chat/stream", json={"message": "Berapa jumlah penduduk Demak 2024?", "session_id": "s2"})
    assert resp.status_code == 200
    events = [
        json.loads(line[6:])
        for line in resp.text.splitlines()
        if line.startswith("data: ")
    ]
    assert any(ev.get("type") == "error" and ev.get("error_code") == "DB_UNAVAILABLE" for ev in events)
    assert not any(ev.get("type") == "token" for ev in events)
    bot.llm.stream_generate.assert_not_called()


def test_llm_config_defaults_and_env_override():
    cfg = ChatbotConfig(_env_file=None)
    assert cfg.LLM_PROVIDER == "gemini"
    assert cfg.GROQ_MODEL == "llama-3.1-8b-instant"
    assert ChatbotConfig(_env_file=None, LLM_PROVIDER="groq").LLM_PROVIDER == "groq"


def test_llm_client_explicit_missing_key_errors_and_groq_model_priority(monkeypatch):
    monkeypatch.setattr(bot_config, "GEMINI_API_KEY", None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    res_gem = LLMClient(provider="gemini").generate("halo", "sys")
    assert "Error Konfigurasi Gemini" in res_gem
    assert "Mode Simulasi" not in res_gem

    monkeypatch.setattr(bot_config, "GROQ_API_KEY", "fake_groq_key")
    monkeypatch.setattr(bot_config, "GROQ_MODEL", "llama-3.1-8b-instant")
    monkeypatch.setattr(bot_config, "GROQ_FALLBACK_MODELS", ["llama-3.3-70b-versatile"])

    # 1) Primary configured GROQ_MODEL tried first; if 404, falls back cleanly
    groq_client = LLMClient(provider="groq")
    calls = []

    def fake_post(url, headers=None, json=None):
        calls.append(json["model"])
        r = MagicMock()
        if json["model"] == "llama-3.1-8b-instant":
            r.status_code = 404
            r.text = "model not found"
        else:
            r.status_code = 200
            r.json.return_value = {"choices": [{"message": {"content": "OK from fallback"}}]}
        return r

    groq_client.client.post = fake_post
    assert groq_client.generate("test", "sys") == "OK from fallback"
    assert calls == ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"]

    # 2) 401 fails fast without cycling fallback models
    calls_401 = []

    def fake_post_401(url, headers=None, json=None):
        calls_401.append(json["model"])
        r = MagicMock()
        r.status_code = 401
        r.text = "Invalid API Key"
        return r

    groq_client.client.post = fake_post_401
    err_401 = groq_client.generate("test", "sys")
    assert "Error Kredensial Groq" in err_401
    assert len(calls_401) == 1

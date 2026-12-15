"""Unit tests for chat session hygiene: bounded DB loading and citation persistence."""
from datetime import datetime, timedelta
import json

from chatbot.bot import BPSChatbot
from chatbot.memory import ChatSession


class _FakeCursor:
    def __init__(self, rows=None):
        self._rows = list(rows or [])
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchall(self):
        return list(self._rows)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class _FakeConn:
    def __init__(self, rows=None):
        self.cursor_obj = _FakeCursor(rows)
        self.closed = False
        self.committed = False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_chat_session_load_from_db_limits_and_orders_chronologically(monkeypatch):
    t0 = datetime(2026, 12, 15, 10, 0, 0)
    # SQL uses ORDER BY created_at DESC, message_id DESC LIMIT %s, so DB yields newest-first.
    db_rows_desc = [
        ("assistant", "a3", [{"dokumen_sumber": "Pub 3"}], t0 + timedelta(seconds=3)),
        ("user", "u3", [], t0 + timedelta(seconds=2)),
        ("assistant", "a2", "[]", t0 + timedelta(seconds=1)),
        ("user", "u2", None, t0),
    ]
    fake_conn = _FakeConn(rows=db_rows_desc)
    monkeypatch.setattr(ChatSession, "_get_db_conn", lambda self: fake_conn)

    sess = ChatSession(session_id="sess_1", max_turns=2)

    assert len(fake_conn.cursor_obj.executed) == 1
    sql, params = fake_conn.cursor_obj.executed[0]
    normalized_sql = " ".join(sql.split()).lower()
    assert "order by created_at desc, message_id desc limit %s" in normalized_sql
    assert params == ("sess_1", 4)
    assert fake_conn.closed is True
    assert [m["content"] for m in sess.history] == ["u2", "a2", "u3", "a3"]
    assert sess.history[-1]["citations"] == [{"dokumen_sumber": "Pub 3"}]
    assert sess.history[0]["citations"] == []


def test_chat_session_zero_max_turns_skips_db_load(monkeypatch):
    calls = 0

    def _should_not_connect(self):
        nonlocal calls
        calls += 1
        return None

    monkeypatch.setattr(ChatSession, "_get_db_conn", _should_not_connect)

    sess = ChatSession(session_id="sess_zero", max_turns=0)

    assert sess.history == []
    assert calls == 0


def _make_stub_bot(citations):
    class _StubFeeder:
        def feed_context(self, **kwargs):
            return {
                "context_text": "Penduduk Demak 2024: 1.200.000",
                "chunks": [],
                "citations": citations,
                "total_retrieved": len(citations),
                "timings": {"search_ms": 1.0, "enrich_ms": 0.5, "total_ms": 1.5},
            }

    class _StubLLM:
        provider = "fake"

        def generate(self, prompt, system_prompt=None):
            return "Jawaban data"

        def stream_generate(self, prompt, system_prompt=None):
            yield "Jawaban "
            yield "stream"

    return BPSChatbot(feeder=_StubFeeder(), llm_client=_StubLLM(), warmup_background=False)


def test_ask_persists_citations_to_session(monkeypatch):
    fake_conn = _FakeConn(rows=[])
    monkeypatch.setattr(ChatSession, "_get_db_conn", lambda self: fake_conn)
    expected_citations = [{"dokumen_sumber": "Demak Dalam Angka 2024", "tahun": "2024"}]
    bot = _make_stub_bot(expected_citations)

    result = bot.ask("berapa penduduk demak 2024", session_id="sess_ask")

    assert result["citations"] == expected_citations
    sess = bot.session_manager.get_or_create("sess_ask")
    assert sess.history[-1]["role"] == "assistant"
    assert sess.history[-1]["citations"] == expected_citations
    insert_calls = [
        params for sql, params in fake_conn.cursor_obj.executed
        if "INSERT INTO chat_messages" in sql
    ]
    assert len(insert_calls) == 2
    assert json.loads(insert_calls[-1][3]) == expected_citations


def test_stream_ask_persists_citations_to_session(monkeypatch):
    fake_conn = _FakeConn(rows=[])
    monkeypatch.setattr(ChatSession, "_get_db_conn", lambda self: fake_conn)
    expected_citations = [{"dokumen_sumber": "Demak Dalam Angka 2024", "halaman": "120"}]
    bot = _make_stub_bot(expected_citations)

    events = list(bot.stream_ask("berapa penduduk demak 2024", session_id="sess_stream"))

    assert events[-1]["type"] == "done"
    sess = bot.session_manager.get_or_create("sess_stream")
    assert sess.history[-1]["role"] == "assistant"
    assert sess.history[-1]["citations"] == expected_citations
    insert_calls = [
        params for sql, params in fake_conn.cursor_obj.executed
        if "INSERT INTO chat_messages" in sql
    ]
    assert len(insert_calls) == 2
    assert json.loads(insert_calls[-1][3]) == expected_citations


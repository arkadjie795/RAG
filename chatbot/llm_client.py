"""
Unified LLM Client using HTTPX.
Zero extra heavy SDK requirements; seamlessly supports Google Gemini, OpenAI,
Groq, Ollama / Local LLM, and Mock/Dry-run modes.
"""
import os
import time
import httpx
from typing import Dict, List, Optional
from loguru import logger
from chatbot.config import bot_config


class LLMClient:
    """Unified client for invoking language models across multiple providers."""

    _GEMINI_BACKUPS = ("gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview")

    def __init__(self, provider: Optional[str] = None):
        self.provider = (provider or bot_config.LLM_PROVIDER).lower()
        self.client = httpx.Client(timeout=60.0)
        self._cooldown_until: Dict[str, float] = {}

    def _candidate_gemini_models(self, primary_model: Optional[str]) -> List[str]:
        """Builds ordered Gemini candidates, skipping models in active cooldown."""
        ordered: List[str] = []
        for m in (primary_model or "gemini-3.1-flash-lite", *self._GEMINI_BACKUPS):
            if m and m not in ordered:
                ordered.append(m)
        now = time.monotonic()
        active = [m for m in ordered if self._cooldown_until.get(m, 0.0) <= now]
        return active if active else ordered

    def _record_gemini_failure(self, model: str, status_code: Optional[int]) -> None:
        """Temporarily cools down rate-limited (429) or missing (404) models."""
        if status_code == 429:
            self._cooldown_until[model] = time.monotonic() + 60.0
        elif status_code == 404:
            self._cooldown_until[model] = time.monotonic() + 300.0

    def generate(self, prompt: str, system_prompt: str) -> str:
        """Dispatches generation request to the configured provider."""
        # Check if provider can run or needs fallback to mock
        if self.provider == "gemini":
            api_key = bot_config.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY")
            if not api_key:
                logger.error("[LLMClient] GEMINI_API_KEY is not set in environment.")
                return "[Error Konfigurasi Gemini]: GEMINI_API_KEY belum dikonfigurasi pada .env. Silakan atur API key atau set LLM_PROVIDER=mock untuk mode simulasi."
            return self._call_gemini(prompt, system_prompt, api_key)

        elif self.provider in ("openai", "groq", "ollama"):
            return self._call_openai_compatible(prompt, system_prompt)

        elif self.provider == "mock":
            return self._generate_mock(prompt, system_prompt, reason="Configured in MOCK mode")

        else:
            logger.error(f"[LLMClient] Unsupported LLM_PROVIDER '{self.provider}'.")
            return f"[Error Konfigurasi LLM]: Provider '{self.provider}' tidak dikenal. Pilihan valid: gemini, openai, groq, ollama, mock."

    def stream_generate(self, prompt: str, system_prompt: str):
        """Yields text tokens in real time from the configured provider."""
        if self.provider == "gemini":
            api_key = bot_config.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY")
            if not api_key:
                yield "[Error Konfigurasi Gemini]: GEMINI_API_KEY belum dikonfigurasi pada .env. Silakan atur API key atau set LLM_PROVIDER=mock untuk mode simulasi."
                return
            yield from self._stream_gemini(prompt, system_prompt, api_key)
        else:
            yield self.generate(prompt, system_prompt)

    def _stream_gemini(self, prompt: str, system_prompt: str, api_key: str):
        """Streams text chunks directly from Google Gemini REST SSE API."""
        import json
        candidates_to_try = self._candidate_gemini_models(bot_config.GEMINI_MODEL)

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        }

        for model in candidates_to_try:
            gen_config = {
                "temperature": bot_config.TEMPERATURE,
                "maxOutputTokens": bot_config.MAX_TOKENS
            }
            if "thinking" in model.lower():
                gen_config["thinkingConfig"] = {"thinkingBudget": 1024}

            payload = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "generationConfig": gen_config
            }

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent"
            try:
                with self.client.stream("POST", url, headers=headers, params={"alt": "sse"}, json=payload) as resp:
                    if resp.status_code == 200:
                        streamed_any = False
                        for line in resp.iter_lines():
                            if line.startswith("data: "):
                                data_str = line[6:].strip()
                                if not data_str:
                                    continue
                                try:
                                    d = json.loads(data_str)
                                    parts = d.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                                    for p in parts:
                                        t = p.get("text", "")
                                        if t and not p.get("thought", False):
                                            streamed_any = True
                                            yield t
                                except Exception:
                                    pass
                        if streamed_any:
                            return
                    else:
                        self._record_gemini_failure(model, resp.status_code)
                        logger.warning(f"[LLMClient Stream] Model {model} status {resp.status_code}. Retrying...")
            except Exception as e:
                logger.warning(f"[LLMClient Stream] Model {model} failed: {e}. Retrying...")

        # Fallback to non-streaming generate if stream failed
        yield self.generate(prompt, system_prompt)

    def _call_gemini(self, prompt: str, system_prompt: str, api_key: str) -> str:
        """Calls Google Gemini REST API with automatic resilient fallback."""
        candidates_to_try = self._candidate_gemini_models(bot_config.GEMINI_MODEL)

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        }

        last_error = None
        for model in candidates_to_try:
            gen_config = {
                "temperature": bot_config.TEMPERATURE,
                "maxOutputTokens": bot_config.MAX_TOKENS
            }
            # Only send thinkingConfig if the model specifically targets thinking
            if "thinking" in model.lower():
                gen_config["thinkingConfig"] = {"thinkingBudget": 1024}

            payload = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [{"text": prompt}]
                    }
                ],
                "systemInstruction": {
                    "parts": [{"text": system_prompt}]
                },
                "generationConfig": gen_config
            }

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                resp = self.client.post(url, headers=headers, params={"key": api_key}, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        cand = candidates[0]
                        finish_reason = cand.get("finishReason", "")
                        if finish_reason == "MAX_TOKENS":
                            logger.warning("[LLMClient] Model output reached MAX_TOKENS limit.")
                        text_parts = cand.get("content", {}).get("parts", [])
                        clean_parts = [p.get("text", "") for p in text_parts if not p.get("thought", False)]
                        if not clean_parts:
                            clean_parts = [p.get("text", "") for p in text_parts]
                        return "".join(clean_parts).strip()
                    return "Maaf, tidak ada tanggapan yang dihasilkan oleh model Gemini."
                else:
                    self._record_gemini_failure(model, resp.status_code)
                    last_error = f"{resp.status_code}: {resp.text[:120]}"
                    logger.warning(f"[LLMClient] Model '{model}' returned status {resp.status_code}. Trying next candidate...")
            except Exception as e:
                last_error = str(e)
                logger.warning(f"[LLMClient] Model '{model}' request failed ({e}). Trying next candidate...")

        logger.error(f"[LLMClient] All Gemini model attempts failed. Last error: {last_error}")
        return f"[Error Gemini API]: Semua model gagal merespons ({last_error}). Silakan periksa koneksi internet atau kuota API Key Anda."

    def _call_openai_compatible(self, prompt: str, system_prompt: str) -> str:
        """Invokes OpenAI, Groq, or Ollama via standard chat completions format with fallback models."""
        
        # Model candidates per provider (ordered by preference)
        groq_fallback_models = [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "llama3-8b-8192",
            "llama3-70b-8192",
            "gemma2-9b-it",
            "mixtral-8x7b-32768"
        ]
        
        if self.provider == "openai":
            base_url = bot_config.OPENAI_BASE_URL or "https://api.openai.com/v1"
            api_key = bot_config.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY")
            model = bot_config.OPENAI_MODEL
            model_candidates = [model]
        elif self.provider == "groq":
            base_url = "https://api.groq.com/openai/v1"
            api_key = bot_config.GROQ_API_KEY or os.getenv("GROQ_API_KEY")
            configured_fallbacks = getattr(bot_config, 'GROQ_FALLBACK_MODELS', None) or []
            model_candidates = list(dict.fromkeys(
                [m for m in [bot_config.GROQ_MODEL, *configured_fallbacks, *groq_fallback_models] if m]
            ))
        elif self.provider == "ollama":
            base_url = f"{bot_config.OLLAMA_BASE_URL}/v1"
            api_key = "ollama"
            model = bot_config.OLLAMA_MODEL
            model_candidates = [model]
        else:
            return f"[Error Konfigurasi LLM]: Provider '{self.provider}' tidak valid."

        if not api_key and self.provider != "ollama":
            logger.error(f"[LLMClient] Missing API key for provider '{self.provider}'.")
            return f"[Error Konfigurasi {self.provider.capitalize()}]: {self.provider.upper()}_API_KEY belum dikonfigurasi pada .env. Silakan atur API key atau set LLM_PROVIDER=mock untuk mode simulasi."

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }

        url = f"{base_url.rstrip('/')}/chat/completions"
        
        # Try each model candidate until one works
        last_error = None
        for model in model_candidates:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                "temperature": bot_config.TEMPERATURE,
                "max_tokens": bot_config.MAX_TOKENS
            }
            
            try:
                resp = self.client.post(url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        logger.info(f"[LLMClient] Successfully used model: {model}")
                        return choices[0].get("message", {}).get("content", "").strip()
                    return "Maaf, tidak ada teks jawaban yang dikembalikan provider."
                elif resp.status_code in (401, 403):
                    logger.error(f"[LLMClient] Authentication error for {self.provider} (HTTP {resp.status_code}).")
                    return f"[Error Kredensial {self.provider.capitalize()}]: API key tidak valid atau tidak memiliki izin (HTTP {resp.status_code})."
                elif resp.status_code in (404, 429):
                    logger.warning(f"[LLMClient] Model '{model}' returned HTTP {resp.status_code}. Trying next candidate...")
                    last_error = f"{resp.status_code}: {resp.text[:120]}"
                    continue
                else:
                    logger.error(f"[LLMClient] Provider '{self.provider}' model '{model}' returned HTTP {resp.status_code}: {resp.text}")
                    last_error = f"{resp.status_code}: {resp.text[:120]}"
                    continue
            except Exception as e:
                logger.warning(f"[LLMClient] Model '{model}' request failed: {e}. Trying next candidate...")
                last_error = str(e)
                continue
        
        # All candidates failed
        logger.error(f"[LLMClient] All model attempts failed for {self.provider}. Last error: {last_error}")
        return f"[Error {self.provider.capitalize()} API]: Semua model gagal merespons ({last_error}). Silakan periksa koneksi internet atau kuota API Key Anda."

    def _generate_mock(self, prompt: str, system_prompt: str, reason: str = "") -> str:
        """Returns a deterministic, formatted preview response for verification and tests."""
        logger.info(f"[LLMClient] Generating simulated response ({reason})")
        return (
            f"[Mode Simulasi / Dry-Run (Alasan: {reason})]\n\n"
            f"Halo! Saya adalah Sahabat Data BPS Kabupaten Demak. Permintaan Anda telah diterima dan "
            f"diproses melalui pipeline verifikasi data. Untuk mengaktifkan respon cerdas berbasis AI generatif, "
            f"silakan konfigurasikan API Key resmi pada berkas `.env`."
        )

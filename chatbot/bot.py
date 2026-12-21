"""
Master AI Chatbot Orchestrator for BPS Data Knowledge.
Coordinates RAG Feeding, Conversational Intelligence, Prompt Composition, LLM Invocation, and Citations.
"""
import re
import threading
import time
from typing import Optional, Dict, Any, List
from loguru import logger

from chatbot.config import bot_config
from chatbot.rag_feeder import RAGFeeder
from chatbot.llm_client import LLMClient
from chatbot.memory import SessionManager
from chatbot.prompt_templates import (
    BPS_SYSTEM_PROMPT,
    DATA_QUERY_PROMPT_TEMPLATE,
    CONVERSATIONAL_PROMPT_TEMPLATE
)


def is_conversational_or_greeting(text: str) -> bool:
    """
    Detects if a user message is a greeting, small talk, identity inquiry,
    or general conversational discussion that should bypass heavy vector database retrieval.
    """
    clean = text.lower().strip()
    clean_no_punct = re.sub(r"[^\w\s]", " ", clean)
    words = set(clean_no_punct.split())
    
    if not words:
        return True

    # Bot identity & courtesy inquiries
    conversational_signals = [
        "siapa kamu", "kamu siapa", "kamu apa", "siapa anda",
        "bisa bantu apa", "bisa apa", "kamu bisa apa", "apa yang bisa kamu lakukan",
        "apa kabar", "gimana kabarnya", "perkenalkan", "kenalan",
        "apa fungsi bps", "apa tugas bps", "apa itu bps", "apa kepanjangan bps",
        "terima kasih", "makasih", "matur nuwun", "thanks", "thank you",
        "sama sama", "sama-sama", "kembali"
    ]
    if any(p in clean for p in conversational_signals):
        return True

    # Real inquiries about people, leaders, institutions, or data MUST go to RAG
    inquiry_keywords = [
        "siapa", "kepala", "pimpinan", "pejabat", "kantor", "alamat", "berapa", "jumlah",
        "angka", "data statistik", "tabel", "grafik", "penduduk", "kemiskinan", "pdrb",
        "inflasi", "panen", "produksi", "ipm", "pengangguran", "ihk", "ntp", "kecamatan",
        "desa", "luas lahan", "garis kemiskinan", "padi", "sayur", "ikan", "daging", "ternak",
        "pangan", "pertanian"
    ]
    if any(k in clean for k in inquiry_keywords):
        return False

    # VAGUE QUERIES without specific entities → conversational (don't trigger heavy RAG)
    # Examples: "pertanyaan statistik di sini", "data di sini", "info ini", "bisa kasih data"
    vague_signals = [
        "pertanyaan statistik", "data di sini", "info di sini", "data ini",
        "bisa kasih data", "minta data", "minta info", "kasih tau", "kasih info",
        "beritahu", "tanya ini", "tanya soal"
    ]
    if any(p in clean for p in vague_signals):
        return True

    # Standalone greetings and courtesies
    single_word_signals = {
        "halo", "hai", "hei", "hi", "hello", "pagi", "siang", "sore", "malam",
        "assalamualaikum", "ok", "oke", "sip", "mantap", "keren", "siap"
    }
    if words.intersection(single_word_signals) and len(words) <= 3:
        return True

    # Short vague questions without specific entities (kecamatan, tahun, indikator)
    if len(words) <= 5:
        specific_entities = [
            "kecamatan", "tahun", "2024", "2023", "2022", "2021", "2020",
            "penduduk", "pdrb", "ipm", "kemiskinan", "inflasi", "padi", "produksi",
            "panen", "sekolah", "rumah sakit", "puskesmas"
        ]
        has_specific = any(e in clean for e in specific_entities)
        if not has_specific and len(words) <= 4:
            return True

    return False


class BPSChatbot:
    """
    Enterprise Chatbot for Badan Pusat Statistik (BPS) publications,
    powered by an automated RAG retrieval and tabular injection pipeline.
    Supports both natural conversational dialogue and strict data grounding.
    """

    def __init__(
        self,
        feeder: Optional[RAGFeeder] = None,
        llm_client: Optional[LLMClient] = None,
        warmup_background: bool = True
    ):
        self.feeder = feeder or RAGFeeder()
        self.llm = llm_client or LLMClient()
        self.session_manager = SessionManager()
        logger.info(f"BPS Chatbot initialized. Provider: '{self.llm.provider}'")

        if warmup_background:
            threading.Thread(target=self._async_warmup, daemon=True).start()

    def _async_warmup(self) -> None:
        """Pre-loads vector embedder weights asynchronously without blocking startup."""
        logger.debug("[BPSChatbot] Starting background warmup for vector embedder...")
        self.feeder.warm_up()
        logger.debug("[BPSChatbot] Background warmup completed.")

    def _resolve_followup_query(self, question: str, history: List[Dict[str, str]]) -> str:
        """
        Resolves conversational follow-up questions into an effective search query.
        """
        if not history:
            return question

        # If question is purely conversational or courtesy, do not rewrite with previous data topics
        if is_conversational_or_greeting(question):
            return question

        last_user_query = ""
        for msg in reversed(history):
            if msg.get("role") == "user":
                last_user_query = msg.get("content", "").strip()
                break

        if not last_user_query:
            return question

        ql = question.lower().strip()
        primary_topics = [
            'daging', 'ternak', 'unggas', 'sapi', 'kambing', 'potong', 'pemotongan', 'rph',
            'ikan', 'perikanan', 'pelelangan', 'tambak', 'nelayan', 'budidaya',
            'padi', 'beras', 'gabah', 'panen', 'pangan', 'panggan', 'pertanian',
            'sayur', 'hortikultura', 'cabai', 'bawang',
            'pendapatan', 'penghasilan', 'income', 'gaji', 'upah',
            'penduduk', 'kependudukan', 'kemiskinan', 'miskin',
            'sekolah', 'pendidikan', 'kesehatan', 'puskesmas',
            'kepala', 'pimpinan', 'pejabat', 'pimpinan bps', 'nama', 'profil', 'struktur', 'kantor', 'alamat'
        ]
        has_independent_topic = any(t in ql for t in primary_topics)
        if has_independent_topic:
            return question

        followup_signals = [
            "yang di", "kalo di", "kalau di", "kalo", "kalau", "bagaimana", "gimana",
            "ada gak", "ada tidak", "ada ga", "berapa", "tahun", "di tahun",
            "kecamatan", "ini", "itu", "tersebut", "nya"
        ]
        is_short = len(ql.split()) <= 7
        is_followup = any(s in ql for s in followup_signals) or is_short

        if not is_followup:
            return question

        year_match = re.search(r"\b(201[0-9]|202[0-9])\b", ql)
        new_year = year_match.group(1) if year_match else None

        kecamatans = [
            'mranggen', 'sayung', 'karangawen', 'guntur', 'bonang', 'wedung',
            'mijen', 'gajah', 'karanganyar', 'karangtengah', 'wonosalam',
            'dempet', 'kebonagung', 'demak'
        ]
        found_kec = None
        for k in kecamatans:
            if k in ql:
                found_kec = k
                break

        if new_year:
            prev_clean = re.sub(r"\b(201[0-9]|202[0-9])\b", "", last_user_query).strip()
            resolved = f"{prev_clean} tahun {new_year}"
        elif found_kec:
            resolved = f"{last_user_query} kecamatan {found_kec}"
        else:
            resolved = f"{last_user_query} {question}"

        logger.info(f"[BPSChatbot] Contextual follow-up resolved: '{question}' -> '{resolved}'")
        return resolved

    def ask(
        self,
        question: str,
        session_id: str = "default",
        daerah: Optional[str] = None,
        tahun: Optional[str] = None,
        kategori: Optional[str] = None,
        top_k: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Processes a user question with intelligent dual-mode routing.
        """
        question = question.strip()
        if not question:
            return {
                "answer": "Halo! Ada yang bisa saya bantu terkait informasi dan data statistik Kabupaten Demak?",
                "citations": [],
                "chunks": [],
                "session_id": session_id,
                "mode": "conversational",
                "type": "conversational"
            }

        session = self.session_manager.get_or_create(session_id)
        chat_history_str = session.format_for_prompt()

        # Check intent: Is this a greeting/smalltalk or a data query?
        if is_conversational_or_greeting(question):
            logger.info(f"[BPSChatbot] Routing '{question}' to Fast Conversational Mode.")
            prompt = CONVERSATIONAL_PROMPT_TEMPLATE.format(
                chat_history=chat_history_str,
                user_query=question
            )
            answer = self.llm.generate(prompt=prompt, system_prompt=BPS_SYSTEM_PROMPT)

            session.add_user_message(question)
            session.add_assistant_message(answer)

            return {
                "answer": answer,
                "citations": [],
                "chunks": [],
                "context_fed": "",
                "session_id": session_id,
                "mode": "conversational",
                "type": "conversational"
            }

        # Mode 2: Statistical Data Inquiry -> Feed data from RAG pipeline
        effective_query = self._resolve_followup_query(question, session.history)
        logger.info(f"[BPSChatbot] Routing '{question}' (Effective Query: '{effective_query}') to Grounded RAG Data Feeding Mode.")
        
        # Default top_k=3 for speed (was 5)
        effective_top_k = top_k if top_k else 3
        
        # === TIMING: feed_context ===
        t0 = time.perf_counter()
        rag_package = self.feeder.feed_context(
            query=effective_query,
            daerah=daerah,
            tahun=tahun,
            kategori=kategori,
            top_k=effective_top_k
        )
        t_feed = time.perf_counter() - t0
        logger.info(f"[TIMING] feeder.feed_context: {t_feed:.3f}s")

        context_str = rag_package["context_text"]
        citations = rag_package["citations"]
        chunks = rag_package["chunks"]

        prompt = DATA_QUERY_PROMPT_TEMPLATE.format(
            context=context_str,
            chat_history=chat_history_str,
            user_query=question
        )

        # === TIMING: LLM generate ===
        t0 = time.perf_counter()
        answer = self.llm.generate(
            prompt=prompt,
            system_prompt=BPS_SYSTEM_PROMPT
        )
        t_llm = time.perf_counter() - t0
        logger.info(f"[TIMING] LLM generate: {t_llm:.3f}s")

        session.add_user_message(question)
        session.add_assistant_message(answer, citations=citations)

        # Extract timing from rag_package
        timing_info = rag_package.get("timing", {})
        
        return {
            "answer": answer,
            "citations": citations,
            "chunks": chunks,
            "context_fed": context_str,
            "session_id": session_id,
            "mode": "rag_data",
            "type": "rag_data",
            "timing": {
                "feed_context_total": t_feed,
                "llm_generate": t_llm,
                "retrieve": timing_info.get("retrieve", 0),
                "link_lookup": timing_info.get("link_lookup", 0),
                "format_context": timing_info.get("format_context", 0)
            }
        }

    def stream_ask(
        self,
        question: str,
        session_id: str = "default",
        daerah: Optional[str] = None,
        tahun: Optional[str] = None,
        kategori: Optional[str] = None,
        top_k: Optional[int] = None
    ):
        """
        Processes a user question and yields streaming chunks:
        1. Yields initial metadata (mode, citations).
        2. Streams text tokens from LLM as they are generated.
        3. Persists conversation into PostgreSQL and yields completion marker.
        """
        question = question.strip()
        if not question:
            yield {
                "type": "done",
                "answer": "Halo! Ada yang bisa saya bantu terkait data statistik Kabupaten Demak?",
                "citations": [],
                "session_id": session_id
            }
            return

        session = self.session_manager.get_or_create(session_id)
        chat_history_str = session.format_for_prompt()

        if is_conversational_or_greeting(question):
            prompt = CONVERSATIONAL_PROMPT_TEMPLATE.format(
                chat_history=chat_history_str,
                user_query=question
            )
            yield {"type": "metadata", "mode": "conversational", "citations": []}
            full_answer_parts = []
            for token in self.llm.stream_generate(prompt=prompt, system_prompt=BPS_SYSTEM_PROMPT):
                full_answer_parts.append(token)
                yield {"type": "token", "token": token}

            full_answer = "".join(full_answer_parts).strip()
            session.add_user_message(question)
            session.add_assistant_message(full_answer)
            yield {
                "type": "done",
                "answer": full_answer,
                "citations": [],
                "session_id": session_id
            }
            return

        # RAG Data Mode
        yield {"type": "status", "message": "Mencari data statistik..."}

        from config.database import DatabaseUnavailableError
        effective_query = self._resolve_followup_query(question, session.history)
        try:
            rag_package = self.feeder.feed_context(
                query=effective_query,
                daerah=daerah,
                tahun=tahun,
                kategori=kategori,
                top_k=top_k
            )
        except DatabaseUnavailableError as exc:
            logger.error(f"[BPSChatbot] Streaming aborted — database unavailable: {exc}")
            yield {
                "type": "error",
                "error_code": "DB_UNAVAILABLE",
                "message": str(exc),
            }
            return
        context_str = rag_package["context_text"]
        citations = rag_package["citations"]
        timings = rag_package.get("timings")

        metadata_event = {
            "type": "metadata",
            "mode": "rag_data",
            "citations": citations,
            "total_references": len(citations)
        }
        if timings is not None:
            metadata_event["timings"] = timings
        yield metadata_event

        prompt = DATA_QUERY_PROMPT_TEMPLATE.format(
            context=context_str,
            chat_history=chat_history_str,
            user_query=question
        )

        full_answer_parts = []
        for token in self.llm.stream_generate(prompt=prompt, system_prompt=BPS_SYSTEM_PROMPT):
            full_answer_parts.append(token)
            yield {"type": "token", "token": token}

        full_answer = "".join(full_answer_parts).strip()
        session.add_user_message(question)
        session.add_assistant_message(full_answer, citations=citations)

        done_event = {
            "type": "done",
            "answer": full_answer,
            "citations": citations,
            "session_id": session_id
        }
        if timings is not None:
            done_event["timings"] = timings
        yield done_event

    def clear_memory(self, session_id: str = "default") -> None:
        """Resets the history of a specific session."""
        self.session_manager.clear_session(session_id)
        logger.info(f"Cleared memory for session: '{session_id}'")

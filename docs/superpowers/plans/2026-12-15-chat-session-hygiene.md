# Chat Session Hygiene & Citation Persistence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent public chat sessions from mixing across visitors, bound `ChatSession` DB loading with `LIMIT`, persist assistant `citations` into `chat_messages`, and wire the UI Reset button to backend session cleanup.

**Architecture:** Keep the existing `BPSChatbot` -> `SessionManager` -> `ChatSession` PostgreSQL flow and `DELETE /api/session/{session_id}` endpoint untouched in contract. Add a bounded `ORDER BY created_at DESC, message_id DESC LIMIT %s` query (reversed in Python to chronological order) in `chatbot/memory.py`, pass `citations` when recording assistant replies in `chatbot/bot.py`, and manage a per-browser `session_id` via a small pure-JS helper `frontend/src/lib/chatSession.js` consumed by `PublicChatView.vue` alongside `clearPublicChatSession()` in `frontend/src/lib/api.js`.

**Tech Stack:** Python 3.10+ / FastAPI / psycopg2 / pytest / Vue 3 (Vite) / Node built-in `node:test`.

**Spec:** User follow-up (2026-12-15): "Oke sekalian rapihkan" — implement the three session-hygiene fixes discussed: (1) unique per-browser `session_id` + backend reset, (2) `LIMIT` on `ChatSession._load_from_db()`, and (3) persist `citations` in `add_assistant_message()`.

## Global Constraints

- Keep `POST /api/chat`, `POST /api/chat/stream`, and `DELETE /api/session/{session_id}` contracts intact.
- Non-destructive DB access only: never drop, truncate, or alter existing chat history tables.
- Zero new Python or npm dependencies; frontend helpers must work on both `https://`/`localhost` and plain HTTP intranet (`http://10.133.21.24:8001`) where `crypto.randomUUID` may be undefined.
- Keep `ChatSession` graceful fallback when PostgreSQL is unavailable.

## File Structure

- Modify: `chatbot/memory.py` — bound `_load_from_db()` with `LIMIT` (`max_turns * 2`) and restore chronological order.
- Modify: `chatbot/bot.py` — pass `citations=citations` to `session.add_assistant_message()` in `ask()` and `stream_ask()`.
- Create: `frontend/src/lib/chatSession.js` — pure JS helper (`getOrCreatePublicSessionId`, `rotatePublicSessionId`) with safe UUID and storage fallbacks.
- Modify: `frontend/src/lib/api.js` — add `clearPublicChatSession(sessionId)` calling `DELETE /api/session/{sessionId}`.
- Modify: `frontend/src/views/public/PublicChatView.vue` — use per-browser `session_id` and call `clearPublicChatSession` + rotate ID on `clearChat()`.
- Create: `tests/test_chat_session_hygiene.py` — DB-free/LLM-free pytest unit tests for bounded DB loading, chronological ordering, citation persistence, and session reset endpoint.
- Create: `frontend/tests/chatSession.test.js` — `node --test` unit tests for `chatSession.js` and `clearPublicChatSession`.

## Review Focus

- `ORDER BY created_at DESC ... LIMIT %s` without reversing in Python would feed chat history backwards to the LLM -> test verifies `[oldest, ..., newest]` order in `session.history`.
- `max_turns <= 0` would produce `LIMIT 0` or an unnecessary query -> test verifies `max_turns=0` skips DB querying and keeps `history == []`.
- `citations` omitted in `ask()` or `stream_ask()` leaves `chat_messages.citations` empty -> test verifies both paths forward `citations` into `session.add_assistant_message()` and `_persist_message()`.
- `crypto.randomUUID` is unavailable on plain HTTP intranet origins or `localStorage` throws in restricted privacy mode -> JS test verifies fallback ID generation and in-memory fallback never throw.
- Clicking Reset while backend is unreachable must still clear local messages and rotate to a fresh `session_id` -> `clearChat()` catches `clearPublicChatSession` errors gracefully and rotates the local session ID.

---

### Task 1: Bound `ChatSession._load_from_db()` with `LIMIT` and preserve chronological order

**Files:**
- Modify: `chatbot/memory.py:39-70`
- Test: `tests/test_chat_session_hygiene.py`

**Interfaces:**
- Produces: `ChatSession._load_from_db() -> None` executes `SELECT role, content, citations, created_at FROM chat_messages WHERE session_id = %s ORDER BY created_at DESC, message_id DESC LIMIT %s;` with `(self.session_id, max_messages)` when `max_messages > 0`, reverses fetched rows so `self.history` is oldest-first, and skips DB query when `max_messages <= 0`.

- [ ] **Step 1: Write the failing tests**

```python
def test_chat_session_load_from_db_limits_and_orders_chronologically(monkeypatch):
    # DB returns newest-first (as ORDER BY DESC LIMIT returns); history must end oldest-first.
    ...
    assert [m["content"] for m in sess.history] == ["u2", "a2", "u3", "a3"]
    assert params == ("sess_1", 4)

def test_chat_session_zero_max_turns_skips_db_load(monkeypatch):
    ...
    assert sess.history == []
    assert connect_calls == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_chat_session_hygiene.py -v`
Expected: FAIL because `_load_from_db()` currently queries `ORDER BY created_at ASC` without `LIMIT`.

- [ ] **Step 3: Implement bounded reverse-then-chronological load in `chatbot/memory.py`**

Compute `max_messages = self.max_turns * 2`; return early if `max_messages <= 0`; query `ORDER BY created_at DESC, message_id DESC LIMIT %s` with `(self.session_id, max_messages)`; iterate `reversed(rows)` when populating `self.history`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_chat_session_hygiene.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_session_hygiene.py chatbot/memory.py
git commit -m "perf(memory): bound ChatSession DB history load with LIMIT"
```

### Task 2: Persist assistant `citations` in `BPSChatbot.ask()` and `stream_ask()`

**Files:**
- Modify: `chatbot/bot.py:239-241`
- Modify: `chatbot/bot.py:338-341`
- Test: `tests/test_chat_session_hygiene.py`

**Interfaces:**
- Consumes: `ChatSession.add_assistant_message(content: str, citations: Optional[List[Dict[str, Any]]] = None) -> None`.
- Produces: `BPSChatbot.ask()` and `BPSChatbot.stream_ask()` forward `citations=citations` to `session.add_assistant_message(...)` in `rag_data` mode; conversational mode continues passing no citations (`[]`).

- [ ] **Step 1: Write the failing tests**

```python
def test_ask_persists_citations_to_session(monkeypatch):
    ...
    assert persisted_calls[-1] == ("assistant", "Jawaban data", expected_citations)

def test_stream_ask_persists_citations_to_session(monkeypatch):
    ...
    assert persisted_calls[-1] == ("assistant", "Jawaban stream", expected_citations)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_chat_session_hygiene.py -v`
Expected: FAIL with assistant citations recorded as `[]`.

- [ ] **Step 3: Pass `citations=citations` in `chatbot/bot.py`**

Update both `session.add_assistant_message(answer, citations=citations)` in `ask()` and `session.add_assistant_message(full_answer, citations=citations)` in `stream_ask()`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_chat_session_hygiene.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_session_hygiene.py chatbot/bot.py
git commit -m "fix(chatbot): persist assistant citations in chat session history"
```

### Task 3: Per-browser unique `session_id` and backend reset in Public Chat UI

**Files:**
- Create: `frontend/src/lib/chatSession.js`
- Modify: `frontend/src/lib/api.js`
- Modify: `frontend/src/views/public/PublicChatView.vue`
- Create: `frontend/tests/chatSession.test.js`

**Interfaces:**
- Produces: `getOrCreatePublicSessionId(storage?, cryptoObj?) -> string` and `rotatePublicSessionId(storage?, cryptoObj?) -> string` in `frontend/src/lib/chatSession.js` using storage key `'bps_public_chat_session_id'` and prefix `'pub_'`.
- Produces: `clearPublicChatSession(sessionId: string) -> Promise<any>` in `frontend/src/lib/api.js` calling `DELETE /api/session/${encodeURIComponent(sessionId)}`.
- Produces: `PublicChatView.vue` keeps reactive/mutable `sessionId` initialized via `getOrCreatePublicSessionId()`, sends it in `payload.session_id`, and in `clearChat()` empties `messages`, rotates `sessionId` via `rotatePublicSessionId()`, and fires `clearPublicChatSession(previousId)` with non-fatal error handling.

- [ ] **Step 1: Write the failing JS tests**

```js
// frontend/tests/chatSession.test.js
test('getOrCreatePublicSessionId persists across calls and falls back without randomUUID', ...)
test('rotatePublicSessionId issues a new id and handles failing storage safely', ...)
```

- [ ] **Step 2: Run JS test to verify it fails**

Run: `node --test frontend/tests/chatSession.test.js`
Expected: FAIL (`Cannot find module '../src/lib/chatSession.js'`).

- [ ] **Step 3: Implement `chatSession.js`, `clearPublicChatSession`, and wire `PublicChatView.vue`**

Create `frontend/src/lib/chatSession.js`, add `clearPublicChatSession(sessionId)` to `frontend/src/lib/api.js`, and update `PublicChatView.vue` to use `sessionId` instead of `'public_web_session'`.

- [ ] **Step 4: Run JS test and verify it passes**

Run: `node --test frontend/tests/chatSession.test.js`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/chatSession.js frontend/src/lib/api.js frontend/src/views/public/PublicChatView.vue frontend/tests/chatSession.test.js
git commit -m "feat(chat): use per-browser public session_id and reset backend memory"
```

### Task 4: Verification, Changelog Update, and Push

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run Python test suite**

Run: `python -m pytest tests/test_chat_session_hygiene.py tests/test_chat_latency.py tests/test_chatbot_integration.py tests/test_backend_api_routers.py -v`
Expected: All tests PASS.

- [ ] **Step 2: Run JS tests and frontend build**

Run: `node --test frontend/tests/chatSession.test.js` and `cd frontend && npm run build`
Expected: All tests PASS and Vite build succeeds.

- [ ] **Step 3: Update `README.md` Changelog and push branch**

Add session-hygiene entries under `### 2026-12-15` in `README.md`, commit plan + changelog, and push `feat/chat-latency-optimization`.

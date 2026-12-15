"""Unit tests for chat session hygiene: bounded DB loading and citation persistence."""
from datetime import datetime, timedelta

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

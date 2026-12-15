import test from 'node:test';
import assert from 'node:assert/strict';

import {
  PUBLIC_SESSION_KEY,
  getOrCreatePublicSessionId,
  rotatePublicSessionId,
} from '../src/lib/chatSession.js';
import { clearPublicChatSession } from '../src/lib/api.js';

function makeMemoryStorage(initial = {}) {
  const store = new Map(Object.entries(initial));
  return {
    getItem(key) {
      return store.has(key) ? store.get(key) : null;
    },
    setItem(key, val) {
      store.set(key, String(val));
    },
  };
}

test('getOrCreatePublicSessionId persists across calls and uses pub_ prefix', () => {
  const storage = makeMemoryStorage();
  const id1 = getOrCreatePublicSessionId(storage, {
    randomUUID: () => '11111111-2222-4333-8444-555555555555',
  });
  const id2 = getOrCreatePublicSessionId(storage, {
    randomUUID: () => 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee',
  });

  assert.equal(id1, 'pub_11111111-2222-4333-8444-555555555555');
  assert.equal(id2, id1);
  assert.equal(storage.getItem(PUBLIC_SESSION_KEY), id1);
});

test('getOrCreatePublicSessionId falls back when randomUUID is unavailable (plain HTTP intranet)', () => {
  const storage = makeMemoryStorage();
  const id1 = getOrCreatePublicSessionId(storage, {});
  const id2 = getOrCreatePublicSessionId(storage, {});

  assert.match(id1, /^pub_[a-z0-9_-]+$/i);
  assert.equal(id2, id1);
});

test('rotatePublicSessionId issues a new id and handles failing storage safely', () => {
  const storage = makeMemoryStorage({ [PUBLIC_SESSION_KEY]: 'pub_old' });
  const rotated = rotatePublicSessionId(storage, {
    randomUUID: () => '99999999-8888-4777-8666-555555555555',
  });

  assert.equal(rotated, 'pub_99999999-8888-4777-8666-555555555555');
  assert.equal(storage.getItem(PUBLIC_SESSION_KEY), rotated);

  const brokenStorage = {
    getItem() {
      throw new Error('blocked');
    },
    setItem() {
      throw new Error('blocked');
    },
  };
  const fallback1 = getOrCreatePublicSessionId(brokenStorage, {});
  const fallback2 = rotatePublicSessionId(brokenStorage, {});
  assert.match(fallback1, /^pub_/);
  assert.match(fallback2, /^pub_/);
  assert.notEqual(fallback1, fallback2);
});

test('clearPublicChatSession sends DELETE request to /api/session/{sessionId}', async () => {
  const calls = [];
  const originalFetch = globalThis.fetch;
  const originalLocalStorage = globalThis.localStorage;
  globalThis.localStorage = makeMemoryStorage();
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    return {
      ok: true,
      json: async () => ({ status: 'success' }),
    };
  };

  try {
    const res = await clearPublicChatSession('pub_abc/123');
    assert.equal(res.status, 'success');
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/api/session/pub_abc%2F123');
    assert.equal(calls[0].options.method, 'DELETE');
  } finally {
    globalThis.fetch = originalFetch;
    globalThis.localStorage = originalLocalStorage;
  }
});

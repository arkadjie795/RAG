import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getAuditSummary,
  getAuditFindings,
  getAuditFindingDetail,
  triggerAuditRun,
  getAuditRunStatus,
  updateAuditFinding,
  getAuthorityRules,
  deleteAuthorityRule,
  resyncPublication,
  streamPublicChatMessage,
} from '../src/lib/api.js';

function makeMemoryStorage(initial = {}) {
  const store = new Map(Object.entries(initial));
  return {
    getItem(key) {
      return store.has(key) ? store.get(key) : null;
    },
    setItem(key, val) {
      store.set(key, String(val));
    },
    removeItem(key) {
      store.delete(key);
    },
  };
}

function withMockEnv({ token = 'bps_admin_test_token', withStorage = true } = {}, fn) {
  const calls = [];
  const originalFetch = globalThis.fetch;
  const originalLocalStorage = globalThis.localStorage;

  if (withStorage) {
    globalThis.localStorage = makeMemoryStorage(token ? { bps_admin_token: token } : {});
  } else {
    delete globalThis.localStorage;
  }

  globalThis.fetch = async (url, options = {}) => {
    calls.push({ url, options });
    return {
      ok: true,
      json: async () => ({ ok: true, url }),
    };
  };

  return Promise.resolve()
    .then(() => fn(calls))
    .finally(() => {
      globalThis.fetch = originalFetch;
      if (originalLocalStorage === undefined) {
        delete globalThis.localStorage;
      } else {
        globalThis.localStorage = originalLocalStorage;
      }
    });
}

test('getAuditSummary calls GET /api/audit/summary even without localStorage', async () => {
  await withMockEnv({ withStorage: false }, async (calls) => {
    const res = await getAuditSummary();
    assert.equal(res.ok, true);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/api/audit/summary');
  });
});

test('getAuditFindings builds expected query string and omits empty params', async () => {
  await withMockEnv({}, async (calls) => {
    await getAuditFindings({
      finding_type: 'CROSS_PUBLICATION',
      status: 'OPEN',
      severity: '',
      tahun: null,
      search: undefined,
      limit: 25,
      offset: 0,
    });
    assert.equal(calls.length, 1);
    assert.equal(
      calls[0].url,
      '/api/audit/findings?finding_type=CROSS_PUBLICATION&status=OPEN&limit=25&offset=0'
    );
  });
});

test('getAuditFindingDetail encodes findingId', async () => {
  await withMockEnv({}, async (calls) => {
    await getAuditFindingDetail('fnd/123');
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/api/audit/findings/fnd%2F123');
  });
});

test('triggerAuditRun posts to /api/audit/run with Bearer token and getAuditRunStatus polls status', async () => {
  await withMockEnv({ token: 'bps_admin_abc' }, async (calls) => {
    await triggerAuditRun();
    await getAuditRunStatus();
    assert.equal(calls.length, 2);
    assert.equal(calls[0].url, '/api/audit/run');
    assert.equal(calls[0].options.method, 'POST');
    assert.equal(calls[0].options.headers.Authorization, 'Bearer bps_admin_abc');
    assert.equal(calls[1].url, '/api/audit/run-status');
  });
});

test('updateAuditFinding sends PATCH with Bearer token and JSON body', async () => {
  await withMockEnv({ token: 'bps_admin_xyz' }, async (calls) => {
    const payload = {
      status: 'VERIFIED_REVISION',
      resolution_note: 'Gunakan angka revisi terbaru.',
      set_authority_side: 'B',
    };
    await updateAuditFinding('fnd_001', payload);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/api/audit/findings/fnd_001');
    assert.equal(calls[0].options.method, 'PATCH');
    assert.equal(calls[0].options.headers.Authorization, 'Bearer bps_admin_xyz');
    assert.deepEqual(JSON.parse(calls[0].options.body), payload);
  });
});

test('getAuthorityRules and deleteAuthorityRule hit /api/audit/authority-rules endpoints', async () => {
  await withMockEnv({ token: 'bps_admin_rule' }, async (calls) => {
    await getAuthorityRules(true);
    await deleteAuthorityRule('rule_abc');
    assert.equal(calls.length, 2);
    assert.equal(calls[0].url, '/api/audit/authority-rules?active_only=true');
    assert.equal(calls[1].url, '/api/audit/authority-rules/rule_abc');
    assert.equal(calls[1].options.method, 'DELETE');
    assert.equal(calls[1].options.headers.Authorization, 'Bearer bps_admin_rule');
  });
});

test('resyncPublication posts to /api/ingestion/resync/{id} with force_download and Bearer token', async () => {
  await withMockEnv({ token: 'bps_admin_sync' }, async (calls) => {
    await resyncPublication('pub_3321_01', true);
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/api/ingestion/resync/pub_3321_01?force_download=true');
    assert.equal(calls[0].options.method, 'POST');
    assert.equal(calls[0].options.headers.Authorization, 'Bearer bps_admin_sync');
    assert.deepEqual(JSON.parse(calls[0].options.body), { force_download: true });
  });
});

test('streamPublicChatMessage handles trailing SSE buffer without newline and HTTP 503 detail', async () => {
  const originalFetch = globalThis.fetch;
  const encoder = new TextEncoder();
  const sseChunk = encoder.encode('data: {"type":"token","token":"Halo Demak"}');
  let readCount = 0;
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    body: {
      getReader: () => ({
        read: async () => (readCount++ === 0 ? { done: false, value: sseChunk } : { done: true, value: undefined }),
      }),
    },
  });
  let received = '';
  try {
    await streamPublicChatMessage({ message: 'halo' }, (t) => { received += t; });
    assert.equal(received, 'Halo Demak');

    globalThis.fetch = async () => ({
      ok: false,
      status: 503,
      statusText: 'Service Unavailable',
      json: async () => ({ detail: 'Basis data offline sementara' }),
    });
    await assert.rejects(
      () => streamPublicChatMessage({ message: 'data' }),
      (err) => err.status === 503 && /Basis data offline sementara/.test(err.message)
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('streamPublicChatMessage throws meaningful error on SSE error event', async () => {
  const originalFetch = globalThis.fetch;
  const encoder = new TextEncoder();
  const sseChunks = [
    encoder.encode('data: {"type":"status","message":"Mencari data statistik..."}\n\n'),
    encoder.encode('data: {"type":"error","error_code":"DB_UNAVAILABLE","message":"Basis data offline"}\n\n'),
  ];
  let idx = 0;
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    body: {
      getReader: () => ({
        read: async () => (idx < sseChunks.length ? { done: false, value: sseChunks[idx++] } : { done: true, value: undefined }),
      }),
    },
  });
  try {
    await assert.rejects(
      () => streamPublicChatMessage({ message: 'test' }),
      /Basis data offline/
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

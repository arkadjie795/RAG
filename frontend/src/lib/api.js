/**
 * Centralized API Client for BPS Demak Portal (Public & Admin).
 * Automatically injects Bearer token for admin operations and handles CORS/proxies.
 */

const TOKEN_KEY = 'bps_admin_token';
const USER_KEY = 'bps_admin_user';

function getStorage() {
  return typeof localStorage !== 'undefined' ? localStorage : null;
}

export function getAuthToken() {
  try {
    return getStorage()?.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function setAuthSession(token, user) {
  try {
    const storage = getStorage();
    if (!storage) return;
    if (token) storage.setItem(TOKEN_KEY, token);
    if (user) storage.setItem(USER_KEY, JSON.stringify(user));
  } catch {
    // Ignore storage errors
  }
}

export function clearAuthSession() {
  try {
    const storage = getStorage();
    if (!storage) return;
    storage.removeItem(TOKEN_KEY);
    storage.removeItem(USER_KEY);
  } catch {
    // Ignore storage errors
  }
}

export function getCachedUser() {
  try {
    const raw = getStorage()?.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

async function request(endpoint, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {})
  };

  const token = getAuthToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(endpoint, {
    ...options,
    headers
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: response.statusText }));
    if (
      (response.status === 401 || response.status === 403) &&
      !endpoint.startsWith('/api/auth/') &&
      typeof window !== 'undefined' &&
      window.location?.pathname?.startsWith('/admin') &&
      !window.location.pathname.startsWith('/admin/login')
    ) {
      clearAuthSession();
      window.location.href = `/admin/login?error=session_expired&redirect=${encodeURIComponent(window.location.pathname)}`;
    }
    const err = new Error(errorBody.detail || errorBody.message || `HTTP ${response.status}`);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

// ==========================================
// PUBLIC CHAT API
// ==========================================

export async function sendPublicChatMessage(payload) {
  return request('/api/chat', {
    method: 'POST',
    body: JSON.stringify(payload)
  });
}

export async function clearPublicChatSession(sessionId) {
  return request(`/api/session/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE'
  });
}

export async function streamPublicChatMessage(payload, onChunk, onMetadata, onStatus) {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: response.statusText }));
    if (
      (response.status === 401 || response.status === 403) &&
      !endpoint.startsWith('/api/auth/') &&
      typeof window !== 'undefined' &&
      window.location?.pathname?.startsWith('/admin') &&
      !window.location.pathname.startsWith('/admin/login')
    ) {
      clearAuthSession();
      window.location.href = `/admin/login?error=session_expired&redirect=${encodeURIComponent(window.location.pathname)}`;
    }
    const err = new Error(errorBody.detail || errorBody.message || `HTTP ${response.status}`);
    err.status = response.status;
    throw err;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  const processLine = (line) => {
    const trimmed = line.trim();
    if (!trimmed.startsWith('data: ')) return;
    let parsed = null;
    try {
      parsed = JSON.parse(trimmed.slice(6));
    } catch (e) {
      console.warn('SSE parse error:', e);
    }
    if (parsed) {
      if (parsed.type === 'token' && onChunk) {
        onChunk(parsed.token);
      } else if (parsed.type === 'metadata' && onMetadata) {
        onMetadata(parsed);
      } else if (parsed.type === 'status' && onStatus) {
        onStatus(parsed.message ?? '');
      } else if (parsed.type === 'error') {
        throw new Error(parsed.message || 'Layanan basis data statistik sedang tidak tersedia.');
      }
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) {
      processLine(line);
    }
  }
  if (buffer && buffer.trim()) {
    processLine(buffer);
  }
}

// ==========================================
// AUTH & SIPETRA SSO API
// ==========================================

export async function checkAuthStatus() {
  return request('/api/auth/me');
}

export async function loginMockAdmin(username = 'admin_bps') {
  const res = await request('/api/auth/mock-login', {
    method: 'POST',
    body: JSON.stringify({ username })
  });
  if (res.access_token) {
    setAuthSession(res.access_token, res.user);
  }
  return res;
}

export async function getSipetraRedirectInfo() {
  return request('/api/auth/sipetra/redirect');
}

export async function logoutAdmin() {
  try {
    await request('/api/auth/logout', { method: 'POST' });
  } finally {
    clearAuthSession();
  }
}

// ==========================================
// INGESTION & SCRAPER HUB API
// ==========================================

export async function getIngestionStatus() {
  return request('/api/ingestion/status');
}

export async function triggerIngestionRun(mode = 'statis', maxPages = 2, pdfPath = null) {
  return request('/api/ingestion/run', {
    method: 'POST',
    body: JSON.stringify({ mode, max_pages: maxPages, pdf_path: pdfPath })
  });
}

export async function stopIngestionRun() {
  return request('/api/ingestion/stop', { method: 'POST' });
}

export async function resyncPublication(publicationId, forceDownload = true) {
  const force = Boolean(forceDownload);
  return request(`/api/ingestion/resync/${encodeURIComponent(publicationId)}?force_download=${force}`, {
    method: 'POST',
    body: JSON.stringify({ force_download: force })
  });
}

// ==========================================
// DATA EXPLORER & PROOF OF DATA API
// ==========================================

function buildCleanQuery(params = {}) {
  const cleaned = {};
  for (const [key, val] of Object.entries(params)) {
    if (val !== undefined && val !== null && val !== '' && val !== 'undefined' && val !== 'null') {
      cleaned[key] = val;
    }
  }
  const qs = new URLSearchParams(cleaned).toString();
  return qs ? `?${qs}` : '';
}

export async function getPublications(params = {}) {
  return request(`/api/data/publications${buildCleanQuery(params)}`);
}

export async function getPublicationTables(docId) {
  return request(`/api/data/publication/${encodeURIComponent(docId)}/tables`);
}

export async function verifyPublication(docId) {
  return request(`/api/data/publication/${encodeURIComponent(docId)}/verify`);
}

export async function getStatisticalTables(params = {}) {
  return request(`/api/data/tables${buildCleanQuery(params)}`);
}

export async function getBpsApiTables(params = {}) {
  return request(`/api/data/bps-tables${buildCleanQuery(params)}`);
}

export async function crossCheckBpsTable(tableId, params = {}) {
  return request(`/api/data/bps-tables/${encodeURIComponent(tableId)}/cross-check${buildCleanQuery(params)}`);
}

export async function getTableDetail(tableId) {
  return request(`/api/data/table/${encodeURIComponent(tableId)}`);
}

export async function getPublicationConversionPreview(docId) {
  return request(`/api/data/publication/${encodeURIComponent(docId)}/conversion-preview`);
}

export function getPublicationPdfUrl(docId) {
  return `/api/data/publication/${encodeURIComponent(docId)}/pdf`;
}

export function getTableCsvExportUrl(tableId) {
  return `/api/data/table/${encodeURIComponent(tableId)}/export`;
}

// ==========================================
// SYSTEM TELEMETRY & OBSERVABILITY API
// ==========================================

export async function getSystemHealth() {
  return request('/api/system/health');
}

export async function getVectorStats() {
  return request('/api/system/vector-stats');
}

export async function runSearchPlayground(query, daerah = null, tahun = null, topK = 4) {
  return request('/api/system/test-search', {
    method: 'POST',
    body: JSON.stringify({ query, daerah, tahun, top_k: topK })
  });
}

export async function getRecentLogs(lines = 60) {
  return request(`/api/system/logs?lines=${lines}`);
}

// ==========================================
// DATA CONSISTENCY & BLIND-SPOT AUDIT API
// ==========================================

export async function getAuditSummary() {
  return request('/api/audit/summary');
}

export async function getAuditFindings(params = {}) {
  return request(`/api/audit/findings${buildCleanQuery(params)}`);
}

export async function getAuditFindingDetail(findingId) {
  return request(`/api/audit/findings/${encodeURIComponent(findingId)}`);
}

export async function triggerAuditRun() {
  return request('/api/audit/run', { method: 'POST' });
}

export async function getAuditRunStatus() {
  return request('/api/audit/run-status');
}

export async function updateAuditFinding(findingId, payload) {
  return request(`/api/audit/findings/${encodeURIComponent(findingId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload)
  });
}

export async function getAuthorityRules(activeOnly = true) {
  return request(`/api/audit/authority-rules${buildCleanQuery({ active_only: activeOnly })}`);
}

export async function deleteAuthorityRule(ruleId) {
  return request(`/api/audit/authority-rules/${encodeURIComponent(ruleId)}`, {
    method: 'DELETE'
  });
}

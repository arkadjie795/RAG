/**
 * Per-browser public chat session identifier helper.
 * Keeps multi-turn context isolated per visitor while tolerating plain HTTP
 * intranet origins (where crypto.randomUUID may be unavailable) and blocked storage.
 */

export const PUBLIC_SESSION_KEY = 'bps_public_chat_session_id';

function resolveStorage(storage) {
  if (storage !== undefined) return storage;
  return typeof globalThis !== 'undefined' ? globalThis.localStorage : null;
}

function generateSessionId(cryptoObj) {
  const c = cryptoObj !== undefined
    ? cryptoObj
    : (typeof globalThis !== 'undefined' ? globalThis.crypto : null);

  if (c && typeof c.randomUUID === 'function') {
    return `pub_${c.randomUUID()}`;
  }
  const timePart = Date.now().toString(36);
  const randPart = Math.random().toString(36).slice(2, 10);
  return `pub_${timePart}_${randPart}`;
}

export function getOrCreatePublicSessionId(storage, cryptoObj) {
  const targetStorage = resolveStorage(storage);
  try {
    const existing = targetStorage?.getItem(PUBLIC_SESSION_KEY);
    if (existing && typeof existing === 'string') {
      return existing;
    }
  } catch {
    // Storage access may throw in restricted browsing modes; fall through to in-memory ID.
  }

  const nextId = generateSessionId(cryptoObj);
  try {
    targetStorage?.setItem(PUBLIC_SESSION_KEY, nextId);
  } catch {
    // Ignore persistence failure; caller still keeps the generated ID in memory.
  }
  return nextId;
}

export function rotatePublicSessionId(storage, cryptoObj) {
  const targetStorage = resolveStorage(storage);
  const nextId = generateSessionId(cryptoObj);
  try {
    targetStorage?.setItem(PUBLIC_SESSION_KEY, nextId);
  } catch {
    // Ignore persistence failure; caller still receives the rotated ID.
  }
  return nextId;
}

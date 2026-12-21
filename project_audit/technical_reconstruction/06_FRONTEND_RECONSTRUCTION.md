---

## U. Build Process

### U.1 Development
```bash
cd frontend
npm install
npm run dev          # Starts Vite dev server on port 5173
```

### U.2 Production Build
```bash
npm run build        # Outputs to frontend/dist/
```

**Build Process:**
1. Vite resolves Vue SFCs (`*.vue`)
2. Transpiles JS/TS with esbuild
3. Processes Tailwind via PostCSS
4. Generates hashed assets in `dist/assets/`
5. Outputs `index.html` with hashed asset references

### U.3 Production Deployment
```nginx
# Nginx config example
server {
  listen 80;
  root /var/www/frontend/dist;
  index index.html;
  
  location / {
    try_files $uri $uri/ /index.html;
  }
  
  location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
  }
}
```
---

## T. Configuration and Environment

### T.1 Vite Configuration
```javascript
// vite.config.js
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        secure: false
      }
    }
  }
})
```

### T.2 Environment Variables
| Variable | Default | Purpose |
|----------|---------|---------|
| `VITE_API_BASE` | `/api` | API base path (proxied) |
| `VITE_APP_TITLE` | `Sahabat Data BPS` | App title |

### T.3 Build Configuration
```json
// package.json scripts
{
  "dev": "vite",
  "build": "vite build",
  "preview": "vite preview"
}
```

**Build Output:** `frontend/dist/` with hashed assets
---

## S. Styling and Responsive Design

### S.1 Tailwind CSS Configuration
```javascript
// tailwind.config.js
module.exports = {
  content: ["./index.html", "./src/**/*.{vue,js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        slate: { ... },
        sky: { ... },
        emerald: { ... },
        indigo: { ... },
        orange: { ... },
        rose: { ... }
      }
    }
  },
  plugins: []
}
```

### S.2 Design System
| Aspect | Implementation |
|--------|----------------|
| **Colors** | Semantic Tailwind palette (slate, sky, emerald, indigo, orange, rose) |
| **Typography** | `font-sans`, `text-xs`/`text-sm`/`text-base`, `font-bold`/`font-black` |
| **Spacing** | Tailwind spacing scale (`p-4`, `gap-4`, `space-y-4`) |
| **Border Radius** | `rounded-xl`, `rounded-2xl`, `rounded-full` |
| **Shadows** | `shadow-xs`, `shadow-2xs`, `shadow-md` |
| **Transitions** | `transition`, `hover:`, `focus:` states |

### S.3 Responsive Breakpoints
| Breakpoint | Class Prefix | Usage |
|------------|--------------|-------|
| `< 640px` | (default) | Mobile-first |
| `≥ 640px` | `sm:` | Tablet |
| `≥ 768px` | `md:` | Small desktop |
| `≥ 1024px` | `lg:` | Large desktop |

**Responsive Patterns:**
```vue
<!-- Grid: 1 col mobile, 2 tablet, 3 desktop -->
<div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">

<!-- Flex: column mobile, row tablet -->
<div class="flex flex-col sm:flex-row items-center justify-between">

<!-- Text: smaller on mobile -->
<p class="text-xs sm:text-sm text-slate-500">
```
---

## R. Error Handling

### R.1 API Error Handling (api.js)
```javascript
if (!response.ok) {
  const errorBody = await response.json().catch(() => ({ detail: response.statusText }))
  throw new Error(errorBody.detail || errorBody.message || `HTTP ${response.status}`)
}
```

### R.2 Component-Level Error Handling
```vue
<template>
  <div v-if="errorMessage" class="bg-rose-50 border border-rose-200 rounded-2xl p-4">
    <AlertCircle class="w-5 h-5 text-rose-600" />
    <h4 class="text-xs font-black text-rose-900">Koneksi ke Basis Data PostgreSQL Terputus</h4>
    <button @click="refreshCurrentTab" class="px-3 py-1 bg-rose-700 text-white rounded-lg">
      <RefreshCw :class="{ 'animate-spin': isCurrentTabLoading }" /> Coba Hubungkan Lagi
    </button>
    <p class="text-xs text-rose-800">Pastikan perangkat terhubung ke VPN BPS (FortiClient)...</p>
    <div class="text-[11px] font-mono text-rose-700 bg-rose-100/70 px-2.5 py-1.5 rounded-lg break-all">
      Detail Error: {{ errorMessage }}
    </div>
  </div>
</template>
```

### R.3 Streaming Fallback
```javascript
try {
  await streamPublicChatMessage(payload, onChunk, onMetadata, onStatus)
} catch (streamErr) {
  console.warn('Streaming failed, fallback to standard POST:', streamErr)
  const res = await sendPublicChatMessage(payload)
  assistantMsg.content = res.data?.answer || 'Tidak ada respons...'
  assistantMsg.citations = res.data?.citations || []
}
```
---

## Q. Citation Rendering

### Q.1 Citation Accordion (PublicChatView.vue)
```vue
<div v-if="msg.citations && msg.citations.length > 0" class="mt-3 pt-3 border-t">
  <span class="text-[11px] font-bold text-slate-500 flex items-center space-x-1 mb-2">
    <BookOpen class="w-3.5 h-3.5 text-sky-600" />
    <span>{{ msg.citations.length }} Sumber Referensi Publikasi BPS:</span>
  </span>
  
  <div class="space-y-1.5">
    <div v-for="(cit, cIdx) in msg.citations" :key="cIdx" 
         class="bg-white border border-slate-200 p-2.5 rounded-lg text-xs hover:border-sky-300">
      <p class="font-bold text-sky-800">
        <a v-if="cit.link_publikasi" :href="cit.link_publikasi" target="_blank" rel="noopener">
          {{ cit.dokumen_sumber || cit.dokumen || 'Publikasi BPS Kabupaten Demak' }}
          <ExternalLink class="w-3 h-3 text-sky-500" />
        </a>
        <span v-else>{{ cit.dokumen_sumber || cit.dokumen }}</span>
        <span v-if="cit.tahun" class="font-normal text-slate-500">({{ cit.tahun }})</span>
      </p>
      <div class="flex items-center space-x-3 text-[11px] text-slate-500 mt-1">
        <span v-if="cit.halaman">Hal: <strong>{{ cit.halaman }}</strong></span>
        <span v-if="cit.judul_tabel" class="truncate">Tabel: <strong>{{ cit.judul_tabel }}</strong></span>
      </div>
      <a v-if="cit.link_publikasi" :href="cit.link_publikasi" target="_blank" class="inline-flex items-center space-x-1 mt-2 text-[11px] font-bold text-sky-600 hover:text-sky-800 hover:underline transition">
        <ExternalLink class="w-3 h-3" />
        <span>Buka di Situs Resmi BPS</span>
      </a>
    </div>
  </div>
</div>
```

**Citation Fields:**
| Field | Source | Display |
|-------|--------|---------|
| `dokumen_sumber` | Publication title | Primary label |
| `tahun` | Publication year | Parenthetical |
| `halaman` | Page number | "Hal: X" |
| `judul_tabel` | Table title | "Tabel: X" |
| `link_publikasi` | PDF URL | External link button |
---

## P. Streaming and SSE Client

### P.1 SSE Implementation
```javascript
// src/lib/api.js - streamPublicChatMessage
export async function streamPublicChatMessage(payload, onChunk, onMetadata, onStatus) {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()
    
    for (const line of lines) {
      const trimmed = line.trim()
      if (trimmed.startsWith('data: ')) {
        try {
          const parsed = JSON.parse(trimmed.slice(6))
          if (parsed.type === 'token' && onChunk) onChunk(parsed.token)
          else if (parsed.type === 'metadata' && onMetadata) onMetadata(parsed)
          else if (parsed.type === 'status' && onStatus) onStatus(parsed.message ?? '')
        } catch (e) { console.warn('SSE parse error:', e) }
      }
    }
  }
}
```

### P.2 Event Handling
| Event Type | Parsed Field | Handler | UI Update |
|------------|--------------|---------|-----------|
| `status` | `message` | `onStatus` | Loading text update |
| `metadata` | `citations`, `total_references`, `mode`, `timing` | `onMetadata` | Citations panel, mode badge |
| `token` | `token` | `onChunk` | Append to assistant message |
| `done` | Final answer | (implicit) | Complete streaming |
---

## O. Data Flow

### O.1 Public Chat Flow
```mermaid
sequenceDiagram
    participant User
    participant PublicChatView
    participant api.js
    participant Backend
    
    User->>PublicChatView: Types question + Enter
    PublicChatView->>PublicChatView: Add user message to UI
    PublicChatView->>api.js: streamPublicChatMessage(payload)
    api.js->>Backend: POST /api/chat/stream (SSE)
    Backend-->>api.js: SSE stream (status, metadata, token, done)
    api.js-->>PublicChatView: Callbacks (onChunk, onMetadata, onStatus)
    PublicChatView->>PublicChatView: Update assistant message in real-time
    PublicChatView->>PublicChatView: Render citations from metadata
```

### O.2 Ingestion Flow
```mermaid
sequenceDiagram
    participant Admin
    participant IngestionHubView
    participant api.js
    participant Backend
    
    Admin->>IngestionHubView: Clicks "Jalankan Batch 20"
    IngestionHubView->>api.js: triggerIngestionRun('statis', 2)
    api.js->>Backend: POST /api/ingestion/run
    Backend-->>api.js: { status: RUNNING, job_id }
    IngestionHubView->>IngestionHubView: Start 2.5s polling
    loop Every 2.5s
        IngestionHubView->>api.js: getIngestionStatus()
        api.js->>Backend: GET /api/ingestion/status
        Backend-->>api.js: { status, progress_pct, logs, ... }
        api.js-->>IngestionHubView: Updates jobState
    end
    Backend->>IngestionHubView: status=COMPLETED
```

### O.3 Data Explorer Flow
```mermaid
sequenceDiagram
    participant Admin
    participant DataExplorerView
    participant api.js
    participant Backend
    
    Admin->>DataExplorerView: Opens /admin/data
    DataExplorerView->>api.js: fetchPublications()
    api.js->>Backend: GET /api/data/publications
    Backend-->>api.js: { items, total, ... }
    api.js-->>DataExplorerView: Updates publications[]
    
    Admin->>DataExplorerView: Clicks publication row
    DataExplorerView->>api.js: fetchPublicationTables(docId)
    api.js->>Backend: GET /api/data/publication/{id}/tables
    Backend-->>api.js: { items: [...] }
    DataExplorerView->>DataExplorerView: Opens accordion with tables
```
---

## N. State Management

### N.1 Local Component State (Vue 3 Composition API)
- **Reactive Refs:** `ref()`, `shallowRef()` for primitives/objects
- **Computed:** `computed()` for derived state
- **No Vuex/Pinia:** Pure component-local state + `localStorage` persistence

### N.2 Persistent State (`localStorage`)
| Key | Purpose | TTL |
|-----|---------|-----|
| `bps_admin_token` | Admin auth token | None |
| `bps_admin_user` | Admin user object | None |
| `bps_public_chat_session_id` | Public chat session ID | None |

### N.3 Session Management
```javascript
// Public chat session
const sessionId = shallowRef(getOrCreatePublicSessionId())

// On clear chat
sessionId.value = rotatePublicSessionId()
await clearPublicChatSession(previousSessionId)
```
---

## M. Ingestion Interface

### M.1 Job Progress Tracking
```javascript
const jobState = ref({
  status: 'IDLE',           // IDLE, RUNNING, COMPLETED, FAILED, STOPPED
  progress_pct: 0,
  current_phase: 'Siap dijalankan',
  processed_items: 0,
  total_items: 0,
  elapsed_seconds: 0,
  logs: []
})
```

**Status Badge Styling:**
| Status | Color | Animation |
|--------|-------|-----------|
| IDLE | Slate | Static |
| RUNNING | Sky | Pulse animation |
| COMPLETED | Emerald | Static |
| FAILED | Red | Static |
| STOPPED | Amber | Static |

### M.2 Log Console
```vue
<div class="bg-slate-900 rounded-xl p-4 font-mono text-xs text-slate-300 max-h-56 overflow-y-auto space-y-1">
  <div v-for="(log, lIdx) in jobState.logs" :key="lIdx">
    {{ log }}
  </div>
</div>
```
- Timestamps: `[HH:MM:SS]` prefix
- Auto-scroll to bottom
- Max 50 lines retained
---

## K. Authentication UI

### K.1 AdminLoginView.vue
```vue
<template>
  <div class="min-h-screen flex items-center justify-center bg-slate-50">
    <div class="w-full max-w-md bg-white rounded-2xl shadow-xl p-8">
      <h2 class="text-2xl font-bold text-center mb-6">Login Admin BPS Demak</div>
      
      <!-- Mock Login -->
      <form @submit.prevent="handleMockLogin">
        <input v-model="username" placeholder="Username" />
        <button type="submit" :disabled="loading">Login (Mock)</button>
      </form>
      
      <!-- SIPETRA SSO -->
      <button @click="redirectToSipetra">
        <span>🔐</span> Login dengan SIPETRA SSO
      </button>
    </div>
  </div>
</template>
```

### K.2 SIPETRA OAuth2 Flow (Frontend)
```javascript
async function redirectToSipetra() {
  const res = await getSipetraRedirectInfo()
  window.location.href = res.auth_url
}

// OAuth2 callback handled by router guard:
// 1. User redirected to `/admin?token=bps_xxx`
// 2. router.beforeEach extracts `to.query.token`
// 2. Stores in localStorage, cleans URL
// 3. Redirects to intended admin page
```

---

## L. Admin Interface

### L.1 IngestionHubView.vue
**6 Ingestion Modes:**
| Mode | Button | API Call | Description |
|------|--------|----------|-------------|
| `statis` | "Jalankan Batch 20 Dokumen" | `triggerIngestionRun('statis', 2)` | 20 latest publications |
| `all` | "Jalankan Batch 100 Dokumen" | `triggerIngestionRun('all', 10)` | Deep historical crawl |
| `test` | "Uji Single Dokumen" | `triggerIngestionRun('test', 1)` | E2E validation |
| `api_statictable` | "Tarik Semua Tabel Statis API BPS" | `triggerIngestionRun('api_statictable', 27)` | 270 static tables |
| `api_dynamic` | "Tarik Semua Tabel Dinamis API BPS" | `triggerIngestionRun('api_dynamic', 23)` | 224 dynamic tables |
| `pdf` | (PDF path input) | `triggerIngestionRun('pdf', 1, pdfPath)` | Single PDF file |

**Progress Monitoring:**
- 2.5s polling interval via `setInterval`
- Real-time log streaming in terminal-style console
- Progress bar with phase description
- Sub-metrics: items processed, elapsed time, integrity badges

### L.2 DataExplorerView.vue
**3-Tab Architecture:**
| Tab | Component | Data Source | Key Features |
|-----|-----------|-------------|--------------|
| Publications | `PublicationsTab.vue` | `/api/data/publications` | Expandable rows, table preview, verify modal, PDF viewer |
| Indexed Tables | `IndexedTablesTab.vue` | `/api/data/tables` | Filters, pagination, Proof of Data drawer |
| BPS API Tables | `BpsApiTablesTab.vue` | `/api/data/bps-tables` | Taxonomy filters (menu/submenu/subsubmenu), cross-check modal |

**Shared Filter State:**
```javascript
const filterSearch = ref('')
const filterKecamatan = ref('')
const filterTahun = ref('')
const filterKategori = ref('')
// BPS API specific:
const filterApiSourceType = ref('')
const filterApiMenu = ref('')
const filterApiSubmenu = ref('')
const filterApiSubsubmenu = ref('')
```

### L.3 Modal System
| Modal | Trigger | Purpose |
|-------|---------|---------|
| `PublicationVerifyModal` | Verify button | File checksum, page count, extraction status |
| `ProofOfDataDrawer` | Table row click | Full table preview with formatted rows |
| `PublicationConversionModal` | Preview button | Narrative prose + table previews |
| `PublicationPdfModal` | View PDF button | Inline PDF viewer (iframe) |
| `TableCrossCheckModal` | Cross-check button | BPS API vs PDF table comparison |
| `PublicationPdfModal` | View PDF | Inline PDF streaming |
---

## J. API Client and Backend Integration

### J.1 api.js - Centralized Client
```javascript
// src/lib/api.js
const TOKEN_KEY = 'bps_admin_token'
const USER_KEY = 'bps_admin_user'

function getAuthToken() {
  return getStorage()?.getItem(TOKEN_KEY) || ''
}

async function request(endpoint, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...options.headers }
  const token = getAuthToken()
  if (token) headers['Authorization'] = `Bearer ${token}`
  
  const response = await fetch(endpoint, { ...options, headers })
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(errorBody.detail || errorBody.message || `HTTP ${response.status}`)
  }
  return response.json()
}
```

**Features:**
- **Auto-auth:** Injects Bearer token from `localStorage`
- **Error Handling:** Parses JSON error bodies, throws formatted errors
- **Endpoint Coverage:** 40+ functions covering all API endpoints
- **SSE Streaming:** Dedicated `streamPublicChatMessage` with `ReadableStream` parsing

### J.2 API Coverage

| Category | Functions | Endpoints |
|----------|-----------|-----------|
| **Public Chat** | 3 | `/api/chat`, `/api/chat/stream`, `/api/session/{id}` |
| **Auth & SSO** | 5 | `/api/auth/me`, `/api/auth/mock-login`, `/api/auth/sipetra/redirect`, `/api/auth/logout` |
| **Ingestion** | 5 | `/api/ingestion/status`, `/api/ingestion/run`, `/api/ingestion/stop`, `/api/ingestion/resync/{id}` |
| **Data Explorer** | 9 | `/api/data/publications`, `/api/data/tables`, `/api/data/bps-tables`, verification, preview, PDF |
| **System Telemetry** | 4 | `/api/system/health`, `/api/system/vector-stats`, `/api/system/test-search`, `/api/system/logs` |
| **Audit** | 7 | `/api/audit/summary`, `/api/audit/findings`, `/api/audit/run`, authority rules |
---

## I. Chat Session Management

### I.1 chatSession.js
```javascript
// src/lib/chatSession.js
export const PUBLIC_SESSION_KEY = 'bps_public_chat_session_id'

export function getOrCreatePublicSessionId(storage, cryptoObj) {
  const targetStorage = resolveStorage(storage)
  try {
    const existing = targetStorage?.getItem(PUBLIC_SESSION_KEY)
    if (existing) return existing
  } catch { /* fall through */ }
  
  const nextId = generateSessionId(cryptoObj)
  try { targetStorage?.setItem(PUBLIC_SESSION_KEY, nextId) } catch {}
  return nextId
}

function generateSessionId(cryptoObj) {
  if (cObj?.randomUUID) return `pub_${cObj.randomUUID()}`
  return `pub_${Date.now().toString(36)}_${Math.random().toString(36).slice(2,10)}`
}

export function rotatePublicSessionId(storage, cryptoObj) {
  const targetStorage = resolveStorage(storage)
  const nextId = generateSessionId(cryptoObj)
  try { targetStorage?.setItem(PUBLIC_SESSION_KEY, nextId) } catch {}
  return nextId
}
```

**Features:**
- **UUID Generation:** Uses `crypto.randomUUID()` with timestamp+random fallback
- **Persistence:** `localStorage` with graceful fallback to in-memory
- **Rotation:** `rotatePublicSessionId()` for new conversations
- **Cleanup:** `clearPublicChatSession()` calls DELETE `/api/session/{id}`

### I.2 Session Integration in Chat
```javascript
const sessionId = shallowRef(getOrCreatePublicSessionId())

// On new chat (clearChat)
sessionId.value = rotatePublicSessionId()
await clearPublicChatSession(previousSessionId)

// Payload includes session_id
const payload = {
  message: query,
  session_id: sessionId.value,
  daerah: selectedKecamatan.value || null,
  tahun: selectedTahun.value || null,
  top_k: 4
}
```
---

## H. Chat Interface (PublicChatView.vue)

### H.1 Message Rendering
```vue
<!-- Assistant Message -->
<div v-if="msg.role === 'assistant'" class="bg-slate-50 border border-slate-200">
  <div class="whitespace-pre-wrap">{{ msg.content }}</div>
  
  <!-- Citations Accordion -->
  <div v-if="msg.citations && msg.citations.length > 0">
    <span class="text-[11px] font-bold text-slate-500 flex items-center space-x-1 mb-2">
      <BookOpen class="w-3.5 h-3.5 text-sky-600" />
      <span>{{ msg.citations.length }} Sumber Referensi Publikasi BPS:</span>
    </span>
    
    <div class="space-y-1.5">
      <div v-for="(cit, cIdx) in msg.citations" :key="cIdx" 
           class="bg-white border border-slate-200 p-2.5 rounded-lg text-xs hover:border-sky-300">
        <p class="font-bold text-sky-800">
          <a v-if="cit.link_publikasi" :href="cit.link_publikasi" target="_blank" rel="noopener">
            {{ cit.dokumen_sumber || cit.dokumen || 'Publikasi BPS Kabupaten Demak' }}
            <ExternalLink class="w-3 h-3 text-sky-500" />
          </a>
          <span v-else>{{ cit.dokumen_sumber || cit.dokumen }}</span>
          <span v-if="cit.tahun" class="font-normal text-slate-500">({{ cit.tahun }})</span>
        </p>
        <div class="flex items-center space-x-3 text-[11px] text-slate-500 mt-1">
          <span v-if="cit.halaman">Hal: <strong>{{ cit.halaman }}</strong></span>
          <span v-if="cit.judul_tabel" class="truncate">Tabel: <strong>{{ cit.judul_tabel }}</strong></span>
        </div>
        <a v-if="cit.link_publikasi" :href="cit.link_publikasi" target="_blank" class="inline-flex items-center space-x-1 mt-2 text-[11px] font-bold text-sky-600 hover:text-sky-800 hover:underline transition">
          <ExternalLink class="w-3 h-3" />
          <span>Buka di Situs Resmi BPS</span>
        </a>
      </div>
    </div>
  </div>
</div>

<!-- User Message -->
<div v-if="msg.role === 'user'" class="bg-slate-900 text-white">
  {{ msg.content }}
</div>
```

### H.2 Streaming Implementation
```javascript
const response = await fetch('/api/chat/stream', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload)
})
const reader = response.body.getReader()
const decoder = new TextDecoder('utf-8')

while (true) {
  const { done, value } = await reader.read()
  if (done) break
  buffer += decoder.decode(value, { stream: true })
  // Parse SSE lines: "data: {...}"
  for (const line of lines) {
    if (line.startsWith('data: ')) {
      const parsed = JSON.parse(line.slice(6))
      if (parsed.type === 'token') onChunk(parsed.token)
      else if (parsed.type === 'metadata') onMetadata(parsed)
      else if (parsed.type === 'status') onStatus(parsed.message)
    }
  }
}
```

**Event Types:**
| Type | Payload | Handler |
|------|---------|---------|
| `status` | String message | Updates loading status text |
| `metadata` | `{ citations, total_references, mode, timings }` | Stores citations |
| `token` | String token | Appends to assistant message |
| `done` | Final answer | Completes streaming |
---

## G. Page and View Documentation

### G.1 PublicChatView.vue (`/src/views/public/PublicChatView.vue`)

**Purpose:** Main public statistical chatbot interface

**Key Features:**
1. **SSE Streaming Chat:** Real-time token streaming from `/api/chat/stream`
2. **Session Management:** `localStorage` session IDs with `crypto.randomUUID` fallback
3. **Filter Controls:** Kecamatan (14 options), Tahun (2018-2025)
4. **Quick Prompts:** 4 pre-defined statistical questions
4. **Citation Accordion:** Expandable sources with publication links
5. **Loading States:** Typing indicator with status messages
6. **Fallback:** Non-streaming POST to `/api/chat` if SSE fails

**State Management:**
```javascript
const messages = ref([])           // Chat history
const inputQuery = ref('')         // User input
const isLoading = ref(false)       // Loading state
const loadingStatus = shallowRef() // Status message
const sessionId = shallowRef()     // Session ID from chatSession.js
const selectedKecamatan = ref('')  // Filter: kecamatan
const selectedTahun = ref('')      // Filter: tahun
```

**SSE Streaming Flow:**
```javascript
await streamPublicChatMessage(
  payload,
  (token) => { assistantMsg.content += token },           // onChunk
  (meta) => { if (meta.citations) assistantMsg.citations = meta.citations }, // onMetadata
  (status) => { loadingStatus.value = status }            // onStatus
)
```

### G.2 AdminLoginView.vue

**Purpose:** Admin authentication entry point

**Features:**
1. **Mock Login:** Username input → POST `/api/auth/mock-login`
2. **SIPETRA SSO:** Button → redirect to `/api/auth/sipetra/redirect`
3. **Token Handling:** Stores `access_token` in `localStorage`
4. **Redirect:** Post-login redirect to `/admin/ingestion` (or `redirect` query)

### G.3 IngestionHubView.vue (`/admin/ingestion`)

**Purpose:** Ingestion control panel with real-time progress

**Features:**
1. **Database Stats Cards:** 4 cards (Publications, Tables, Chunks, Embedding Cache)
2. **Job Progress Monitor:** Status badge, progress bar, elapsed time, processed items
3. **Trigger Options Grid:** 6 mode cards (statis, all, test, api_statictable, api_dynamic, pdf)
4. **Job Logs Console:** Real-time log streaming with timestamps
5. **Auto-refresh:** Polls `/api/ingestion/status` every 2.5s

**State:**
```javascript
const jobState = ref({
  status: 'IDLE',           // IDLE, RUNNING, COMPLETED, FAILED, STOPPED
  progress_pct: 0,
  current_phase: 'Siap dijalankan',
  processed_items: 0,
  total_items: 0,
  elapsed_seconds: 0,
  logs: []
})
```

### G.4 DataExplorerView.vue (`/admin/data`)

**Purpose:** Three-tab data exploration interface

**Tabs:**
1. **Publications Tab:** PDF publications catalog with expandable table previews
2. **Indexed Tables Tab:** PDF-extracted statistical tables with filters
3. **BPS Web API Tables Tab:** Separated BPS Web API tables (static + dynamic)

**Shared Features:**
- Unified filter toolbar (search, kecamatan, tahun, kategori)
- Pagination (25 items/page)
- Debounced search (400ms)
- Expandable publication rows with table previews
- Modal integration: Verify, Conversion Preview, PDF Viewer, Proof of Data

**State (Key):**
```javascript
const activeTab = ref('publications')  // 'publications' | 'tables' | 'bps_api'
const publications = ref([])
const indexedTables = ref([])
const bpsApiTables = ref([])
const pubPage = ref(1), tablePage = ref(1), bpsTablePage = ref(1)
const pageSize = ref(25)
```

### G.5 Other Admin Views

| View | Purpose | Key API Calls |
|------|---------|---------------|
| `DataAuditView.vue` | Consistency audit findings | `/api/audit/*` |
| `VectorObservabilityView.vue` | Hybrid search playground, vector stats | `/api/system/test-search`, `/api/system/vector-stats` |
| `SystemLogsView.vue` | Real-time log viewer | `/api/system/logs`, `/api/system/health` |
---

## F. Component Architecture

### F.1 Layout Components

#### PublicLayout.vue
```vue
<!-- Wraps public portal (chat interface) -->
<template>
  <div class="min-h-screen bg-slate-50">
    <router-view />
  </div>
</template>
```

#### AdminLayout.vue
```vue
<!-- Wraps admin portal with sidebar/navigation -->
<template>
  <div class="min-h-screen bg-slate-50 flex">
    <!-- Sidebar Navigation -->
    <aside class="w-64 bg-white border-r border-slate-200">
      <nav class="p-4 space-y-2">
        <router-link to="/admin/ingestion" class="...">
          <Database class="w-5 h-5" /> Ingestion Hub
        </router-link>
        <router-link to="/admin/data" class="...">
          <Grid class="w-5 h-5" /> Data Explorer
        </router-link>
        <router-link to="/admin/audit" class="...">
          <FileText class="w-5 h-5" /> Data Audit
        </router-link>
        <router-link to="/admin/vector" class="...">
          <Layers class="w-5 h-5" /> Vector Observatory
        </router-link>
        <router-link to="/admin/logs" class="...">
          <Terminal class="w-5 h-5" /> System Logs
        </router-link>
      </nav>
    </aside>
    
    <!-- Main Content -->
    <main class="flex-1 p-6 overflow-auto">
      <router-view />
    </main>
  </div>
</template>
```

### F.2 View Components (8 Total)

| View | Path | Purpose | Key Features |
|------|------|---------|--------------|
| `PublicChatView.vue` | `/` | Public statistical chat | SSE streaming, citations, filters |
| `AdminLoginView.vue` | `/admin/login` | SIPETRA SSO + mock login | Token handover, redirect |
| `IngestionHubView.vue` | `/admin/ingestion` | Ingestion control panel | 6 modes, real-time progress, logs |
| `DataExplorerView.vue` | `/admin/data` | 3-tab data explorer | Publications, PDF tables, BPS API tables |
| `DataAuditView.vue` | `/admin/audit` | Consistency audit | Summary, findings, authority rules |
| `VectorObservabilityView.vue` | `/admin/vector` | Vector playground | Search playground, stats |
| `SystemLogsView.vue` | `/admin/logs` | Real-time logs | Log streaming, health |
| `AdminLoginView.vue` | `/admin/login` | Login page | Mock + SIPETRA SSO |
---

## D. Application Entry Point

### D.1 main.js
```javascript
// src/main.js
import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)
app.use(router)
app.mount('#app')
```

**Key Points:**
- Creates Vue app instance
- Registers Vue Router
- Mounts to `#app` element
- Loads global styles (`style.css` includes Tailwind)

### D.2 App.vue (Root)
```vue
<template>
  <div class="min-h-screen bg-slate-50 text-slate-800 flex flex-col font-sans">
    <router-view />
  </div>
</template>

<script setup>
// Master App Root
</script>
```

- Minimal root component
- Provides base styling container
- Renders current route via `<router-view>`

---

## E. Routing Architecture

### E.1 Route Configuration (`src/router.js`)

```javascript
// src/router.js
import { createRouter, createWebHistory } from 'vue-router'
import { getAuthToken } from './lib/api'

// Layouts
import PublicLayout from './layouts/PublicLayout.vue'
import AdminLayout from './layouts/AdminLayout.vue'

// Views
import PublicChatView from './views/public/PublicChatView.vue'
import AdminLoginView from './views/admin/AdminLoginView.vue'
import IngestionHubView from './views/admin/IngestionHubView.vue'
import DataExplorerView from './views/admin/DataExplorerView.vue'
import DataAuditView from './views/admin/DataAuditView.vue'
import VectorObservabilityView from './views/admin/VectorObservabilityView.vue'
import SystemLogsView from './views/admin/SystemLogsView.vue'

const routes = [
  // PUBLIC PORTAL
  {
    path: '/',
    component: PublicLayout,
    children: [
      { path: '', name: 'PublicChat', component: PublicChatView },
      { path: 'chat', redirect: '/' }
    ]
  },

  // ADMIN PORTAL
  {
    path: '/admin/login',
    name: 'AdminLogin',
    component: AdminLoginView,
    meta: { title: 'Login Admin & SSO SIPETRA' }
  },
  {
    path: '/admin',
    component: AdminLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/admin/ingestion' },
      { path: 'ingestion', name: 'AdminIngestion', component: IngestionHubView, meta: { title: 'Data Ingestion & Scraper Hub', requiresAuth: true } },
      { path: 'data', name: 'AdminDataExplorer', component: DataExplorerView, meta: { title: 'Publication & Data Explorer', requiresAuth: true } },
      { path: 'audit', name: 'AdminDataAudit', component: DataAuditView, meta: { title: 'Audit Konsistensi & Blind Spot', requiresAuth: true } },
      { path: 'vector', name: 'AdminVector', component: VectorObservabilityView, meta: { title: 'Vector Observability & Playground', requiresAuth: true } },
      { path: 'logs', name: 'AdminLogs', component: SystemLogsView, meta: { title: 'Realtime System Logs & Health', requiresAuth: true } }
    ]
  },

  // FALLBACK
  { path: '/:pathMatch(.*)*', redirect: '/' }
]
```

### E.2 Route Structure Summary

| Path | Layout | Component | Auth Required |
|------|--------|-----------|---------------|
| `/` | PublicLayout | PublicChatView | ❌ |
| `/chat` | PublicLayout | (redirect) | ❌ |
| `/admin/login` | (none) | AdminLoginView | ❌ |
| `/admin` | AdminLayout | (redirect) | ✅ |
| `/admin/ingestion` | AdminLayout | IngestionHubView | ✅ |
| `/admin/data` | AdminLayout | DataExplorerView | ✅ |
| `/admin/audit` | AdminLayout | DataAuditView | ✅ |
| `/admin/vector` | AdminLayout | VectorObservabilityView | ✅ |
| `/admin/logs` | AdminLayout | SystemLogsView | ✅ |
| `/*` | (fallback) | redirect to `/` | - |

### E.3 Navigation Guard (`router.beforeEach`)

```javascript
// Authentication & SSO token handling
router.beforeEach((to, from, next) => {
  // Set document title
  if (to.meta.title) document.title = `${to.meta.title} | BPS Demak`

  // Handle SIPETRA SSO token handover via URL query
  if (to.query && to.query.token) {
    localStorage.setItem('bps_admin_token', to.query.token)
    const cleanedQuery = { ...to.query }
    delete cleanedQuery.token
    return next({ path: to.path, query: cleanedQuery })
  }

  // Auth guard for protected routes
  const requiresAuth = to.matched.some(record => record.meta.requiresAuth)
  const token = getAuthToken()

  if (requiresAuth && !token) {
    return next({ path: '/admin/login', query: { redirect: to.fullPath } })
  }

  next()
})
```

**Key Features:**
1. **SIPETRA SSO Token Handover:** Handles `?token=` query param from OAuth2 callback
2. **Auth Guard:** Checks `meta.requiresAuth` on route records
3. **Token Source:** Uses `getAuthToken()` from `lib/api.js` (reads `localStorage`)
4. **Redirect Preservation:** Passes `redirect` query for post-login return
# Frontend Reconstruction Guide

**Project:** RAG BPS Demak — Sahabat Data BPS  
**Audit Date:** 2026-12-17  
**Status:** COMPLETE (based on actual source code verification)

---

## A. Frontend Overview

### A.1 Purpose
The frontend is a Vue 3 Single Page Application (SPA) serving as the user interface for Sahabat Data BPS. It provides two distinct portals: a public chat interface for statistical queries and an admin portal for data ingestion management and data exploration.

### A.2 Scope
- **Public Portal:** Statistical chatbot with streaming SSE responses
- **Admin Portal:** Ingestion control, data exploration, vector observability, audit views
- **Technology:** Vue 3, Vue Router 4, Tailwind CSS, Vite
- **Build Tool:** Vite with proxy to backend API

### A.3 Key Metrics (Verified)

| Metric | Value | Source |
|--------|-------|--------|
| Framework | Vue 3.5.42 | package.json |
| Router | Vue Router 4.6.4 | package.json |
| Styling | Tailwind CSS 3.4.17 | package.json |
| Icons | lucide-vue-next 1.0.0 | package.json |
| Build Tool | Vite 8.3.0 | package.json |
| Node Version | 18+ (implied) | vite.config.js |
| Pages/Views | 8 components | views/ |
| Components | 7+ sub-components | components/ |

---

## B. Technology Stack

### B.1 Core Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `vue` | ^3.5.42 | Core framework (Composition API) |
| `vue-router` | ^4.6.4 | Client-side routing |
| `lucide-vue-next` | ^1.0.0 | Icon library |
| `clsx` | ^2.1.1 | Conditional class utility |
| `tailwind-merge` | ^3.7.0 | Tailwind class merging |

### B.2 Dev Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `vite` | ^8.3.0 | Build tool & dev server |
| `@vitejs/plugin-vue` | ^6.0.8 | Vue SFC support |
| `tailwindcss` | ^3.4.17 | Utility-first CSS |
| `autoprefixer` | ^10.6.1 | CSS vendor prefixes |
| `postcss` | ^8.5.28 | CSS processing |

### B.3 Browser Support
- Modern browsers with ES2020+ support
- Uses `crypto.randomUUID` with fallback for session IDs
- Requires `localStorage` availability
- SSE streaming via `fetch` + `ReadableStream`

---

## C. Directory Structure

```
frontend/
├── index.html                    # Entry HTML
├── package.json                  # Dependencies & scripts
├── vite.config.js               # Vite config with API proxy
├── postcss.config.js            # PostCSS config
├── tailwind.config.js           # Tailwind config
├── src/
│   ├── main.js                  # App entry point
│   ├── App.vue                  # Root component
│   ├── router.js                # Vue Router + auth guards
│   ├── style.css                # Global styles + Tailwind imports
│   ├── lib/
│   │   ├── api.js              # Centralized API client
│   │   └── chatSession.js      # Public chat session helper
│   ├── layouts/
│   │   ├── PublicLayout.vue    # Public portal layout
│   │   └── AdminLayout.vue     # Admin portal layout
│   ├── views/
│   │   ├── public/
│   │   │   └── PublicChatView.vue      # Public chat interface
│   │   └── admin/
│   │       ├── AdminLoginView.vue      # Admin login page
│   │       ├── IngestionHubView.vue    # Ingestion control panel
│   │       ├── DataExplorerView.vue    # Data exploration (3 tabs)
│   │       ├── DataAuditView.vue       # Audit consistency view
│   │       ├── VectorObservabilityView.vue  # Vector playground
│   │       └── SystemLogsView.vue      # System logs view
│   └── components/
│       └── admin/
│           └── data-explorer/
│               ├── PublicationsTab.vue      # Publications catalog
│               ├── IndexedTablesTab.vue     # PDF-extracted tables
│               ├── BpsApiTablesTab.vue      # BPS Web API tables
│               ├── PublicationVerifyModal.vue
│               ├── ProofOfDataDrawer.vue
│               ├── PublicationConversionModal.vue
│               ├── PublicationPdfModal.vue
│               ├── TableCrossCheckModal.vue
│               └── PublicationsTab.vue
├── vite.config.js
└── .env.example (if exists)
```
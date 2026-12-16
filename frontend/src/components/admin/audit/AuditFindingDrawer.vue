<script setup>
import { ref, computed, watch } from 'vue'
import {
  X,
  FileText,
  RefreshCw,
  AlertCircle,
  AlertTriangle,
  ShieldCheck,
  CheckCircle2,
  MessageSquareWarning,
  ArrowRightLeft,
  Save,
  Sparkles,
  BookOpen
} from 'lucide-vue-next'
import {
  FINDING_STATUS_META,
  getTypeMeta,
  getStatusMeta,
  getSeverityMeta,
  isPdfDocument,
  formatAuditTimestamp
} from '../../../lib/auditDisplay'

const props = defineProps({
  open: { type: Boolean, default: false },
  isLoading: { type: Boolean, default: false },
  finding: { type: Object, default: null },
  errorMessage: { type: String, default: '' },
  isSaving: { type: Boolean, default: false },
  saveError: { type: String, default: '' },
  saveSuccess: { type: String, default: '' },
  isResyncing: { type: Boolean, default: false },
  resyncTargetDocId: { type: String, default: '' },
  resyncStatus: { type: Object, default: null }
})

const emit = defineEmits(['close', 'save-triage', 'view-pdf', 'resync-publication'])

const statusInput = ref('OPEN')
const noteInput = ref('')
const authoritySideInput = ref('')

watch(
  () => [props.open, props.finding?.finding_id, props.finding?.status, props.finding?.resolution_note],
  () => {
    if (!props.finding) return
    statusInput.value = props.finding.status || 'OPEN'
    noteInput.value = props.finding.resolution_note || ''
    authoritySideInput.value = ''
  },
  { immediate: true }
)

watch(statusInput, (nextStatus) => {
  if (nextStatus !== 'VERIFIED_REVISION') {
    authoritySideInput.value = ''
  }
})

const typeMeta = computed(() => getTypeMeta(props.finding?.finding_type))
const statusMeta = computed(() => getStatusMeta(props.finding?.status))
const severityMeta = computed(() => getSeverityMeta(props.finding?.severity))

const comparisonSides = computed(() => {
  const f = props.finding
  if (!f) return []

  const ctx = f.table_context || {}
  const sides = []

  if (f.doc_id_a || f.table_id_a || f.value_a !== null && f.value_a !== undefined || ctx.side_a) {
    sides.push({
      key: 'A',
      badge: f.finding_type === 'PDF_VS_API' ? 'Sisi A (PDF Publikasi)' : 'Publikasi / Tabel A',
      docId: f.doc_id_a,
      docTitle: f.doc_title_a || ctx.side_a?.doc_title || 'Dokumen A',
      halaman: f.halaman_a ?? ctx.side_a?.halaman,
      tableId: f.table_id_a,
      tableNumber: f.table_number_a || ctx.side_a?.table_number,
      tableTitle: f.table_title_a || ctx.side_a?.table_title,
      value: f.value_a,
      context: ctx.side_a || null
    })
  }

  if (f.doc_id_b || f.table_id_b || (f.value_b !== null && f.value_b !== undefined) || ctx.side_b) {
    const isApiSideB = !isPdfDocument(f.doc_id_b, ctx.side_b)
    sides.push({
      key: 'B',
      badge: isApiSideB ? 'Sisi B (Web API BPS)' : 'Publikasi / Tabel B',
      docId: f.doc_id_b,
      docTitle: f.doc_title_b || ctx.side_b?.doc_title || 'Dokumen B',
      halaman: f.halaman_b ?? ctx.side_b?.halaman,
      tableId: f.table_id_b,
      tableNumber: f.table_number_b || ctx.side_b?.table_number,
      tableTitle: f.table_title_b || ctx.side_b?.table_title,
      value: f.value_b,
      context: ctx.side_b || null
    })
  }

  return sides
})

function extractPreviewTable(sideContext) {
  if (!sideContext) return { headers: [], rows: [], usingMatched: false }
  const matched = Array.isArray(sideContext.matched_rows) ? sideContext.matched_rows : []
  const preview = Array.isArray(sideContext.preview_rows) ? sideContext.preview_rows : []
  const rawRows = matched.length > 0 ? matched : preview.slice(0, 6)
  const kolom = Array.isArray(sideContext.kolom) ? sideContext.kolom : []

  let headers = kolom
  if (headers.length === 0 && rawRows.length > 0 && rawRows[0] && typeof rawRows[0] === 'object' && !Array.isArray(rawRows[0])) {
    headers = Object.keys(rawRows[0])
  }

  const rows = rawRows.map((row) => {
    if (Array.isArray(row)) {
      return row.map((v) => (v === null || v === undefined || v === '' ? '-' : String(v)))
    }
    if (row && typeof row === 'object') {
      const keys = headers.length > 0 ? headers : Object.keys(row)
      return keys.map((k) => {
        const v = row[k]
        return v === null || v === undefined || v === '' ? '-' : String(v)
      })
    }
    return [String(row ?? '-')]
  })

  return {
    headers: headers.length > 0 ? headers : (rows[0] ? rows[0].map((_, idx) => `Kolom ${idx + 1}`) : []),
    rows,
    usingMatched: matched.length > 0
  }
}

function submitTriage() {
  if (!props.finding?.finding_id) return
  emit('save-triage', {
    findingId: props.finding.finding_id,
    status: statusInput.value,
    resolution_note: noteInput.value,
    set_authority_side:
      statusInput.value === 'VERIFIED_REVISION' && (authoritySideInput.value === 'A' || authoritySideInput.value === 'B')
        ? authoritySideInput.value
        : null
  })
}

function submitQuickAuthority(sideKey) {
  if (!props.finding?.finding_id) return
  statusInput.value = 'VERIFIED_REVISION'
  authoritySideInput.value = sideKey
  emit('save-triage', {
    findingId: props.finding.finding_id,
    status: 'VERIFIED_REVISION',
    resolution_note: noteInput.value,
    set_authority_side: sideKey
  })
}

function openPdfForSide(docId, docTitle, halaman) {
  emit('view-pdf', {
    doc_id: docId,
    title: docTitle,
    judul: docTitle,
    halaman: halaman || undefined
  })
}
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[60] overflow-hidden bg-slate-900/40 backdrop-blur-xs flex justify-end transition-opacity"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-5xl bg-white h-full shadow-2xl flex flex-col justify-between">
      <!-- Drawer Header -->
      <div class="p-5 border-b border-slate-200 flex items-start justify-between bg-slate-50 shrink-0 gap-4">
        <div class="space-y-1.5 min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span
              class="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase border"
              :class="typeMeta.badgeClass"
            >
              {{ typeMeta.label }}
            </span>
            <span
              class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase border"
              :class="severityMeta.badgeClass"
            >
              Severity: {{ severityMeta.label }}
            </span>
            <span
              class="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase border"
              :class="statusMeta.badgeClass"
            >
              {{ statusMeta.label }}
            </span>
            <span v-if="finding?.finding_id" class="text-[11px] font-mono text-slate-400">
              {{ finding.finding_id }}
            </span>
          </div>

          <h3 class="text-base font-extrabold text-slate-900 leading-snug break-words">
            {{ finding?.indicator_key || (errorMessage ? 'Gagal Memuat Detail Temuan' : 'Memuat Detail Temuan...') }}
          </h3>

          <p v-if="finding" class="text-xs text-slate-500 flex flex-wrap items-center gap-x-3 gap-y-1">
            <span>Tahun: <strong class="text-slate-700">{{ finding.tahun || '-' }}</strong></span>
            <span>Wilayah: <strong class="text-slate-700">{{ finding.kecamatan || 'Kabupaten Demak' }}</strong></span>
            <span v-if="finding.row_label">Baris: <strong class="text-slate-700">{{ finding.row_label }}</strong></span>
            <span v-if="finding.col_label">Kolom: <strong class="text-slate-700">{{ finding.col_label }}</strong></span>
            <span>Diperbarui: <strong class="text-slate-700">{{ formatAuditTimestamp(finding.updated_at) }}</strong></span>
          </p>
        </div>

        <button
          type="button"
          @click="emit('close')"
          class="text-slate-400 hover:text-slate-700 p-1.5 rounded-lg hover:bg-slate-200 transition cursor-pointer shrink-0"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <!-- Drawer Body -->
      <div class="p-5 space-y-5 flex-1 overflow-y-auto">
        <div v-if="isLoading" class="text-center py-16 text-slate-400">
          <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-sky-600" />
          <span class="text-xs font-medium">Memuat detail temuan dan pratinjau tabel dari PostgreSQL...</span>
        </div>

        <div v-else-if="errorMessage" class="p-4 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-start space-x-2.5">
          <AlertCircle class="w-4 h-4 shrink-0 text-rose-600 mt-0.5" />
          <div>
            <p class="font-bold">Gagal memuat detail temuan audit</p>
            <p class="mt-0.5 text-rose-700">{{ errorMessage }}</p>
          </div>
        </div>

        <template v-else-if="finding">
          <!-- Diff / Summary Callout -->
          <div class="bg-amber-50/70 border border-amber-200 rounded-2xl p-4 flex items-start space-x-3">
            <ArrowRightLeft class="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
            <div class="text-xs space-y-1 min-w-0 flex-1">
              <p class="font-extrabold text-amber-950">Ringkasan Anomali / Selisih Terdeteksi</p>
              <p class="text-amber-900 font-semibold leading-relaxed">
                {{ finding.diff_display || 'Perlu verifikasi manual terhadap sumber dokumen.' }}
              </p>
              <p v-if="finding.resolved_by" class="text-[11px] text-amber-800">
                Terakhir ditinjau oleh: <strong>{{ finding.resolved_by }}</strong>
              </p>
            </div>
          </div>

          <!-- Blind Spot Context -->
          <div
            v-if="finding.finding_type === 'CHAT_BLIND_SPOT'"
            class="bg-rose-50/70 border border-rose-200 rounded-2xl p-4 space-y-3"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="flex items-start space-x-2.5">
                <MessageSquareWarning class="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                <div class="text-xs space-y-1">
                  <p class="font-extrabold text-rose-950">Pertanyaan Pengguna yang Gagal Dijawab Chatbot</p>
                  <p class="text-rose-900 bg-white/80 border border-rose-200 rounded-xl px-3 py-2 italic">
                    "{{ finding.sample_question || '-' }}"
                  </p>
                </div>
              </div>
              <span class="px-2.5 py-1 rounded-full text-[11px] font-black bg-rose-100 text-rose-800 border border-rose-200 shrink-0">
                {{ finding.occurrence_count || 1 }}x Gagal Dijawab
              </span>
            </div>

            <div v-if="Array.isArray(finding.candidate_doc_ids) && finding.candidate_doc_ids.length > 0" class="space-y-2 pt-1">
              <p class="text-[11px] font-bold text-rose-900">
                Publikasi Kandidat yang Ditemukan di Katalog ({{ finding.candidate_doc_ids.length }}):
              </p>
              <div class="space-y-2">
                <div
                  v-for="candDocId in finding.candidate_doc_ids"
                  :key="candDocId"
                  class="bg-white border border-rose-200 rounded-xl p-3 flex flex-wrap items-center justify-between gap-2"
                >
                  <div class="flex items-center space-x-2 min-w-0">
                    <BookOpen class="w-3.5 h-3.5 text-rose-600 shrink-0" />
                    <span class="text-xs font-mono font-bold text-slate-800 truncate">{{ candDocId }}</span>
                  </div>
                  <div class="flex items-center space-x-2">
                    <button
                      v-if="isPdfDocument(candDocId)"
                      type="button"
                      @click="openPdfForSide(candDocId, candDocId, null)"
                      class="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 transition cursor-pointer inline-flex items-center space-x-1"
                    >
                      <FileText class="w-3 h-3" />
                      <span>Buka PDF</span>
                    </button>
                    <button
                      v-if="isPdfDocument(candDocId)"
                      type="button"
                      :disabled="isResyncing"
                      @click="emit('resync-publication', candDocId)"
                      class="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-sky-700 hover:bg-sky-800 disabled:opacity-50 text-white transition cursor-pointer inline-flex items-center space-x-1"
                    >
                      <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': isResyncing && resyncTargetDocId === candDocId }" />
                      <span>Force Re-sync & Re-embed Publikasi Ini</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Extraction Anomaly Details -->
          <div
            v-if="finding.finding_type === 'EXTRACTION_ANOMALY' && finding.details"
            class="bg-slate-50 border border-slate-200 rounded-2xl p-4 space-y-2 text-xs"
          >
            <div class="flex items-center space-x-2 font-extrabold text-slate-800">
              <AlertTriangle class="w-4 h-4 text-amber-600" />
              <span>Detail Anomali Ekstraksi: {{ finding.details.anomaly_type || 'EXTRACTION_ANOMALY' }}</span>
            </div>
            <p v-if="finding.details.warning || finding.details.reason" class="text-slate-700 leading-relaxed">
              {{ finding.details.warning || finding.details.reason }}
            </p>
            <div v-if="Array.isArray(finding.details.kolom) && finding.details.kolom.length > 0" class="flex flex-wrap gap-1.5 pt-1">
              <span
                v-for="(col, idx) in finding.details.kolom"
                :key="idx"
                class="px-2 py-0.5 rounded-md bg-white border border-slate-200 font-mono text-[11px] text-slate-700"
              >
                {{ col }}
              </span>
            </div>
          </div>

          <!-- Resync Live Progress Banner -->
          <div
            v-if="isResyncing || resyncStatus"
            class="rounded-2xl border p-4 space-y-2"
            :class="resyncStatus?.status === 'FAILED'
              ? 'bg-rose-50 border-rose-200 text-rose-900'
              : resyncStatus?.status === 'COMPLETED'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                : 'bg-sky-50 border-sky-200 text-sky-900'"
          >
            <div class="flex items-center justify-between text-xs font-bold">
              <span class="inline-flex items-center space-x-1.5">
                <RefreshCw
                  class="w-3.5 h-3.5"
                  :class="{ 'animate-spin': isResyncing || resyncStatus?.status === 'RUNNING' }"
                />
                <span>
                  Targeted Re-sync ({{ resyncTargetDocId || resyncStatus?.publication_id || 'Publikasi' }}):
                  {{ resyncStatus?.status || 'RUNNING' }}
                </span>
              </span>
              <span class="font-mono">{{ resyncStatus?.progress_pct ?? 10 }}%</span>
            </div>
            <div class="w-full bg-white/80 rounded-full h-2 overflow-hidden border border-slate-200">
              <div
                class="h-full rounded-full transition-all duration-300"
                :class="resyncStatus?.status === 'FAILED' ? 'bg-rose-500' : resyncStatus?.status === 'COMPLETED' ? 'bg-emerald-500' : 'bg-sky-600'"
                :style="{ width: `${resyncStatus?.progress_pct ?? 15}%` }"
              ></div>
            </div>
            <p class="text-[11px] leading-relaxed">
              {{ resyncStatus?.error_message || resyncStatus?.current_phase || 'Mengunduh ulang PDF, mengekstrak tabel, dan memperbarui pgvector...' }}
            </p>
          </div>

          <!-- Side-by-Side Comparison (Side A vs Side B) -->
          <div
            v-if="comparisonSides.length > 0"
            class="grid grid-cols-1 gap-4"
            :class="comparisonSides.length > 1 ? 'lg:grid-cols-2' : ''"
          >
            <div
              v-for="side in comparisonSides"
              :key="side.key"
              class="border border-slate-200 rounded-2xl bg-white overflow-hidden flex flex-col shadow-2xs"
            >
              <div class="px-4 py-3 bg-slate-50 border-b border-slate-200 space-y-1.5">
                <div class="flex items-center justify-between gap-2">
                  <span
                    class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase border"
                    :class="side.key === 'A' ? 'bg-sky-100 text-sky-800 border-sky-200' : 'bg-indigo-100 text-indigo-800 border-indigo-200'"
                  >
                    {{ side.badge }}
                  </span>
                  <span class="text-[11px] font-mono text-slate-500 truncate">
                    {{ side.docId || '-' }}
                  </span>
                </div>

                <h4 class="text-xs font-extrabold text-slate-900 leading-snug">
                  {{ side.docTitle }}
                </h4>

                <div class="text-[11px] text-slate-600 flex flex-wrap gap-x-2.5 gap-y-0.5">
                  <span v-if="side.halaman">Hal. <strong class="text-slate-800">{{ side.halaman }}</strong></span>
                  <span v-if="side.tableNumber">Tabel <strong class="text-slate-800">{{ side.tableNumber }}</strong></span>
                  <span v-if="side.context?.satuan">Satuan: <strong class="text-slate-800">{{ side.context.satuan }}</strong></span>
                </div>

                <p v-if="side.tableTitle" class="text-[11px] text-slate-500 leading-snug">
                  {{ side.tableTitle }}
                </p>
              </div>

              <div class="p-4 space-y-3 flex-1 flex flex-col justify-between">
                <div class="space-y-3">
                  <!-- Highlighted Value -->
                  <div
                    v-if="side.value !== null && side.value !== undefined && side.value !== ''"
                    class="p-3 rounded-xl border flex items-center justify-between gap-2"
                    :class="side.key === 'A' ? 'bg-sky-50/70 border-sky-200' : 'bg-indigo-50/70 border-indigo-200'"
                  >
                    <div class="text-[11px] text-slate-600 min-w-0">
                      <span class="block font-semibold truncate">{{ finding.row_label || 'Nilai Tercatat' }}</span>
                      <span v-if="finding.col_label" class="text-[10px] text-slate-500">{{ finding.col_label }}</span>
                    </div>
                    <span class="text-sm font-black font-mono text-slate-900 shrink-0">
                      {{ side.value }}
                    </span>
                  </div>

                  <!-- Context Table Preview -->
                  <div v-if="side.context" class="space-y-1.5">
                    <div class="flex items-center justify-between text-[11px]">
                      <span class="font-bold text-slate-700">
                        {{ extractPreviewTable(side.context).usingMatched ? 'Baris Terkait di Tabel:' : 'Pratinjau Tabel:' }}
                      </span>
                      <span class="text-slate-400 font-mono">
                        {{ side.context.total_rows || 0 }} baris
                      </span>
                    </div>
                    <div class="border border-slate-200 rounded-xl overflow-auto max-h-48">
                      <table class="w-full text-[11px] text-left border-collapse">
                        <thead class="bg-slate-100 border-b border-slate-200 text-slate-700 font-bold sticky top-0">
                          <tr>
                            <th
                              v-for="(h, hIdx) in extractPreviewTable(side.context).headers"
                              :key="hIdx"
                              class="px-2.5 py-1.5 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                            >
                              {{ h }}
                            </th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-slate-100">
                          <tr
                            v-for="(r, rIdx) in extractPreviewTable(side.context).rows"
                            :key="rIdx"
                            class="odd:bg-white even:bg-slate-50/50"
                          >
                            <td
                              v-for="(cell, cIdx) in r"
                              :key="cIdx"
                              class="px-2.5 py-1.5 border-r border-slate-200 last:border-r-0 whitespace-nowrap font-mono text-slate-800"
                            >
                              {{ cell }}
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>

                <!-- Side Actions -->
                <div v-if="isPdfDocument(side.docId, side.context)" class="pt-2 flex flex-wrap gap-2 border-t border-slate-100">
                  <button
                    type="button"
                    @click="openPdfForSide(side.docId, side.docTitle, side.halaman)"
                    class="px-3 py-1.5 rounded-xl text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 transition cursor-pointer inline-flex items-center space-x-1.5"
                  >
                    <FileText class="w-3.5 h-3.5" />
                    <span>Buka PDF{{ side.halaman ? ` Hal. ${side.halaman}` : '' }}</span>
                  </button>

                  <button
                    type="button"
                    :disabled="isResyncing"
                    @click="emit('resync-publication', side.docId)"
                    class="px-3 py-1.5 rounded-xl text-xs font-bold bg-sky-50 hover:bg-sky-100 disabled:opacity-50 text-sky-800 border border-sky-200 transition cursor-pointer inline-flex items-center space-x-1.5"
                  >
                    <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': isResyncing && resyncTargetDocId === side.docId }" />
                    <span>Force Re-sync & Re-embed Publikasi Ini</span>
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Triage & Authority Control Panel -->
          <div class="bg-slate-50 border border-slate-200 rounded-2xl p-4 sm:p-5 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center space-x-2">
                <ShieldCheck class="w-4 h-4 text-emerald-700" />
                <h4 class="text-xs font-extrabold text-slate-900 uppercase tracking-wide">
                  Triage & Otoritas Sumber Utama Chatbot
                </h4>
              </div>
              <span class="text-[11px] text-slate-500">
                Menetapkan sumber utama akan memprioritaskan dokumen tersebut pada jawaban RAG chatbot.
              </span>
            </div>

            <!-- Quick Authority Override Buttons -->
            <div v-if="finding.doc_id_a || finding.doc_id_b" class="flex flex-wrap gap-2">
              <button
                v-if="finding.doc_id_a"
                type="button"
                :disabled="isSaving"
                @click="submitQuickAuthority('A')"
                class="px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white transition cursor-pointer inline-flex items-center space-x-1.5 shadow-2xs"
              >
                <Sparkles class="w-3.5 h-3.5" />
                <span>Jadikan Publikasi A sebagai Sumber Utama Chatbot</span>
              </button>

              <button
                v-if="finding.doc_id_b"
                type="button"
                :disabled="isSaving"
                @click="submitQuickAuthority('B')"
                class="px-3.5 py-2 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white transition cursor-pointer inline-flex items-center space-x-1.5 shadow-2xs"
              >
                <Sparkles class="w-3.5 h-3.5" />
                <span>Jadikan Publikasi B sebagai Sumber Utama Chatbot</span>
              </button>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label class="block text-[11px] font-bold text-slate-700 mb-1">Status Triage:</label>
                <select
                  v-model="statusInput"
                  class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
                >
                  <option v-for="(meta, key) in FINDING_STATUS_META" :key="key" :value="key">
                    {{ meta.label }}
                  </option>
                </select>
              </div>

              <div v-if="statusInput === 'VERIFIED_REVISION' && (finding.doc_id_a || finding.doc_id_b)">
                <label class="block text-[11px] font-bold text-slate-700 mb-1">
                  Aturan Sumber Utama Chatbot (Opsional):
                </label>
                <select
                  v-model="authoritySideInput"
                  class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
                >
                  <option value="">Tidak mengubah aturan chatbot</option>
                  <option v-if="finding.doc_id_a" value="A">
                    Sumber A: {{ finding.doc_title_a || finding.doc_id_a }}
                  </option>
                  <option v-if="finding.doc_id_b" value="B">
                    Sumber B: {{ finding.doc_title_b || finding.doc_id_b }}
                  </option>
                </select>
              </div>
            </div>

            <div>
              <label class="block text-[11px] font-bold text-slate-700 mb-1">Catatan Resolusi Admin:</label>
              <textarea
                v-model="noteInput"
                rows="3"
                placeholder="Contoh: Angka pada Publikasi B merupakan angka revisi resmi rilis terbaru..."
                class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
              ></textarea>
            </div>

            <div v-if="saveError" class="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center space-x-2">
              <AlertCircle class="w-4 h-4 shrink-0 text-rose-600" />
              <span>{{ saveError }}</span>
            </div>

            <div v-if="saveSuccess" class="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center space-x-2">
              <CheckCircle2 class="w-4 h-4 shrink-0 text-emerald-600" />
              <span>{{ saveSuccess }}</span>
            </div>

            <div class="flex justify-end">
              <button
                type="button"
                :disabled="isSaving"
                @click="submitTriage"
                class="px-4 py-2 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 disabled:opacity-50 text-white transition cursor-pointer inline-flex items-center space-x-1.5 shadow-2xs"
              >
                <RefreshCw v-if="isSaving" class="w-3.5 h-3.5 animate-spin" />
                <Save v-else class="w-3.5 h-3.5" />
                <span>Simpan Triage</span>
              </button>
            </div>
          </div>
        </template>
      </div>

      <!-- Drawer Footer -->
      <div class="p-4 border-t border-slate-200 bg-slate-50 flex justify-end shrink-0">
        <button
          type="button"
          @click="emit('close')"
          class="px-4 py-2 bg-slate-800 hover:bg-slate-900 text-white rounded-xl text-xs font-bold transition cursor-pointer"
        >
          Tutup Detail Temuan
        </button>
      </div>
    </div>
  </div>
</template>

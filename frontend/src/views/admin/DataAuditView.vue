<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import {
  ShieldAlert,
  Play,
  RefreshCw,
  Search,
  RotateCcw,
  AlertCircle,
  CheckCircle2,
  FileWarning,
  GitCompare,
  Sparkles,
  MessageSquareWarning,
  ShieldCheck,
  Trash2,
  ChevronLeft,
  ChevronRight,
  Eye,
  Clock
} from 'lucide-vue-next'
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
  getIngestionStatus
} from '../../lib/api'
import {
  FINDING_TYPE_META,
  FINDING_STATUS_META,
  SEVERITY_META,
  getTypeMeta,
  getStatusMeta,
  getSeverityMeta,
  formatAuditTimestamp
} from '../../lib/auditDisplay'
import AuditFindingDrawer from '../../components/admin/audit/AuditFindingDrawer.vue'
import PublicationPdfModal from '../../components/admin/data-explorer/PublicationPdfModal.vue'

const activeTab = ref('findings') // 'findings' | 'rules'

// Summary & Audit Run State
const summary = ref({
  total_findings: 0,
  open_total: 0,
  resolved_total: 0,
  by_status: {},
  by_type: {},
  open_by_type: {},
  active_authority_rules: 0,
  latest_run: null
})
const runStatus = ref({
  status: 'IDLE',
  run_id: null,
  progress_pct: 0,
  current_phase: '',
  total_tables_scanned: 0,
  total_messages_scanned: 0,
  total_findings: 0,
  error_message: null
})
const isTriggeringRun = ref(false)
const pageError = ref('')
const actionNotice = ref('')

// Findings List State
const findings = ref([])
const totalFindings = ref(0)
const isLoadingFindings = ref(false)
const currentPage = ref(1)
const pageSize = ref(25)
const totalPages = computed(() => Math.max(1, Math.ceil(totalFindings.value / pageSize.value)))

// Filters
const filterType = ref('')
const filterStatus = ref('')
const filterSeverity = ref('')
const filterTahun = ref('')
const filterSearch = ref('')

const hasActiveFilters = computed(() =>
  Boolean(filterType.value || filterStatus.value || filterSeverity.value || filterTahun.value || filterSearch.value)
)

const failedRunMessage = computed(() => {
  if (runStatus.value.status === 'FAILED') {
    return runStatus.value.error_message || runStatus.value.current_phase || 'Proses audit gagal dijalankan.'
  }
  if (summary.value.latest_run?.status === 'FAILED') {
    return summary.value.latest_run.error_message || 'Audit terakhir berakhir dengan status FAILED.'
  }
  return ''
})

// Authority Rules State
const authorityRules = ref([])
const isLoadingRules = ref(false)
const showInactiveRules = ref(false)
const deactivatingRuleId = ref('')

// Drawer State
const drawerOpen = ref(false)
const isLoadingDetail = ref(false)
const selectedFinding = ref(null)
const detailError = ref('')
const isSavingTriage = ref(false)
const saveTriageError = ref('')
const saveTriageSuccess = ref('')

// Targeted Resync State
const isResyncing = ref(false)
const resyncTargetDocId = ref('')
const resyncStatus = ref(null)

// PDF Modal State
const pdfModalOpen = ref(false)
const activePdfPub = ref(null)

let debounceTimer = null
let auditPollTimer = null
let resyncPollTimer = null

const kpiCards = computed(() => {
  const openByType = summary.value.open_by_type || {}
  const byType = summary.value.by_type || {}
  return [
    {
      key: 'OPEN',
      label: 'Total Konflik Aktif (OPEN)',
      value: summary.value.open_total || 0,
      sub: `Dari total ${summary.value.total_findings || 0} temuan tercatat`,
      icon: ShieldAlert,
      tone: 'bg-rose-50 border-rose-200 text-rose-900',
      iconTone: 'bg-rose-100 text-rose-700',
      onClick: () => quickFilter({ status: 'OPEN', findingType: '' })
    },
    {
      key: 'CROSS_PUBLICATION',
      label: 'Antar-Publikasi PDF',
      value: openByType.CROSS_PUBLICATION || 0,
      sub: `Total ${byType.CROSS_PUBLICATION || 0} temuan PDF vs PDF`,
      icon: GitCompare,
      tone: 'bg-sky-50 border-sky-200 text-sky-900',
      iconTone: 'bg-sky-100 text-sky-700',
      onClick: () => quickFilter({ findingType: 'CROSS_PUBLICATION', status: '' })
    },
    {
      key: 'PDF_VS_API',
      label: 'PDF vs Web API BPS',
      value: openByType.PDF_VS_API || 0,
      sub: `Total ${byType.PDF_VS_API || 0} selisih PDF vs API`,
      icon: Sparkles,
      tone: 'bg-indigo-50 border-indigo-200 text-indigo-900',
      iconTone: 'bg-indigo-100 text-indigo-700',
      onClick: () => quickFilter({ findingType: 'PDF_VS_API', status: '' })
    },
    {
      key: 'EXTRACTION_ANOMALY',
      label: 'Anomali Ekstraksi',
      value: openByType.EXTRACTION_ANOMALY || 0,
      sub: `Total ${byType.EXTRACTION_ANOMALY || 0} kolom/tabel anomali`,
      icon: FileWarning,
      tone: 'bg-amber-50 border-amber-200 text-amber-900',
      iconTone: 'bg-amber-100 text-amber-700',
      onClick: () => quickFilter({ findingType: 'EXTRACTION_ANOMALY', status: '' })
    },
    {
      key: 'CHAT_BLIND_SPOT',
      label: 'Blind Spot Chatbot',
      value: openByType.CHAT_BLIND_SPOT || 0,
      sub: `Total ${byType.CHAT_BLIND_SPOT || 0} pertanyaan gagal jawab`,
      icon: MessageSquareWarning,
      tone: 'bg-pink-50 border-pink-200 text-pink-900',
      iconTone: 'bg-pink-100 text-pink-700',
      onClick: () => quickFilter({ findingType: 'CHAT_BLIND_SPOT', status: '' })
    },
    {
      key: 'RESOLVED',
      label: 'Total Terselesaikan',
      value: summary.value.resolved_total || 0,
      sub: `${summary.value.active_authority_rules || 0} aturan sumber aktif`,
      icon: CheckCircle2,
      tone: 'bg-emerald-50 border-emerald-200 text-emerald-900',
      iconTone: 'bg-emerald-100 text-emerald-700',
      onClick: () => quickFilter({ status: 'VERIFIED_REVISION', findingType: '' })
    }
  ]
})

function quickFilter({ findingType = '', status = '' }) {
  activeTab.value = 'findings'
  filterType.value = findingType
  filterStatus.value = status
  currentPage.value = 1
  fetchFindings()
}

async function fetchSummary() {
  try {
    const res = await getAuditSummary()
    summary.value = {
      total_findings: res.total_findings || 0,
      open_total: res.open_total || 0,
      resolved_total: res.resolved_total || 0,
      by_status: res.by_status || {},
      by_type: res.by_type || {},
      open_by_type: res.open_by_type || {},
      active_authority_rules: res.active_authority_rules || 0,
      latest_run: res.latest_run || null
    }
  } catch (err) {
    pageError.value = err.message || 'Gagal memuat ringkasan audit.'
  }
}

async function fetchFindings() {
  isLoadingFindings.value = true
  pageError.value = ''
  try {
    const res = await getAuditFindings({
      finding_type: filterType.value || undefined,
      status: filterStatus.value || undefined,
      severity: filterSeverity.value || undefined,
      tahun: filterTahun.value || undefined,
      search: filterSearch.value?.trim() || undefined,
      limit: pageSize.value,
      offset: (currentPage.value - 1) * pageSize.value
    })
    findings.value = res.items || []
    totalFindings.value = res.total || 0
  } catch (err) {
    pageError.value = err.message || 'Gagal memuat daftar temuan audit.'
    findings.value = []
    totalFindings.value = 0
  } finally {
    isLoadingFindings.value = false
  }
}

async function fetchAuthorityRules() {
  isLoadingRules.value = true
  pageError.value = ''
  try {
    const res = await getAuthorityRules(!showInactiveRules.value)
    authorityRules.value = res.items || []
  } catch (err) {
    pageError.value = err.message || 'Gagal memuat aturan sumber utama chatbot.'
    authorityRules.value = []
  } finally {
    isLoadingRules.value = false
  }
}

async function pollAuditRunStatus({ refreshOnFinish } = {}) {
  const wasRunning = runStatus.value.status === 'RUNNING' || Boolean(auditPollTimer)
  const shouldRefresh = refreshOnFinish ?? wasRunning
  try {
    const status = await getAuditRunStatus()
    runStatus.value = status
    if (status.status === 'RUNNING') {
      scheduleAuditPoll()
    } else {
      stopAuditPoll()
      if (shouldRefresh) {
        actionNotice.value = ''
        await refreshAll()
      }
    }
  } catch {
    stopAuditPoll()
  }
}

function scheduleAuditPoll() {
  stopAuditPoll()
  auditPollTimer = setTimeout(() => pollAuditRunStatus({ refreshOnFinish: true }), 1500)
}

function stopAuditPoll() {
  if (auditPollTimer) {
    clearTimeout(auditPollTimer)
    auditPollTimer = null
  }
}

async function handleTriggerAudit() {
  if (isTriggeringRun.value || runStatus.value.status === 'RUNNING') return
  isTriggeringRun.value = true
  pageError.value = ''
  actionNotice.value = ''
  try {
    const res = await triggerAuditRun()
    runStatus.value = res.job || { status: 'RUNNING', progress_pct: 5, current_phase: res.message }
    actionNotice.value = res.message || 'Audit konsistensi data dimulai di latar belakang.'
    scheduleAuditPoll()
  } catch (err) {
    pageError.value = err.message || 'Gagal memicu audit konsistensi data.'
    await pollAuditRunStatus()
  } finally {
    isTriggeringRun.value = false
  }
}

function applyFilters() {
  currentPage.value = 1
  fetchFindings()
}

function debounceFetch() {
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    applyFilters()
  }, 300)
}

function resetFilters() {
  filterType.value = ''
  filterStatus.value = ''
  filterSeverity.value = ''
  filterTahun.value = ''
  filterSearch.value = ''
  currentPage.value = 1
  fetchFindings()
}

function prevPage() {
  if (currentPage.value > 1) {
    currentPage.value--
    fetchFindings()
  }
}

function nextPage() {
  if (currentPage.value < totalPages.value) {
    currentPage.value++
    fetchFindings()
  }
}

async function refreshAll() {
  pageError.value = ''
  await Promise.all([fetchSummary(), fetchFindings(), fetchAuthorityRules()])
}

async function openFindingDrawer(findingId) {
  drawerOpen.value = true
  isLoadingDetail.value = true
  selectedFinding.value = null
  detailError.value = ''
  saveTriageError.value = ''
  saveTriageSuccess.value = ''

  try {
    const detail = await getAuditFindingDetail(findingId)
    selectedFinding.value = detail
  } catch (err) {
    detailError.value = err.message || 'Gagal mengambil detail temuan.'
  } finally {
    isLoadingDetail.value = false
  }
}

function closeFindingDrawer() {
  drawerOpen.value = false
}

async function handleSaveTriage({ findingId, status, resolution_note, set_authority_side }) {
  isSavingTriage.value = true
  saveTriageError.value = ''
  saveTriageSuccess.value = ''
  try {
    const res = await updateAuditFinding(findingId, {
      status,
      resolution_note,
      set_authority_side: status === 'VERIFIED_REVISION' ? set_authority_side : null
    })
    if (res.finding) {
      selectedFinding.value = {
        ...selectedFinding.value,
        ...res.finding
      }
    }
    saveTriageSuccess.value = res.authority_rule
      ? `Status diperbarui ke ${status} & aturan sumber utama chatbot aktif.`
      : `Status temuan berhasil diperbarui ke ${status}.`

    await Promise.all([fetchSummary(), fetchFindings(), fetchAuthorityRules()])
  } catch (err) {
    saveTriageError.value = err.message || 'Gagal menyimpan status triage.'
  } finally {
    isSavingTriage.value = false
  }
}

function stopResyncPoll() {
  if (resyncPollTimer) {
    clearTimeout(resyncPollTimer)
    resyncPollTimer = null
  }
}

async function pollResyncStatus() {
  try {
    const status = await getIngestionStatus()
    resyncStatus.value = status
    if (status.status === 'RUNNING') {
      resyncPollTimer = setTimeout(pollResyncStatus, 1500)
    } else {
      isResyncing.value = false
      stopResyncPoll()
      await Promise.all([fetchSummary(), fetchFindings()])
    }
  } catch {
    isResyncing.value = false
    stopResyncPoll()
  }
}

async function handleResyncPublication(docId) {
  if (!docId || isResyncing.value) return
  isResyncing.value = true
  resyncTargetDocId.value = docId
  saveTriageError.value = ''
  resyncStatus.value = {
    status: 'RUNNING',
    publication_id: docId,
    progress_pct: 5,
    current_phase: `Menjadwalkan re-sync & re-embed untuk ${docId}...`
  }

  try {
    const res = await resyncPublication(docId, true)
    resyncStatus.value = {
      ...res,
      progress_pct: 10,
      current_phase: res.message || `Memproses ulang ${docId}...`
    }
    stopResyncPoll()
    resyncPollTimer = setTimeout(pollResyncStatus, 1500)
  } catch (err) {
    isResyncing.value = false
    resyncStatus.value = {
      status: 'FAILED',
      publication_id: docId,
      progress_pct: 0,
      error_message: err.message || 'Gagal memulai targeted re-sync.'
    }
  }
}

async function handleDeactivateRule(ruleId) {
  if (!ruleId || deactivatingRuleId.value) return
  deactivatingRuleId.value = ruleId
  pageError.value = ''
  try {
    await deleteAuthorityRule(ruleId)
    await Promise.all([fetchSummary(), fetchAuthorityRules()])
  } catch (err) {
    pageError.value = err.message || 'Gagal menonaktifkan aturan sumber utama.'
  } finally {
    deactivatingRuleId.value = ''
  }
}

function openPdfViewer(pub) {
  activePdfPub.value = pub
  pdfModalOpen.value = true
}

function closePdfViewer() {
  pdfModalOpen.value = false
  activePdfPub.value = null
}

function switchTab(tab) {
  activeTab.value = tab
  if (tab === 'rules') {
    fetchAuthorityRules()
  }
}

onMounted(async () => {
  await refreshAll()
  await pollAuditRunStatus({ refreshOnFinish: false })
})

onBeforeUnmount(() => {
  if (debounceTimer) clearTimeout(debounceTimer)
  stopAuditPoll()
  stopResyncPoll()
})
</script>

<template>
  <div class="space-y-6 max-w-7xl mx-auto">
    <!-- ACTION HEADER & TABS -->
    <div class="bg-white border border-slate-200 rounded-2xl p-6 shadow-xs space-y-5">
      <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h2 class="text-xl font-black text-slate-900 tracking-tight flex items-center space-x-2">
            <ShieldAlert class="w-5 h-5 text-sky-600" />
            <span>Command Center Audit Konsistensi & Blind Spot Data</span>
          </h2>
          <p class="text-xs sm:text-sm text-slate-500 mt-1">
            Deteksi otomatis ketidaksinkronan antar-publikasi PDF, selisih PDF vs Web API BPS, anomali ekstraksi tabel, serta blind spot pertanyaan chatbot.
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            @click="refreshAll"
            class="px-3.5 py-2 rounded-xl text-xs font-bold bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200 transition cursor-pointer inline-flex items-center space-x-1.5"
          >
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': isLoadingFindings || isLoadingRules }" />
            <span>Muat Ulang</span>
          </button>

          <button
            type="button"
            :disabled="isTriggeringRun || runStatus.status === 'RUNNING'"
            @click="handleTriggerAudit"
            class="px-4 py-2 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white transition cursor-pointer inline-flex items-center space-x-1.5 shadow-xs"
          >
            <RefreshCw v-if="runStatus.status === 'RUNNING' || isTriggeringRun" class="w-3.5 h-3.5 animate-spin" />
            <Play v-else class="w-3.5 h-3.5" />
            <span>{{ runStatus.status === 'RUNNING' ? 'Audit Sedang Berjalan...' : 'Jalankan Audit Sekarang' }}</span>
          </button>
        </div>
      </div>

      <!-- AUDIT PROGRESS / LATEST RUN TELEMETRY -->
      <div
        v-if="runStatus.status === 'RUNNING'"
        class="bg-sky-50 border border-sky-200 rounded-xl p-4 space-y-2"
      >
        <div class="flex items-center justify-between text-xs font-bold text-sky-900">
          <span class="inline-flex items-center space-x-2">
            <RefreshCw class="w-3.5 h-3.5 animate-spin text-sky-600" />
            <span>{{ runStatus.current_phase || 'Memindai konsistensi data...' }}</span>
          </span>
          <span class="font-mono">{{ runStatus.progress_pct || 0 }}%</span>
        </div>
        <div class="w-full bg-white rounded-full h-2.5 overflow-hidden border border-sky-200">
          <div
            class="bg-gradient-to-r from-sky-600 to-indigo-600 h-full rounded-full transition-all duration-300"
            :style="{ width: `${runStatus.progress_pct || 5}%` }"
          ></div>
        </div>
      </div>

      <div
        v-else-if="summary.latest_run"
        class="bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600"
      >
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span class="inline-flex items-center space-x-1.5 font-semibold text-slate-700">
            <Clock class="w-3.5 h-3.5 text-slate-400" />
            <span>Audit Terakhir: {{ formatAuditTimestamp(summary.latest_run.finished_at || summary.latest_run.started_at) }}</span>
          </span>
          <span>
            Status:
            <strong
              class="font-mono"
              :class="summary.latest_run.status === 'FAILED' ? 'text-rose-700' : 'text-slate-900'"
            >{{ summary.latest_run.status }}</strong>
          </span>
          <span>Tabel Dipindai: <strong class="font-mono text-slate-900">{{ summary.latest_run.total_tables_scanned }}</strong></span>
          <span>Pesan Chat Dipindai: <strong class="font-mono text-slate-900">{{ summary.latest_run.total_messages_scanned }}</strong></span>
        </div>
      </div>

      <div
        v-if="runStatus.status !== 'RUNNING' && failedRunMessage"
        class="bg-rose-50 border border-rose-200 rounded-xl px-4 py-2.5 flex items-start space-x-2 text-xs text-rose-800"
      >
        <AlertCircle class="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
        <div>
          <span class="font-bold">Audit terakhir gagal:</span>
          <span class="ml-1">{{ failedRunMessage }}</span>
        </div>
      </div>

      <div
        v-if="actionNotice"
        class="bg-sky-50 border border-sky-200 rounded-xl px-4 py-2 text-xs text-sky-800 font-semibold"
      >
        {{ actionNotice }}
      </div>

      <!-- TAB SWITCHER -->
      <div class="inline-flex flex-wrap bg-slate-100 p-1 rounded-xl border border-slate-200 gap-1">
        <button
          type="button"
          @click="switchTab('findings')"
          class="px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-2"
          :class="activeTab === 'findings'
            ? 'bg-white text-sky-800 shadow-2xs border border-slate-200/80'
            : 'text-slate-600 hover:text-slate-900'"
        >
          <ShieldAlert class="w-4 h-4" :class="activeTab === 'findings' ? 'text-sky-600' : 'text-slate-400'" />
          <span>Daftar Temuan</span>
          <span class="px-1.5 py-0.5 rounded-full text-[10px] font-black bg-rose-100 text-rose-800">
            {{ summary.open_total }}
          </span>
        </button>

        <button
          type="button"
          @click="switchTab('rules')"
          class="px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-2"
          :class="activeTab === 'rules'
            ? 'bg-white text-emerald-800 shadow-2xs border border-slate-200/80'
            : 'text-slate-600 hover:text-slate-900'"
        >
          <ShieldCheck class="w-4 h-4" :class="activeTab === 'rules' ? 'text-emerald-600' : 'text-slate-400'" />
          <span>Aturan Sumber Utama Chatbot</span>
          <span class="px-1.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-100 text-emerald-800">
            {{ summary.active_authority_rules }}
          </span>
        </button>
      </div>
    </div>

    <!-- KPI SUMMARY CARDS -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
      <button
        v-for="card in kpiCards"
        :key="card.key"
        type="button"
        @click="card.onClick"
        class="text-left rounded-2xl border p-4 shadow-2xs transition hover:shadow-sm cursor-pointer flex flex-col justify-between space-y-2"
        :class="card.tone"
      >
        <div class="flex items-center justify-between gap-2">
          <span class="text-[11px] font-bold leading-snug">{{ card.label }}</span>
          <div class="p-1.5 rounded-lg shrink-0" :class="card.iconTone">
            <component :is="card.icon" class="w-3.5 h-3.5" />
          </div>
        </div>
        <div>
          <p class="text-2xl font-black font-mono tracking-tight">{{ card.value }}</p>
          <p class="text-[10px] opacity-80 mt-0.5 truncate">{{ card.sub }}</p>
        </div>
      </button>
    </div>

    <!-- ERROR BANNER -->
    <div
      v-if="pageError"
      class="bg-rose-50 border border-rose-200 rounded-2xl p-4 flex items-start space-x-3 text-xs text-rose-800"
    >
      <AlertCircle class="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
      <div>
        <p class="font-bold">Terjadi kendala saat berkomunikasi dengan server audit</p>
        <p class="mt-0.5 text-rose-700">{{ pageError }}</p>
      </div>
    </div>

    <!-- ========================================== -->
    <!-- TAB 1: DAFTAR TEMUAN                       -->
    <!-- ========================================== -->
    <template v-if="activeTab === 'findings'">
      <!-- FILTER BAR -->
      <div class="bg-white border border-slate-200 rounded-2xl p-4 sm:p-5 shadow-xs">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label class="block text-[11px] font-bold text-slate-600 mb-1">Cari Indikator / Publikasi:</label>
            <div class="relative">
              <input
                v-model="filterSearch"
                @input="debounceFetch"
                type="text"
                placeholder="Contoh: kemiskinan, ipm, pdrb..."
                class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl pl-8 pr-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
              <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
            </div>
          </div>

          <div>
            <label class="block text-[11px] font-bold text-slate-600 mb-1">Tipe Temuan:</label>
            <select
              v-model="filterType"
              @change="applyFilters"
              class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <option value="">Semua Tipe</option>
              <option v-for="(meta, key) in FINDING_TYPE_META" :key="key" :value="key">
                {{ meta.label }}
              </option>
            </select>
          </div>

          <div>
            <label class="block text-[11px] font-bold text-slate-600 mb-1">Status Triage:</label>
            <select
              v-model="filterStatus"
              @change="applyFilters"
              class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <option value="">Semua Status</option>
              <option v-for="(meta, key) in FINDING_STATUS_META" :key="key" :value="key">
                {{ meta.label }}
              </option>
            </select>
          </div>

          <div>
            <label class="block text-[11px] font-bold text-slate-600 mb-1">Severity:</label>
            <select
              v-model="filterSeverity"
              @change="applyFilters"
              class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <option value="">Semua Severity</option>
              <option v-for="(meta, key) in SEVERITY_META" :key="key" :value="key">
                {{ meta.label }}
              </option>
            </select>
          </div>

          <div>
            <label class="block text-[11px] font-bold text-slate-600 mb-1">Tahun Data:</label>
            <div class="flex items-center space-x-2">
              <select
                v-model="filterTahun"
                @change="applyFilters"
                class="flex-1 text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
              >
                <option value="">Semua Tahun</option>
                <option value="2026">2026</option>
                <option value="2025">2025</option>
                <option value="2024">2024</option>
                <option value="2023">2023</option>
                <option value="2022">2022</option>
                <option value="2021">2021</option>
                <option value="2020">2020</option>
              </select>
              <button
                v-if="hasActiveFilters"
                type="button"
                @click="resetFilters"
                class="px-2.5 py-2 rounded-xl text-xs font-bold bg-slate-100 hover:bg-slate-200 text-slate-600 border border-slate-300 transition cursor-pointer shrink-0"
                title="Reset semua filter"
              >
                <RotateCcw class="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- FINDINGS TABLE -->
      <div class="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
        <div class="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between text-xs">
          <span class="font-bold text-slate-700">
            Menampilkan <strong>{{ findings.length }}</strong> dari <strong>{{ totalFindings }}</strong> temuan audit
          </span>
          <span class="text-[11px] text-slate-500">
            Klik baris atau tombol "Periksa" untuk membuka perbandingan side-by-side & kontrol otoritas chatbot.
          </span>
        </div>

        <div v-if="isLoadingFindings" class="py-16 text-center text-slate-400">
          <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-sky-600" />
          <span class="text-xs font-medium">Memuat daftar temuan audit...</span>
        </div>

        <div v-else-if="findings.length === 0" class="py-16 px-6 text-center space-y-2">
          <CheckCircle2 class="w-9 h-9 text-emerald-500 mx-auto" />
          <p class="text-sm font-extrabold text-slate-800">Tidak ada temuan yang cocok dengan filter saat ini</p>
          <p class="text-xs text-slate-500">
            Coba ubah filter atau klik <strong>Jalankan Audit Sekarang</strong> untuk memindai ulang database terbaru.
          </p>
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-xs text-left border-collapse">
            <thead class="bg-slate-100/80 border-b border-slate-200 text-[11px] font-bold text-slate-700 uppercase tracking-wide">
              <tr>
                <th class="px-4 py-3">Tipe & Severity</th>
                <th class="px-4 py-3">Indikator & Tahun</th>
                <th class="px-4 py-3">Lokasi Sumber A</th>
                <th class="px-4 py-3">Lokasi B / Kandidat</th>
                <th class="px-4 py-3">Selisih / Bagian Bermasalah</th>
                <th class="px-4 py-3 text-right">Status & Aksi</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr
                v-for="item in findings"
                :key="item.finding_id"
                @click="openFindingDrawer(item.finding_id)"
                class="hover:bg-sky-50/50 transition cursor-pointer align-top"
              >
                <td class="px-4 py-3.5 whitespace-nowrap space-y-1.5">
                  <div>
                    <span
                      class="inline-flex px-2 py-0.5 rounded-full text-[10px] font-black border"
                      :class="getTypeMeta(item.finding_type).badgeClass"
                    >
                      {{ getTypeMeta(item.finding_type).shortLabel }}
                    </span>
                  </div>
                  <div>
                    <span
                      class="inline-flex px-2 py-0.5 rounded-full text-[10px] font-black border"
                      :class="getSeverityMeta(item.severity).badgeClass"
                    >
                      {{ getSeverityMeta(item.severity).label }}
                    </span>
                  </div>
                </td>

                <td class="px-4 py-3.5 max-w-[210px] space-y-1">
                  <p class="font-extrabold text-slate-900 break-words">
                    {{ item.indicator_key || '-' }}
                  </p>
                  <p class="text-[11px] text-slate-500">
                    Tahun <strong class="text-slate-700">{{ item.tahun || '-' }}</strong>
                    • {{ item.kecamatan || 'Kabupaten Demak' }}
                  </p>
                  <p v-if="item.finding_type === 'CHAT_BLIND_SPOT' && item.sample_question" class="text-[11px] italic text-rose-700 line-clamp-2">
                    "{{ item.sample_question }}"
                  </p>
                </td>

                <td class="px-4 py-3.5 max-w-[230px] space-y-1">
                  <template v-if="item.doc_id_a || item.doc_title_a">
                    <p class="font-bold text-slate-800 line-clamp-2">{{ item.doc_title_a || item.doc_id_a }}</p>
                    <p class="text-[11px] text-slate-500 font-mono">
                      <span v-if="item.halaman_a">Hal. {{ item.halaman_a }}</span>
                      <span v-if="item.halaman_a && item.table_number_a"> • </span>
                      <span v-if="item.table_number_a">Tabel {{ item.table_number_a }}</span>
                    </p>
                  </template>
                  <span v-else class="text-[11px] text-slate-400 italic">
                    {{ item.finding_type === 'CHAT_BLIND_SPOT' ? 'Log Chatbot Publik' : '-' }}
                  </span>
                </td>

                <td class="px-4 py-3.5 max-w-[230px] space-y-1">
                  <template v-if="item.doc_id_b || item.doc_title_b">
                    <p class="font-bold text-slate-800 line-clamp-2">{{ item.doc_title_b || item.doc_id_b }}</p>
                    <p class="text-[11px] text-slate-500 font-mono">
                      <span v-if="item.halaman_b">Hal. {{ item.halaman_b }}</span>
                      <span v-if="item.halaman_b && item.table_number_b"> • </span>
                      <span v-if="item.table_number_b">Tabel {{ item.table_number_b }}</span>
                    </p>
                  </template>
                  <template v-else-if="Array.isArray(item.candidate_doc_ids) && item.candidate_doc_ids.length > 0">
                    <p class="text-[11px] font-bold text-rose-800">
                      {{ item.candidate_doc_ids.length }} publikasi kandidat:
                    </p>
                    <div class="flex flex-wrap gap-1">
                      <span
                        v-for="cid in item.candidate_doc_ids.slice(0, 2)"
                        :key="cid"
                        class="px-1.5 py-0.5 rounded bg-rose-50 border border-rose-200 font-mono text-[10px] text-rose-700"
                      >
                        {{ cid }}
                      </span>
                    </div>
                  </template>
                  <span v-else class="text-[11px] text-slate-400 italic">-</span>
                </td>

                <td class="px-4 py-3.5 max-w-[240px] space-y-1">
                  <p v-if="item.row_label || item.col_label" class="text-[11px] font-semibold text-slate-700">
                    {{ item.row_label || '-' }}
                    <span v-if="item.col_label" class="text-slate-400">({{ item.col_label }})</span>
                  </p>
                  <p v-if="item.value_a || item.value_b" class="text-[11px] font-mono text-slate-900">
                    <span class="px-1.5 py-0.5 rounded bg-sky-50 border border-sky-200">{{ item.value_a ?? '-' }}</span>
                    <span class="mx-1 text-slate-400">vs</span>
                    <span class="px-1.5 py-0.5 rounded bg-indigo-50 border border-indigo-200">{{ item.value_b ?? '-' }}</span>
                  </p>
                  <p class="text-[11px] font-bold text-amber-800">
                    {{ item.diff_display || '-' }}
                  </p>
                </td>

                <td class="px-4 py-3.5 whitespace-nowrap text-right space-y-2">
                  <div>
                    <span
                      class="inline-flex px-2.5 py-0.5 rounded-full text-[10px] font-black border"
                      :class="getStatusMeta(item.status).badgeClass"
                    >
                      {{ getStatusMeta(item.status).label }}
                    </span>
                  </div>
                  <div>
                    <button
                      type="button"
                      @click.stop="openFindingDrawer(item.finding_id)"
                      class="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-white hover:bg-sky-50 text-sky-700 border border-sky-200 transition cursor-pointer inline-flex items-center space-x-1"
                    >
                      <Eye class="w-3 h-3" />
                      <span>Periksa</span>
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div
          v-if="totalFindings > pageSize"
          class="px-5 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between text-xs"
        >
          <span class="text-slate-500">
            Halaman <strong>{{ currentPage }}</strong> dari <strong>{{ totalPages }}</strong>
          </span>
          <div class="flex items-center space-x-2">
            <button
              type="button"
              :disabled="currentPage <= 1"
              @click="prevPage"
              class="px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-slate-700 font-bold disabled:opacity-40 hover:bg-slate-100 cursor-pointer inline-flex items-center space-x-1"
            >
              <ChevronLeft class="w-3.5 h-3.5" />
              <span>Sebelumnya</span>
            </button>
            <button
              type="button"
              :disabled="currentPage >= totalPages"
              @click="nextPage"
              class="px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-slate-700 font-bold disabled:opacity-40 hover:bg-slate-100 cursor-pointer inline-flex items-center space-x-1"
            >
              <span>Berikutnya</span>
              <ChevronRight class="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>
    </template>

    <!-- ========================================== -->
    <!-- TAB 2: ATURAN SUMBER UTAMA CHATBOT         -->
    <!-- ========================================== -->
    <template v-else>
      <div class="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
        <div class="px-5 py-4 border-b border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 class="text-sm font-extrabold text-slate-900">
              Aturan Sumber Otoritatif Chatbot (<code class="font-mono text-xs text-emerald-700">data_authority_rules</code>)
            </h3>
            <p class="text-xs text-slate-500 mt-0.5">
              Dokumen yang ditetapkan di sini otomatis diprioritaskan oleh RAGFeeder saat menjawab pertanyaan publik untuk indikator & tahun terkait.
            </p>
          </div>

          <label class="inline-flex items-center space-x-2 text-xs font-semibold text-slate-700 cursor-pointer">
            <input
              v-model="showInactiveRules"
              type="checkbox"
              @change="fetchAuthorityRules"
              class="rounded border-slate-300 text-sky-600 focus:ring-sky-500"
            />
            <span>Tampilkan aturan nonaktif</span>
          </label>
        </div>

        <div v-if="isLoadingRules" class="py-16 text-center text-slate-400">
          <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-emerald-600" />
          <span class="text-xs font-medium">Memuat aturan sumber utama chatbot...</span>
        </div>

        <div v-else-if="authorityRules.length === 0" class="py-16 px-6 text-center space-y-2">
          <ShieldCheck class="w-9 h-9 text-slate-300 mx-auto" />
          <p class="text-sm font-extrabold text-slate-800">Belum ada aturan sumber utama yang aktif</p>
          <p class="text-xs text-slate-500">
            Buka salah satu temuan di tab <strong>Daftar Temuan</strong> lalu klik tombol <strong>Jadikan Publikasi A/B sebagai Sumber Utama Chatbot</strong>.
          </p>
        </div>

        <div v-else class="overflow-x-auto">
          <table class="w-full text-xs text-left border-collapse">
            <thead class="bg-slate-100/80 border-b border-slate-200 text-[11px] font-bold text-slate-700 uppercase">
              <tr>
                <th class="px-4 py-3">Indikator & Lingkup</th>
                <th class="px-4 py-3">Dokumen Sumber Utama</th>
                <th class="px-4 py-3">Alasan Penetapan</th>
                <th class="px-4 py-3">Admin & Waktu</th>
                <th class="px-4 py-3 text-right">Status & Aksi</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="rule in authorityRules" :key="rule.rule_id" class="hover:bg-slate-50 align-top">
                <td class="px-4 py-3.5 space-y-1">
                  <p class="font-extrabold text-slate-900">{{ rule.indicator_key }}</p>
                  <p class="text-[11px] text-slate-500">
                    Tahun <strong>{{ rule.tahun || 'Semua' }}</strong> • {{ rule.kecamatan || 'Kabupaten Demak' }}
                  </p>
                </td>
                <td class="px-4 py-3.5 space-y-1 max-w-xs">
                  <p class="font-bold text-emerald-800">{{ rule.preferred_doc_title || rule.preferred_doc_id }}</p>
                  <p class="text-[11px] font-mono text-slate-500">
                    Doc: {{ rule.preferred_doc_id }}
                    <span v-if="rule.preferred_table_id"> • Table: {{ rule.preferred_table_id }}</span>
                  </p>
                </td>
                <td class="px-4 py-3.5 text-slate-700 max-w-xs">
                  {{ rule.reason || '-' }}
                </td>
                <td class="px-4 py-3.5 text-[11px] text-slate-500 whitespace-nowrap">
                  <p class="font-bold text-slate-700">{{ rule.created_by || 'admin' }}</p>
                  <p>{{ formatAuditTimestamp(rule.updated_at || rule.created_at) }}</p>
                </td>
                <td class="px-4 py-3.5 text-right whitespace-nowrap space-y-2">
                  <div>
                    <span
                      class="inline-flex px-2 py-0.5 rounded-full text-[10px] font-black border"
                      :class="rule.is_active ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-slate-100 text-slate-500 border-slate-200'"
                    >
                      {{ rule.is_active ? 'AKTIF' : 'NONAKTIF' }}
                    </span>
                  </div>
                  <div v-if="rule.is_active">
                    <button
                      type="button"
                      :disabled="deactivatingRuleId === rule.rule_id"
                      @click="handleDeactivateRule(rule.rule_id)"
                      class="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-rose-50 hover:bg-rose-100 disabled:opacity-50 text-rose-700 border border-rose-200 transition cursor-pointer inline-flex items-center space-x-1"
                    >
                      <Trash2 class="w-3 h-3" />
                      <span>Nonaktifkan</span>
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <!-- FINDING DETAIL & TRIAGE DRAWER -->
    <AuditFindingDrawer
      :open="drawerOpen"
      :is-loading="isLoadingDetail"
      :finding="selectedFinding"
      :error-message="detailError"
      :is-saving="isSavingTriage"
      :save-error="saveTriageError"
      :save-success="saveTriageSuccess"
      :is-resyncing="isResyncing"
      :resync-target-doc-id="resyncTargetDocId"
      :resync-status="resyncStatus"
      @close="closeFindingDrawer"
      @save-triage="handleSaveTriage"
      @view-pdf="openPdfViewer"
      @resync-publication="handleResyncPublication"
    />

    <!-- REUSED PUBLICATION PDF MODAL -->
    <PublicationPdfModal
      :open="pdfModalOpen"
      :publication="activePdfPub"
      @close="closePdfViewer"
    />
  </div>
</template>

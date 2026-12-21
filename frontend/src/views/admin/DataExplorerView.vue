<script setup>
import { ref, computed, onMounted } from 'vue'
import {
  Search,
  Database,
  RefreshCw,
  FileText,
  AlertCircle,
  Grid,
  Globe,
  RotateCcw
} from 'lucide-vue-next'
import {
  getPublications,
  getPublicationTables,
  verifyPublication,
  getStatisticalTables,
  getBpsApiTables,
  crossCheckBpsTable,
  getTableDetail,
  getPublicationConversionPreview
} from '../../lib/api'

import PublicationsTab from '../../components/admin/data-explorer/PublicationsTab.vue'
import IndexedTablesTab from '../../components/admin/data-explorer/IndexedTablesTab.vue'
import BpsApiTablesTab from '../../components/admin/data-explorer/BpsApiTablesTab.vue'
import PublicationVerifyModal from '../../components/admin/data-explorer/PublicationVerifyModal.vue'
import ProofOfDataDrawer from '../../components/admin/data-explorer/ProofOfDataDrawer.vue'
import PublicationConversionModal from '../../components/admin/data-explorer/PublicationConversionModal.vue'
import PublicationPdfModal from '../../components/admin/data-explorer/PublicationPdfModal.vue'
import TableCrossCheckModal from '../../components/admin/data-explorer/TableCrossCheckModal.vue'

const KECAMATAN_LIST = [
  'Bonang', 'Demak', 'Dempet', 'Gajah', 'Guntur', 'Karanganyar',
  'Karangawen', 'Karangtengah', 'Kebonagung', 'Mijen', 'Mranggen',
  'Sayung', 'Wedung', 'Wonosalam'
]

// Active Tab ('publications' | 'tables' | 'bps_api')
const activeTab = ref('publications')

// Shared Header Metrics & Error State
const totalPubs = ref(0)
const totalTablesOverall = ref(0)
const totalBpsApiTables = ref(0)
const errorMessage = ref('')

// Tab 1: Publications State
const publications = ref([])
const isLoadingPubs = ref(false)
const pubPage = ref(1)
const pageSize = ref(25)
const pubTotalPages = computed(() => Math.ceil(totalPubs.value / pageSize.value) || 1)

// Tab 2: Indexed PDF Tables State
const indexedTables = ref([])
const totalFilteredTables = ref(0)
const isLoadingIndexedTables = ref(false)
const tablePage = ref(1)
const tableTotalPages = computed(() => Math.ceil(totalFilteredTables.value / pageSize.value) || 1)

// Tab 3: Dedicated BPS Web API Tables State (Separated from PDF)
const bpsApiTables = ref([])
const totalFilteredBpsTables = ref(0)
const bpsApiFacets = ref({ menus: [], submenus: [], subsubmenus: [], counts_by_type: {} })
const isLoadingBpsTables = ref(false)
const bpsTablePage = ref(1)
const bpsTableTotalPages = computed(() => Math.ceil(totalFilteredBpsTables.value / pageSize.value) || 1)
const filterApiSourceType = ref('')
const filterApiMenu = ref('')
const filterApiSubmenu = ref('')
const filterApiSubsubmenu = ref('')

// Cross-Check Modal State (BPS API vs PDF)
const activeCrossCheckModal = ref(false)
const isLoadingCrossCheck = ref(false)
const crossCheckData = ref(null)
const crossCheckError = ref('')

// Unified Filters State
const filterSearch = ref('')
const filterKecamatan = ref('')
const filterTahun = ref('')
const filterKategori = ref('')

// Publications Accordion State
const expandedPubIds = ref(new Set())
const pubTablesCache = ref({})
const isLoadingTables = ref({})

// Document Verification Modal State
const activeVerifyModal = ref(false)
const isVerifying = ref(false)
const verifyData = ref(null)
const copiedChecksum = ref(false)

// Proof of Data Drawer State
const activeDrawer = ref(false)
const isLoadingDetail = ref(false)
const selectedTableData = ref(null)
const detailError = ref('')

// Publication Conversion Preview Modal State
const activeConversionModal = ref(false)
const isLoadingConversion = ref(false)
const conversionData = ref(null)
const conversionError = ref('')

// Publication PDF Viewer Modal State
const activePdfModal = ref(false)
const activePdfPub = ref(null)

const isCurrentTabLoading = computed(() => {
  if (activeTab.value === 'publications') return isLoadingPubs.value
  if (activeTab.value === 'tables') return isLoadingIndexedTables.value
  return isLoadingBpsTables.value
})

const hasActiveFilters = computed(() =>
  Boolean(
    filterSearch.value || filterKecamatan.value || filterTahun.value || filterKategori.value ||
    filterApiSourceType.value || filterApiMenu.value || filterApiSubmenu.value || filterApiSubsubmenu.value
  )
)

let debounceTimer = null

onMounted(() => {
  fetchPublications()
  fetchBpsApiSummaryCount()
})

function switchTab(tab) {
  if (activeTab.value === tab) return
  activeTab.value = tab
  if (tab === 'publications') {
    fetchPublications()
  } else if (tab === 'tables') {
    fetchIndexedTables()
  } else {
    fetchBpsApiTables()
  }
}

function debounceFetch() {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    if (activeTab.value === 'publications') {
      pubPage.value = 1
      fetchPublications()
    } else if (activeTab.value === 'tables') {
      tablePage.value = 1
      fetchIndexedTables()
    } else {
      bpsTablePage.value = 1
      fetchBpsApiTables()
    }
  }, 400)
}

function applyFilters() {
  if (activeTab.value === 'publications') {
    pubPage.value = 1
    fetchPublications()
  } else if (activeTab.value === 'tables') {
    tablePage.value = 1
    fetchIndexedTables()
  } else {
    bpsTablePage.value = 1
    fetchBpsApiTables()
  }
}

function resetFilters() {
  filterSearch.value = ''
  filterKecamatan.value = ''
  filterTahun.value = ''
  filterKategori.value = ''
  filterApiSourceType.value = ''
  filterApiMenu.value = ''
  filterApiSubmenu.value = ''
  filterApiSubsubmenu.value = ''
  applyFilters()
}

function resetApiTaxonomy() {
  filterApiSourceType.value = ''
  filterApiMenu.value = ''
  filterApiSubmenu.value = ''
  filterApiSubsubmenu.value = ''
  bpsTablePage.value = 1
  fetchBpsApiTables()
}

function refreshCurrentTab() {
  if (activeTab.value === 'publications') {
    fetchPublications()
  } else if (activeTab.value === 'tables') {
    fetchIndexedTables()
  } else {
    fetchBpsApiTables()
  }
}

async function fetchPublications() {
  isLoadingPubs.value = true
  errorMessage.value = ''
  expandedPubIds.value.clear()
  pubTablesCache.value = {}
  try {
    const params = {
      search: filterSearch.value || undefined,
      kecamatan: filterKecamatan.value || undefined,
      tahun: filterTahun.value || undefined,
      kategori: filterKategori.value || undefined,
      limit: pageSize.value,
      offset: (pubPage.value - 1) * pageSize.value
    }
    const res = await getPublications(params)
    if (res.success === false || res.error) {
      errorMessage.value = res.error || 'Gagal memuat data dari database PostgreSQL.'
      publications.value = []
      totalPubs.value = 0
    } else {
      publications.value = res.items || []
      totalPubs.value = res.total || 0
      if (res.total_tables_overall !== undefined) {
        totalTablesOverall.value = res.total_tables_overall
      }
    }
  } catch (err) {
    console.error('Error fetching publications:', err)
    errorMessage.value = err.message || 'Koneksi ke backend server gagal.'
    publications.value = []
    totalPubs.value = 0
  } finally {
    isLoadingPubs.value = false
  }
}

async function fetchIndexedTables() {
  isLoadingIndexedTables.value = true
  errorMessage.value = ''
  try {
    const params = {
      search: filterSearch.value || undefined,
      kecamatan: filterKecamatan.value || undefined,
      tahun: filterTahun.value || undefined,
      kategori: filterKategori.value || undefined,
      limit: pageSize.value,
      offset: (tablePage.value - 1) * pageSize.value
    }
    const res = await getStatisticalTables(params)
    if (res.success === false || res.error) {
      errorMessage.value = res.error || 'Gagal memuat daftar tabel dari database PostgreSQL.'
      indexedTables.value = []
      totalFilteredTables.value = 0
    } else {
      indexedTables.value = res.items || []
      totalFilteredTables.value = res.total || 0
    }
  } catch (err) {
    console.error('Error fetching indexed tables:', err)
    errorMessage.value = err.message || 'Koneksi ke backend server gagal.'
    indexedTables.value = []
    totalFilteredTables.value = 0
  } finally {
    isLoadingIndexedTables.value = false
  }
}

function prevPubPage() {
  if (pubPage.value > 1) {
    pubPage.value--
    fetchPublications()
  }
}

function nextPubPage() {
  if (pubPage.value < pubTotalPages.value) {
    pubPage.value++
    fetchPublications()
  }
}

function prevTablePage() {
  if (tablePage.value > 1) {
    tablePage.value--
    fetchIndexedTables()
  }
}

function nextTablePage() {
  if (tablePage.value < tableTotalPages.value) {
    tablePage.value++
    fetchIndexedTables()
  }
}

async function fetchBpsApiSummaryCount() {
  try {
    const res = await getBpsApiTables({ limit: 1, offset: 0 })
    if (res?.success) {
      const counts = res.facets?.counts_by_type || {}
      totalBpsApiTables.value = (counts.bps_api_statictable || 0) + (counts.bps_api_dynamic || 0)
    }
  } catch {
    // non-fatal badge fetch
  }
}

async function fetchBpsApiTables() {
  isLoadingBpsTables.value = true
  errorMessage.value = ''
  try {
    const params = {
      search: filterSearch.value || undefined,
      tahun: filterTahun.value || undefined,
      source_type: filterApiSourceType.value || undefined,
      menu_name: filterApiMenu.value || undefined,
      submenu_name: filterApiSubmenu.value || undefined,
      subsubmenu_name: filterApiSubsubmenu.value || undefined,
      limit: pageSize.value,
      offset: (bpsTablePage.value - 1) * pageSize.value
    }
    const res = await getBpsApiTables(params)
    if (res.success === false || res.error) {
      errorMessage.value = res.error || 'Gagal memuat tabel Web API BPS.'
      bpsApiTables.value = []
      totalFilteredBpsTables.value = 0
    } else {
      bpsApiTables.value = res.items || []
      totalFilteredBpsTables.value = res.total || 0
      bpsApiFacets.value = res.facets || { menus: [], submenus: [], subsubmenus: [], counts_by_type: {} }
      const counts = bpsApiFacets.value.counts_by_type || {}
      totalBpsApiTables.value = (counts.bps_api_statictable || 0) + (counts.bps_api_dynamic || 0)
    }
  } catch (err) {
    console.error('Error fetching BPS API tables:', err)
    errorMessage.value = err.message || 'Koneksi ke backend server gagal.'
    bpsApiTables.value = []
    totalFilteredBpsTables.value = 0
  } finally {
    isLoadingBpsTables.value = false
  }
}

function prevBpsTablePage() {
  if (bpsTablePage.value > 1) {
    bpsTablePage.value--
    fetchBpsApiTables()
  }
}

function nextBpsTablePage() {
  if (bpsTablePage.value < bpsTableTotalPages.value) {
    bpsTablePage.value++
    fetchBpsApiTables()
  }
}

async function openCrossCheck({ tableId, pdfTableId = '', searchPdf = '' }) {
  activeCrossCheckModal.value = true
  isLoadingCrossCheck.value = true
  crossCheckError.value = ''
  try {
    const res = await crossCheckBpsTable(tableId, {
      pdf_table_id: pdfTableId || undefined,
      search_pdf: searchPdf || undefined
    })
    crossCheckData.value = res
  } catch (err) {
    crossCheckError.value = err.message || 'Gagal memuat data cross-check dengan PDF publikasi.'
  } finally {
    isLoadingCrossCheck.value = false
  }
}

function openCrossCheckForTable(tableId) {
  crossCheckData.value = null
  openCrossCheck({ tableId })
}

function closeCrossCheckModal() {
  activeCrossCheckModal.value = false
  crossCheckData.value = null
  crossCheckError.value = ''
}

async function togglePublication(docId) {
  if (expandedPubIds.value.has(docId)) {
    expandedPubIds.value.delete(docId)
  } else {
    expandedPubIds.value.add(docId)
    if (!pubTablesCache.value[docId]) {
      await refreshPublicationTables(docId)
    }
  }
}

async function refreshPublicationTables(docId) {
  isLoadingTables.value[docId] = true
  try {
    const res = await getPublicationTables(docId)
    pubTablesCache.value[docId] = res.items || []
  } catch (err) {
    console.error(`Error fetching tables for publication ${docId}:`, err)
    pubTablesCache.value[docId] = []
  } finally {
    isLoadingTables.value[docId] = false
  }
}

async function openVerifyModal(docId) {
  activeVerifyModal.value = true
  isVerifying.value = true
  verifyData.value = null
  copiedChecksum.value = false
  try {
    const res = await verifyPublication(docId)
    verifyData.value = res.data
  } catch (err) {
    alert(`Gagal memverifikasi dokumen publikasi: ${err.message}`)
    activeVerifyModal.value = false
  } finally {
    isVerifying.value = false
  }
}

function closeVerifyModal() {
  activeVerifyModal.value = false
  verifyData.value = null
  copiedChecksum.value = false
}

function copyChecksum(text) {
  if (!text) return
  navigator.clipboard.writeText(text).then(() => {
    copiedChecksum.value = true
    setTimeout(() => {
      copiedChecksum.value = false
    }, 2000)
  })
}

async function openProofOfData(tableId) {
  activeDrawer.value = true
  isLoadingDetail.value = true
  selectedTableData.value = null
  detailError.value = ''
  try {
    const res = await getTableDetail(tableId)
    selectedTableData.value = res.data
  } catch (err) {
    detailError.value = err.message || 'Gagal memuat detail tabel dari database.'
  } finally {
    isLoadingDetail.value = false
  }
}

function closeDrawer() {
  activeDrawer.value = false
  selectedTableData.value = null
  detailError.value = ''
}

async function openConversionPreview(docId) {
  activeConversionModal.value = true
  isLoadingConversion.value = true
  conversionData.value = null
  conversionError.value = ''
  try {
    const res = await getPublicationConversionPreview(docId)
    conversionData.value = res
  } catch (err) {
    conversionError.value = err.message || 'Gagal memuat pratinjau hasil konversi publikasi.'
  } finally {
    isLoadingConversion.value = false
  }
}

function closeConversionModal() {
  activeConversionModal.value = false
  conversionData.value = null
  conversionError.value = ''
}

function openPdfViewer(pub) {
  activePdfPub.value = pub
  activePdfModal.value = true
}

function closePdfViewer() {
  activePdfModal.value = false
  activePdfPub.value = null
}
</script>

<template>
  <div class="space-y-4 sm:space-y-6 max-w-7xl mx-auto">
    <!-- Header & Tab Switcher -->
    <div class="admin-data-header space-y-4 sm:space-y-5">
      <div class="admin-page-hero admin-data-hero flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div class="admin-page-hero-copy">
          <h2 class="text-xl font-black text-slate-900 tracking-tight flex items-center space-x-2">
            <span>Publikasi &amp; Data Explorer</span>
          </h2>
          <p class="text-xs sm:text-sm text-slate-500 mt-1">
            Periksa berkas PDF publikasi resmi BPS, hasil konversinya, dan seluruh tabel statistik yang sudah terindeks.
          </p>
        </div>

        <div class="admin-page-hero-actions admin-data-metrics">
          <span class="justify-center px-2.5 sm:px-3 py-2 sm:py-1.5 bg-sky-50 text-sky-800 border border-sky-200 rounded-xl text-xs font-black flex items-center space-x-1.5">
            <span>{{ totalPubs.toLocaleString('id-ID') }} publikasi resmi</span>
          </span>
          <span class="justify-center px-2.5 sm:px-3 py-2 sm:py-1.5 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-xl text-xs font-black flex items-center space-x-1.5">
            <span>{{ totalTablesOverall.toLocaleString('id-ID') }} tabel terindeks</span>
          </span>
          <span class="justify-center px-2.5 sm:px-3 py-2 sm:py-1.5 bg-violet-50 text-violet-800 border border-violet-200 rounded-xl text-xs font-black flex items-center space-x-1.5">
            <span>{{ totalBpsApiTables.toLocaleString('id-ID') }} tabel Web API</span>
          </span>
        </div>
      </div>

      <!-- Segmented Tabs -->
      <div class="admin-data-tabs border-t border-slate-100 pt-3 sm:pt-4 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <div class="grid w-full grid-cols-3 rounded-xl bg-slate-100 p-1 border border-slate-200 sm:inline-flex sm:w-auto">
          <button
            type="button"
            @click="switchTab('publications')"
            class="min-w-0 px-1.5 sm:px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center justify-center gap-1 sm:gap-2"
            :class="activeTab === 'publications'
              ? 'bg-white text-sky-800 shadow-2xs border border-slate-200/80'
              : 'text-slate-600 hover:text-slate-900'"
          >
            <FileText class="w-4 h-4" :class="activeTab === 'publications' ? 'text-sky-600' : 'text-slate-400'" />
            <span class="sm:hidden">Publikasi</span>
            <span class="hidden sm:inline">Katalog Publikasi (PDF & Hasil Konversi)</span>
            <span class="hidden sm:inline-flex px-1.5 py-0.5 rounded-full text-[10px] font-black bg-sky-100 text-sky-800">
              {{ totalPubs }}
            </span>
          </button>

          <button
            type="button"
            @click="switchTab('tables')"
            class="min-w-0 px-1.5 sm:px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center justify-center gap-1 sm:gap-2"
            :class="activeTab === 'tables'
              ? 'bg-white text-emerald-800 shadow-2xs border border-slate-200/80'
              : 'text-slate-600 hover:text-slate-900'"
          >
            <Grid class="w-4 h-4" :class="activeTab === 'tables' ? 'text-emerald-600' : 'text-slate-400'" />
            <span class="sm:hidden">Tabel PDF</span>
            <span class="hidden sm:inline">Tabel PDF Terindeks</span>
            <span class="hidden sm:inline-flex px-1.5 py-0.5 rounded-full text-[10px] font-black bg-emerald-100 text-emerald-800">
              {{ totalTablesOverall.toLocaleString('id-ID') }}
            </span>
          </button>

          <button
            type="button"
            @click="switchTab('bps_api')"
            class="min-w-0 px-1.5 sm:px-4 py-2 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center justify-center gap-1 sm:gap-2"
            :class="activeTab === 'bps_api'
              ? 'bg-white text-indigo-800 shadow-2xs border border-slate-200/80'
              : 'text-slate-600 hover:text-slate-900'"
          >
            <Globe class="w-4 h-4" :class="activeTab === 'bps_api' ? 'text-indigo-600' : 'text-slate-400'" />
            <span class="sm:hidden">Web API</span>
            <span class="hidden sm:inline">Tabel Web API BPS</span>
            <span class="hidden sm:inline-flex px-1.5 py-0.5 rounded-full text-[10px] font-black bg-indigo-100 text-indigo-800">
              {{ totalBpsApiTables.toLocaleString('id-ID') }}
            </span>
          </button>
        </div>

        <button
          type="button"
          @click="refreshCurrentTab"
          class="self-end sm:self-auto px-3 py-2 rounded-xl text-xs font-bold bg-slate-50 hover:bg-slate-100 text-slate-700 border border-slate-200 transition cursor-pointer inline-flex items-center space-x-1.5"
        >
          <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': isCurrentTabLoading }" />
          <span>Muat Ulang</span>
        </button>
      </div>
    </div>

    <!-- ERROR BANNER -->
    <div
      v-if="errorMessage"
      class="bg-rose-50 border border-rose-200 rounded-2xl p-4 sm:p-5 shadow-xs flex items-start space-x-3.5"
    >
      <div class="p-2 bg-rose-100 rounded-xl text-rose-700 shrink-0 mt-0.5">
        <AlertCircle class="w-5 h-5 text-rose-600" />
      </div>
      <div class="flex-1 space-y-1.5">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h4 class="text-xs font-black text-rose-900 tracking-tight">
            Koneksi ke Basis Data PostgreSQL (10.133.21.24:5433) Terputus
          </h4>
          <button
            type="button"
            @click="refreshCurrentTab"
            class="px-3 py-1 bg-rose-700 hover:bg-rose-800 text-white rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-1.5 shrink-0 self-start sm:self-auto"
          >
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': isCurrentTabLoading }" />
            <span>Coba Hubungkan Lagi</span>
          </button>
        </div>
        <p class="text-xs text-rose-800 leading-relaxed">
          Sistem tidak dapat mengambil katalog data dari server BPS Demak (<strong>Timeout / Jaringan Tidak Terjangkau</strong>).
          Pastikan perangkat <strong>terhubung ke VPN BPS (FortiClient)</strong> atau berada dalam jaringan intranet kantor BPS Demak.
        </p>
        <div class="text-[11px] font-mono text-rose-700 bg-rose-100/70 px-2.5 py-1.5 rounded-lg border border-rose-200 break-all">
          Detail Error: {{ errorMessage }}
        </div>
      </div>
    </div>

    <!-- FILTER TOOLBAR -->
    <div class="bg-white border border-slate-200 rounded-2xl p-4 sm:p-5 shadow-xs space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
        <div>
          <label class="block text-[11px] font-bold text-slate-600 mb-1">
            {{ activeTab === 'publications' ? 'Cari Judul / ID Publikasi:' : 'Cari Judul / Topik Tabel:' }}
          </label>
          <div class="relative">
            <input
              v-model="filterSearch"
              @input="debounceFetch"
              type="text"
              :placeholder="activeTab === 'publications' ? 'Contoh: Demak Dalam Angka, Sensus...' : 'Contoh: Jumlah Penduduk, Luas Panen, IPM...'"
              class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl pl-8 pr-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
            />
            <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
          </div>
        </div>

        <div v-if="activeTab !== 'bps_api'">
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Wilayah / Kecamatan:</label>
          <select
            v-model="filterKecamatan"
            @change="applyFilters"
            class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
          >
            <option value="">Semua Wilayah (Kabupaten & Kecamatan)</option>
            <option value="Kabupaten Demak">Kabupaten Demak (Level Kabupaten)</option>
            <option v-for="kec in KECAMATAN_LIST" :key="kec" :value="kec">{{ kec }}</option>
          </select>
        </div>

        <div>
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Tahun Rilis / Data:</label>
          <select
            v-model="filterTahun"
            @change="applyFilters"
            class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
          >
            <option value="">Semua Tahun</option>
            <option value="2026">2026</option>
            <option value="2025">2025</option>
            <option value="2024">2024</option>
            <option value="2023">2023</option>
            <option value="2022">2022</option>
            <option value="2021">2021</option>
            <option value="2020">2020</option>
            <option value="2019">2019</option>
            <option value="2018">2018</option>
          </select>
        </div>

        <div v-if="activeTab !== 'bps_api'">
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Kategori Data:</label>
          <div class="flex items-center space-x-2">
            <select
              v-model="filterKategori"
              @change="applyFilters"
              class="flex-1 text-xs bg-slate-50 border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <option value="">Semua Kategori</option>
              <option value="Statistik Umum">Statistik Umum</option>
              <option value="Sosial">Sosial & IPM</option>
              <option value="Ekonomi">Ekonomi & PDRB</option>
              <option value="Pertanian">Pertanian & Pangan</option>
              <option value="Kependudukan">Kependudukan</option>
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

    <!-- TAB 1: PUBLICATIONS CATALOG -->
    <PublicationsTab
      v-if="activeTab === 'publications'"
      :publications="publications"
      :total-pubs="totalPubs"
      :is-loading="isLoadingPubs"
      :error-message="errorMessage"
      :current-page="pubPage"
      :total-pages="pubTotalPages"
      :page-size="pageSize"
      :expanded-pub-ids="expandedPubIds"
      :pub-tables-cache="pubTablesCache"
      :is-loading-tables="isLoadingTables"
      @toggle-publication="togglePublication"
      @refresh-tables="refreshPublicationTables"
      @verify-publication="openVerifyModal"
      @preview-conversion="openConversionPreview"
      @view-pdf="openPdfViewer"
      @open-table-detail="openProofOfData"
      @prev-page="prevPubPage"
      @next-page="nextPubPage"
    />

    <!-- TAB 2: INDEXED STATISTICAL TABLES (PDF EXTRACTION) -->
    <IndexedTablesTab
      v-else-if="activeTab === 'tables'"
      :tables="indexedTables"
      :total-tables="totalFilteredTables"
      :is-loading="isLoadingIndexedTables"
      :error-message="errorMessage"
      :current-page="tablePage"
      :total-pages="tableTotalPages"
      :page-size="pageSize"
      @open-table-detail="openProofOfData"
      @preview-publication="openConversionPreview"
      @prev-page="prevTablePage"
      @next-page="nextTablePage"
    />

    <!-- TAB 3: DEDICATED BPS WEB API TABLES (STATIC & DYNAMIC + CROSS-CHECK) -->
    <BpsApiTablesTab
      v-else
      :tables="bpsApiTables"
      :total-tables="totalFilteredBpsTables"
      :facets="bpsApiFacets"
      v-model:filterSourceType="filterApiSourceType"
      v-model:filterMenu="filterApiMenu"
      v-model:filterSubmenu="filterApiSubmenu"
      v-model:filterSubsubmenu="filterApiSubsubmenu"
      :is-loading="isLoadingBpsTables"
      :error-message="errorMessage"
      :current-page="bpsTablePage"
      :total-pages="bpsTableTotalPages"
      :page-size="pageSize"
      @apply-filters="applyFilters"
      @reset-taxonomy="resetApiTaxonomy"
      @open-table-detail="openProofOfData"
      @open-cross-check="openCrossCheckForTable"
      @prev-page="prevBpsTablePage"
      @next-page="nextBpsTablePage"
    />

    <TableCrossCheckModal
      :open="activeCrossCheckModal"
      :is-loading="isLoadingCrossCheck"
      :cross-check-data="crossCheckData"
      :error-message="crossCheckError"
      @close="closeCrossCheckModal"
      @select-pdf-candidate="openCrossCheck"
      @search-pdf-candidates="openCrossCheck"
      @view-pdf="openPdfViewer"
    />

    <!-- MODALS & DRAWER -->
    <PublicationVerifyModal
      :open="activeVerifyModal"
      :is-verifying="isVerifying"
      :verify-data="verifyData"
      :copied-checksum="copiedChecksum"
      @close="closeVerifyModal"
      @copy-checksum="copyChecksum"
      @view-pdf="openPdfViewer"
    />

    <PublicationConversionModal
      :open="activeConversionModal"
      :is-loading="isLoadingConversion"
      :conversion-data="conversionData"
      :error-message="conversionError"
      @close="closeConversionModal"
      @open-table-detail="openProofOfData"
      @view-pdf="openPdfViewer"
    />

    <ProofOfDataDrawer
      :open="activeDrawer"
      :is-loading="isLoadingDetail"
      :table-data="selectedTableData"
      :error-message="detailError"
      @close="closeDrawer"
      @view-pdf="openPdfViewer"
    />

    <PublicationPdfModal
      :open="activePdfModal"
      :publication="activePdfPub"
      @close="closePdfViewer"
    />
  </div>
</template>

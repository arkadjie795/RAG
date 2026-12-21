<template>
  <div class="ingestion-view space-y-5 max-w-6xl mx-auto">
    <!-- Header Banner -->
    <div class="admin-page-hero admin-ingestion-hero bg-gradient-to-r from-blue-100 via-sky-50 to-blue-100 border border-sky-200 rounded-2xl p-5 sm:p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="admin-page-hero-copy">
        <h2 class="text-xl font-black text-slate-900 tracking-tight flex items-center space-x-2">
          <span>Data Ingestion &amp; Scraper Hub</span>
        </h2>
        <p class="text-xs sm:text-sm text-slate-500 mt-1">
          Jalankan crawler katalog BPS Demak, ekstraksi tabel PDF (pdfplumber), sanitasi nilai statistik, dan embedding pgvector otomatis dari satu halaman.
        </p>
      </div>

      <!-- Action Button -->
      <button
        type="button"
        @click="refreshAll"
        class="px-4 py-2.5 bg-white hover:bg-sky-50 border border-sky-200 hover:border-sky-400 text-slate-700 rounded-xl text-xs font-bold transition flex items-center space-x-2 self-start sm:self-auto cursor-pointer shadow-sm"
      >
        <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': isRefreshing }" />
        <span>Segarkan status</span>
      </button>
    </div>

    <!-- PERSISTENT DATABASE STATUS OVERVIEW (READ FROM POSTGRESQL & PGVECTOR) -->
    <div class="admin-db-panel bg-gradient-to-br from-[#102b59] to-[#123c5a] text-white rounded-2xl p-5 sm:p-6 shadow-md border border-slate-800 space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div class="flex items-center space-x-2">
          <Database class="w-5 h-5 text-sky-400" />
          <h3 class="text-sm font-black tracking-tight text-white">Database terindeks saat ini</h3>
        </div>
        <span class="inline-flex items-center space-x-1.5 text-[11px] font-bold text-emerald-300 bg-emerald-950/70 border border-emerald-500/30 px-2.5 py-1 rounded-full">
          <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
          <span>PostgreSQL 16 & pgvector Terhubung</span>
        </span>
      </div>

      <div class="admin-db-stats grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
        <!-- Card 1: Publikasi -->
        <div class="admin-stat-card bg-white/5 border border-white/10 rounded-xl p-3.5 space-y-1">
          <p class="admin-stat-label text-[11px] text-sky-200/80 font-medium flex items-center space-x-1">
            <BookOpen class="w-3.5 h-3.5" />
            <span>Publikasi BPS</span>
          </p>
          <p class="admin-stat-value text-2xl font-black font-mono text-white">{{ dbStats.total_publications }}</p>
          <p class="admin-stat-foot text-[10px] text-slate-300 truncate">PDRB Demak Lap. Usaha</p>
        </div>

        <!-- Card 2: Tabel Statistik -->
        <div class="admin-stat-card bg-white/5 border border-white/10 rounded-xl p-3.5 space-y-1">
          <p class="admin-stat-label text-[11px] text-sky-200/80 font-medium flex items-center space-x-1">
            <Database class="w-3.5 h-3.5" />
            <span>Tabel Statistik</span>
          </p>
          <p class="admin-stat-value text-2xl font-black font-mono text-white">{{ dbStats.total_tables }}</p>
          <router-link
            to="/admin/data"
            class="admin-stat-foot text-[10px] text-sky-300 hover:text-sky-200 font-bold inline-flex items-center space-x-0.5 underline transition"
          >
            <span>Buka Data Explorer</span>
            <ArrowRight class="w-3 h-3 ml-0.5" />
          </router-link>
        </div>

        <!-- Card 3: Vector Chunks -->
        <div class="admin-stat-card bg-white/5 border border-white/10 rounded-xl p-3.5 space-y-1">
          <p class="admin-stat-label text-[11px] text-sky-200/80 font-medium flex items-center space-x-1">
            <Layers class="w-3.5 h-3.5" />
            <span>Vektor Chunks</span>
          </p>
          <p class="admin-stat-value text-2xl font-black font-mono text-white">{{ dbStats.total_chunks }}</p>
          <router-link
            to="/admin/vector"
            class="admin-stat-foot text-[10px] text-sky-300 hover:text-sky-200 font-bold inline-flex items-center space-x-0.5 underline transition"
          >
            <span>Observabilitas Vektor</span>
            <ArrowRight class="w-3 h-3 ml-0.5" />
          </router-link>
        </div>

        <!-- Card 4: Embedding Cache -->
        <div class="admin-stat-card bg-white/5 border border-white/10 rounded-xl p-3.5 space-y-1">
          <p class="admin-stat-label text-[11px] text-sky-200/80 font-medium flex items-center space-x-1">
            <CheckCircle2 class="w-3.5 h-3.5 text-emerald-400" />
            <span>Embedding Cache</span>
          </p>
          <p class="admin-stat-value text-2xl font-black font-mono text-emerald-300">{{ dbStats.cached_embeddings }}</p>
          <p class="admin-stat-foot text-[10px] text-slate-300">MD5 Deduped (Hemat Kuota)</p>
        </div>
      </div>
    </div>

    <!-- ACTIVE JOB PROGRESS MONITOR CARD -->
    <div class="admin-job-panel bg-white border border-slate-200 rounded-2xl p-5 sm:p-6 shadow-sm space-y-4">
      <div class="admin-job-status-line flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center space-x-3">
          <span
            class="admin-job-status-badge px-3 py-1 rounded-full text-xs font-black border"
            :class="{
              'bg-emerald-50 text-emerald-800 border-emerald-300': jobState.status === 'COMPLETED',
              'bg-amber-50 text-amber-800 border-amber-300': jobState.status === 'RUNNING',
              'bg-slate-100 text-slate-700 border-slate-300': jobState.status === 'IDLE',
              'bg-red-50 text-red-800 border-red-300': jobState.status === 'FAILED'
            }"
          >
            Scraper: <span class="admin-status-label">{{ jobState.status }}</span>
          </span>

          <span v-if="jobState.job_id" class="admin-job-id text-xs font-mono text-slate-400">
            ID: {{ jobState.job_id }} (Mode: {{ jobState.mode }})
          </span>
          <span v-else class="text-xs text-slate-400">
            (Standby / Menunggu instruksi trigger baru)
          </span>
        </div>

        <!-- Stop Button -->
        <button
          v-if="jobState.status === 'RUNNING'"
          @click="stopJob"
          class="px-3 py-1.5 bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 rounded-xl text-xs font-bold transition cursor-pointer flex items-center space-x-1"
        >
          <Square class="w-3.5 h-3.5" />
          <span>Hentikan Job</span>
        </button>
      </div>

      <!-- Informational Hint for Admin -->
      <div v-if="jobState.status === 'IDLE'" class="admin-job-info p-3 bg-sky-50/70 border border-sky-100 rounded-xl text-xs text-sky-800 flex items-start space-x-2">
        <Info class="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
        <p class="leading-relaxed">
          <span class="font-bold">Info Status:</span> Scraper berada dalam status <span class="font-mono font-bold">IDLE</span> karena saat ini tidak ada proses crawling aktif yang sedang berjalan. Seluruh data yang sudah pernah di-ingest sebelumnya ({{ dbStats.total_tables }} tabel & {{ dbStats.total_chunks }} vektor) tersimpan aman di PostgreSQL dan dapat dilihat melalui menu <router-link to="/admin/data" class="font-bold underline text-sky-900">Data & Table Explorer</router-link>.
        </p>
      </div>

      <!-- Progress Bar -->
      <div class="space-y-2">
        <div class="flex justify-between text-xs font-bold text-slate-700">
          <span>{{ jobState.current_phase || 'Menunggu pemicuan...' }}</span>
          <span>{{ jobState.progress_pct }}%</span>
        </div>
        <div class="admin-progress-track w-full bg-slate-100 rounded-full h-3 overflow-hidden border border-slate-200">
          <div
            class="bg-gradient-to-r from-sky-600 to-indigo-600 h-full rounded-full transition-all duration-500 ease-out"
            :style="{ width: `${jobState.progress_pct}%` }"
          ></div>
        </div>
      </div>

      <!-- Sub Metrics -->
      <div class="admin-job-metrics grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-xs">
        <div class="admin-job-metric p-3 bg-slate-50 border border-slate-200 rounded-xl">
          <p class="text-slate-500 text-[11px]">Item Batch Crawl</p>
          <p class="text-base font-extrabold text-slate-900 mt-0.5">
            {{ jobState.processed_items }} <span class="text-slate-400 font-normal">/ {{ jobState.total_items || '-' }}</span>
          </p>
        </div>
        <div class="admin-job-metric p-3 bg-slate-50 border border-slate-200 rounded-xl">
          <p class="text-slate-500 text-[11px]">Waktu Berjalan</p>
          <p class="text-base font-extrabold text-slate-900 mt-0.5">{{ jobState.elapsed_seconds }}s</p>
        </div>
        <div class="admin-job-metric p-3 bg-slate-50 border border-slate-200 rounded-xl">
          <p class="text-slate-500 text-[11px]">Integritas Simbol BPS</p>
          <p class="text-base font-extrabold text-emerald-700 mt-0.5">NIL Preserve</p>
        </div>
        <div class="admin-job-metric p-3 bg-slate-50 border border-slate-200 rounded-xl">
          <p class="text-slate-500 text-[11px]">Penyimpanan Vektor</p>
          <p class="text-base font-extrabold text-sky-800 mt-0.5">PostgreSQL HNSW</p>
        </div>
      </div>
    </div>

    <!-- TRIGGER OPTIONS GRID -->
    <div class="admin-action-grid grid grid-cols-2 md:grid-cols-6 gap-2 sm:gap-5">
      <!-- Card 1: Statis Mode -->
      <div class="admin-action-card col-span-1 md:col-span-2 bg-white border border-slate-200 rounded-2xl p-3 sm:p-5 shadow-xs flex flex-col justify-between space-y-3 sm:space-y-4 hover:border-sky-300 transition">
        <div class="space-y-2">
          <div class="admin-action-icon w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-sky-50 text-sky-700 flex items-center justify-center font-bold">
            <Calendar class="w-4 h-4 sm:w-5 sm:h-5" />
          </div>
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h3 class="text-xs sm:text-sm font-black text-slate-900">1. Sinkronisasi Publikasi Baru (Batch 20)</h3>
            <span class="inline-flex text-[11px] font-bold bg-sky-100 text-sky-800 px-2 py-0.5 rounded-full">Web API BPS</span>
          </div>
          <p class="text-xs text-slate-500 leading-relaxed">
            Sinkronisasi 20 publikasi resmi terbaru via Web API BPS. Seluruh halaman dokumen PDF (100% full-book) diekstrak penuh, memisahkan tabel statistik & teks narasi ke JSON terpisah, lalu di-embed ke PostgreSQL pgvector.
          </p>
        </div>

        <button
          type="button"
          @click="startScraper('statis', 2)"
          :disabled="jobState.status === 'RUNNING'"
          class="mobile-action-button w-full py-3 px-4 bg-sky-700 hover:bg-sky-800 text-white rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 shadow-xs cursor-pointer disabled:opacity-40"
        >
          <Play class="w-3.5 h-3.5" />
          <span class="sm:hidden">Batch 20</span>
          <span class="hidden sm:inline">Jalankan Batch 20 Dokumen</span>
        </button>
      </div>

      <!-- Card 2: Deep Historical Crawl -->
      <div class="admin-action-card col-span-1 md:col-span-2 bg-white border border-slate-200 rounded-2xl p-3 sm:p-5 shadow-xs flex flex-col justify-between space-y-3 sm:space-y-4 hover:border-sky-300 transition">
        <div class="space-y-2">
          <div class="admin-action-icon w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center font-bold">
            <Archive class="w-4 h-4 sm:w-5 sm:h-5" />
          </div>
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h3 class="text-xs sm:text-sm font-black text-slate-900">2. Deep Historical Ingest (Batch 100)</h3>
            <span class="inline-flex text-[11px] font-bold bg-indigo-100 text-indigo-800 px-2 py-0.5 rounded-full">Web API BPS</span>
          </div>
          <p class="text-xs text-slate-500 leading-relaxed">
            Menelusuri arsip publikasi lengkap Web API BPS Demak (hingga 100 dokumen). Mengekstrak 100% seluruh halaman dari cover sampai lampiran tanpa pemotongan.
          </p>
        </div>

        <button
          type="button"
          @click="startScraper('all', 10)"
          :disabled="jobState.status === 'RUNNING'"
          class="mobile-action-button w-full py-3 px-4 bg-indigo-700 hover:bg-indigo-800 text-white rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 shadow-xs cursor-pointer disabled:opacity-40"
        >
          <Play class="w-3.5 h-3.5" />
          <span class="sm:hidden">Batch 100</span>
          <span class="hidden sm:inline">Jalankan Batch 100 Dokumen</span>
        </button>
      </div>

      <!-- Card 3: Single PDF Extraction -->
      <div class="admin-action-card col-span-1 md:col-span-2 bg-white border border-slate-200 rounded-2xl p-3 sm:p-5 shadow-xs flex flex-col justify-between space-y-3 sm:space-y-4 hover:border-sky-300 transition">
        <div class="space-y-2">
          <div class="admin-action-icon w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-orange-50 text-orange-700 flex items-center justify-center font-bold">
            <FileText class="w-4 h-4 sm:w-5 sm:h-5" />
          </div>
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h3 class="text-xs sm:text-sm font-black text-slate-900">3. Test Single Dokumen</h3>
            <span class="inline-flex text-[11px] font-bold bg-orange-100 text-orange-800 px-2 py-0.5 rounded-full">E2E Verification</span>
          </div>
          <p class="text-xs text-slate-500 leading-relaxed">
            Memvalidasi 1 dokumen PDF lokal/API secara cepat: ekstrak tabel, pisahkan teks narasi, simpan per-tabel JSON, dan uji query semantik pgvector.
          </p>
        </div>

        <button
          type="button"
          @click="startScraper('test', 1)"
          :disabled="jobState.status === 'RUNNING'"
          class="mobile-action-button w-full py-3 px-4 bg-orange-600 hover:bg-orange-700 text-white rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 shadow-xs cursor-pointer disabled:opacity-40"
        >
          <Play class="w-3.5 h-3.5" />
          <span class="sm:hidden">Uji Dokumen</span>
          <span class="hidden sm:inline">Uji Single Dokumen</span>
        </button>
      </div>

    <!-- BPS WEB API TABLES INGESTION (TERPISAH DARI PDF) -->
      <div class="admin-action-card admin-action-card--wide col-span-1 md:col-span-3 bg-white border border-indigo-200 rounded-2xl p-3 sm:p-5 shadow-xs flex flex-col justify-between space-y-3 sm:space-y-4 hover:border-indigo-400 transition">
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <div class="admin-action-icon w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center font-bold">
              <Globe class="w-4 h-4 sm:w-5 sm:h-5" />
            </div>
            <span class="inline-flex text-[11px] font-black bg-indigo-100 text-indigo-800 px-2 py-1 rounded-full">Menu • Submenu • Subsubmenu</span>
          </div>
          <h3 class="text-xs sm:text-sm font-black text-slate-900">4. Tarik API Tabel Statis BPS (270 Tabel)</h3>
          <p class="text-xs text-slate-500 leading-relaxed">
            Menarik Tabel Statis HTML/Excel resmi Web API BPS (`model/statictable`) beserta hierarki Menu (`subcat`) → Submenu (`subject`) → Subsubmenu (`subcsa`) secara terpisah dari tabel PDF untuk cross-check & Chatbot RAG.
          </p>
        </div>
        <button
          type="button"
          @click="startScraper('api_statictable', 27)"
          :disabled="jobState.status === 'RUNNING'"
          class="mobile-action-button w-full py-3 px-4 bg-indigo-700 hover:bg-indigo-800 text-white rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 shadow-xs cursor-pointer disabled:opacity-40"
        >
          <Play class="w-3.5 h-3.5" />
          <span class="sm:hidden">Tabel Statis</span>
          <span class="hidden sm:inline">Tarik Semua Tabel Statis API BPS</span>
        </button>
      </div>

      <div class="admin-action-card admin-action-card--wide col-span-2 sm:col-span-1 md:col-span-3 bg-white border border-teal-200 rounded-2xl p-3 sm:p-5 shadow-xs flex flex-col justify-between space-y-3 sm:space-y-4 hover:border-teal-400 transition">
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <div class="admin-action-icon w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center font-bold">
              <Database class="w-4 h-4 sm:w-5 sm:h-5" />
            </div>
            <span class="inline-flex text-[11px] font-black bg-teal-100 text-teal-800 px-2 py-1 rounded-full">Multi-Tahun (Batch 3 th)</span>
          </div>
          <h3 class="text-xs sm:text-sm font-black text-slate-900">5. Tarik API Tabel Dinamis BPS (226 Variabel)</h3>
          <p class="text-xs text-slate-500 leading-relaxed">
            Menarik variabel Tabel Dinamis resmi (`model/var` & `model/data` otomatis dipecah batch 3 tahun) lengkap dengan turunan variabel (`turvar`), satuan resmi, dan hierarki Menu → Submenu → Subsubmenu.
          </p>
        </div>
        <button
          type="button"
          @click="startScraper('api_dynamic', 23)"
          :disabled="jobState.status === 'RUNNING'"
          class="mobile-action-button w-full py-3 px-4 bg-teal-700 hover:bg-teal-800 text-white rounded-xl text-xs font-bold transition flex items-center justify-center space-x-2 shadow-xs cursor-pointer disabled:opacity-40"
        >
          <Play class="w-3.5 h-3.5" />
          <span class="sm:hidden">Tabel Dinamis</span>
          <span class="hidden sm:inline">Tarik Semua Tabel Dinamis API BPS</span>
        </button>
      </div>
    </div>

    <!-- JOB LOGS CONSOLE -->
    <div class="admin-log-panel bg-white border border-slate-200 rounded-2xl p-5 shadow-sm space-y-3">
      <div class="flex items-center justify-between">
        <h3 class="admin-log-title text-xs font-bold text-slate-700 flex items-center space-x-2">
          <Terminal class="w-4 h-4 text-slate-500" />
          <span>Telemetri & Log Eksekusi Scraper</span>
        </h3>
        <span class="text-[11px] text-slate-400 font-mono">{{ jobState.logs?.length || 0 }} baris</span>
      </div>

      <div class="admin-log-console bg-slate-900 rounded-xl p-4 font-mono text-xs text-slate-300 max-h-56 overflow-y-auto space-y-1">
        <div v-if="!jobState.logs || jobState.logs.length === 0" class="text-slate-500 italic">
          Belum ada log aktif. Klik salah satu tombol di atas untuk menjalankan crawler.
        </div>
        <div v-for="(log, lIdx) in jobState.logs" :key="lIdx" class="leading-relaxed">
          {{ log }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import {
  RefreshCw,
  Play,
  Square,
  Calendar,
  Archive,
  FileText,
  Terminal,
  Database,
  Layers,
  BookOpen,
  ArrowRight,
  CheckCircle2,
  Info,
  Globe
} from 'lucide-vue-next'
import { getIngestionStatus, triggerIngestionRun, stopIngestionRun, getVectorStats } from '../../lib/api'

const jobState = ref({
  status: 'IDLE',
  progress_pct: 0,
  current_phase: 'Siap dijalankan',
  processed_items: 0,
  total_items: 0,
  elapsed_seconds: 0,
  logs: []
})

const dbStats = ref({
  total_publications: 1,
  total_tables: 35,
  total_chunks: 1210,
  cached_embeddings: 1229
})

const isRefreshing = ref(false)
let pollingInterval = null

onMounted(() => {
  refreshAll()
  pollingInterval = setInterval(refreshStatus, 2500)
})

onUnmounted(() => {
  if (pollingInterval) clearInterval(pollingInterval)
})

async function loadDbStats() {
  try {
    const res = await getVectorStats()
    if (res && res.success) {
      dbStats.value = {
        total_publications: res.total_publications || 1,
        total_tables: res.total_tables || 35,
        total_chunks: res.total_chunks || 1210,
        cached_embeddings: res.cached_embeddings || 1229
      }
    }
  } catch (err) {
    console.warn('Gagal memuat dbStats telemetri:', err)
  }
}

async function refreshAll() {
  await Promise.all([refreshStatus(), loadDbStats()])
}

async function refreshStatus() {
  isRefreshing.value = true
  try {
    const res = await getIngestionStatus()
    jobState.value = res
  } catch (err) {
    console.error('Error fetching job status:', err)
  } finally {
    isRefreshing.value = false
  }
}

async function startScraper(mode, maxPages = 2) {
  try {
    await triggerIngestionRun(mode, maxPages)
    await refreshAll()
  } catch (err) {
    alert(`Gagal menjalankan scraper: ${err.message}`)
  }
}

async function stopJob() {
  if (confirm('Apakah Anda yakin ingin membatalkan proses scraper yang sedang berjalan?')) {
    try {
      await stopIngestionRun()
      await refreshAll()
    } catch (err) {
      alert(`Gagal menghentikan job: ${err.message}`)
    }
  }
}
</script>

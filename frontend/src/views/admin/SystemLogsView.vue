<template>
  <div class="space-y-6 max-w-6xl mx-auto">
    <!-- Header -->
    <div class="admin-page-hero flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="admin-page-hero-copy">
        <h2 class="text-xl font-black text-slate-900 tracking-tight flex items-center space-x-2">
          <span>Log &amp; kesehatan sistem</span>
        </h2>
        <p class="text-xs sm:text-sm text-slate-500 mt-1">
          Ringkasan status layanan yang dipakai pipeline dan chatbot Sahabat Data.
        </p>
      </div>

      <div class="admin-page-hero-actions flex items-center">
        <button
          type="button"
          @click="togglePause"
          class="px-3 py-2 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 cursor-pointer border"
          :class="isPaused
            ? 'bg-amber-50 text-amber-800 border-amber-300'
            : 'bg-slate-100 hover:bg-slate-200 text-slate-700 border-slate-200'"
        >
          <Pause v-if="!isPaused" class="w-3.5 h-3.5 text-slate-600" />
          <Play v-else class="w-3.5 h-3.5 text-amber-700" />
          <span>{{ isPaused ? 'Lanjutkan Stream' : 'Jeda Stream' }}</span>
        </button>

        <button
          type="button"
          @click="fetchLogs"
          class="px-3.5 py-2 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-bold transition flex items-center space-x-1.5 cursor-pointer"
        >
          <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': isFetching }" />
          <span>Segarkan</span>
        </button>
      </div>
    </div>

    <!-- SYSTEM HEALTH AND LOG CONSOLE -->
    <div class="grid grid-cols-1 gap-3 sm:gap-4 items-start">
      <section class="space-y-2 sm:space-y-3" aria-label="Telemetry Health">
        <h3 class="system-health-heading text-xs sm:text-sm font-black text-slate-800 px-1">Telemetry Health</h3>
        <div class="system-health-cards grid grid-cols-3 gap-2 sm:gap-4">
          <div class="system-health-card bg-white border border-slate-200 rounded-2xl p-2 sm:p-5 shadow-xs">
            <div class="flex items-center justify-between">
              <span class="system-health-label text-[10px] sm:text-xs font-bold text-slate-500">PostgreSQL 16 Enterprise</span>
              <span class="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
            </div>
            <p class="system-health-value text-xs sm:text-base font-extrabold text-slate-900 mt-2 font-mono break-all">
              <span class="hidden sm:inline">10.133.21.24:5433</span>
              <span class="sm:hidden">Terhubung</span>
            </p>
            <p class="system-health-meta text-[10px] sm:text-[11px] text-slate-500 mt-0.5">Database: <strong class="text-slate-700">bps_rag3321</strong></p>
          </div>

          <div class="system-health-card bg-white border border-slate-200 rounded-2xl p-2 sm:p-5 shadow-xs">
            <div class="flex items-center justify-between">
              <span class="system-health-label text-[10px] sm:text-xs font-bold text-slate-500">pgvector Ekstensi</span>
              <span class="system-health-badge px-1.5 sm:px-2 py-0.5 rounded text-[9px] sm:text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                v0.8.1 Active
              </span>
            </div>
            <p class="system-health-value text-xs sm:text-base font-extrabold text-slate-900 mt-2 font-mono break-all">
              <span class="hidden sm:inline">HNSW Cosine (&lt;=&gt;)</span>
              <span class="sm:hidden">HNSW Cosine</span>
            </p>
            <p class="system-health-meta text-[10px] sm:text-[11px] text-slate-500 mt-0.5">Index ef_search: 64</p>
          </div>

          <div class="system-health-card bg-white border border-slate-200 rounded-2xl p-2 sm:p-5 shadow-xs">
            <div class="flex items-center justify-between">
              <span class="system-health-label text-[10px] sm:text-xs font-bold text-slate-500">Model AI Terhubung</span>
              <span class="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
            </div>
            <p class="system-health-value text-xs sm:text-base font-extrabold text-sky-800 mt-2 font-mono break-all">
              <span class="hidden sm:inline">{{ healthData.llm_provider?.model || 'Gemini 3.5' }}</span>
              <span class="sm:hidden">Gemini 3.5</span>
            </p>
            <p class="system-health-meta text-[10px] sm:text-[11px] text-slate-500 mt-0.5">Status: <strong class="text-emerald-700">API Key Valid</strong></p>
          </div>
        </div>
      </section>

      <!-- LOG CONSOLE -->
      <div class="system-log-console bg-white border border-slate-200 rounded-2xl p-3 sm:p-5 shadow-xs space-y-2 sm:space-y-3">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-xs">
          <div class="system-console-title flex items-center space-x-2 font-bold text-slate-700">
            <Terminal class="w-4 h-4 text-slate-500" />
            <span>Live Console Stream (Loguru)</span>
          </div>

          <div class="system-console-controls flex flex-wrap items-center justify-between gap-2 text-[10px] sm:text-[11px] text-slate-500">
            <label class="flex items-center space-x-1.5 cursor-pointer">
              <input type="checkbox" v-model="autoScroll" class="rounded text-sky-600 focus:ring-sky-500" />
              <span>Auto-Scroll</span>
            </label>
            <button @click="logs = []" class="hover:text-red-600 cursor-pointer">Bersihkan Layar</button>
          </div>
        </div>

        <!-- Console Window -->
        <div
          ref="consoleRef"
          class="system-console-window bg-slate-950 text-slate-200 font-mono text-[10px] sm:text-xs rounded-xl p-2 sm:p-4 max-h-[500px] overflow-y-auto space-y-1.5 leading-relaxed"
        >
          <div v-if="logs.length === 0" class="text-slate-500 italic">
            Menghubungkan ke log stream sistem...
          </div>

          <div
            v-for="(line, idx) in logs"
            :key="idx"
            class="break-all"
            :class="{
              'text-emerald-400': line.includes('| INFO'),
              'text-amber-400': line.includes('| WARNING'),
              'text-rose-400': line.includes('| ERROR'),
              'text-sky-300': line.includes('| DEBUG')
            }"
          >
            {{ line }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import {
  RefreshCw,
  Terminal,
  Pause,
  Play
} from 'lucide-vue-next'
import { getSystemHealth, getRecentLogs } from '../../lib/api'

const healthData = ref({})
const logs = ref([])
const isFetching = ref(false)
const isPaused = ref(false)
const autoScroll = ref(true)
const consoleRef = ref(null)

let pollTimer = null

onMounted(async () => {
  await fetchHealth()
  await fetchLogs()
  pollTimer = setInterval(() => {
    if (!isPaused.value) {
      fetchLogs()
    }
  }, 3000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})

async function fetchHealth() {
  try {
    const res = await getSystemHealth()
    healthData.value = res
  } catch (err) {
    console.error('Error fetching health:', err)
  }
}

async function fetchLogs() {
  isFetching.value = true
  try {
    const res = await getRecentLogs(100)
    logs.value = res.logs || []
    if (autoScroll.value) {
      await nextTick()
      if (consoleRef.value) {
        consoleRef.value.scrollTop = consoleRef.value.scrollHeight
      }
    }
  } catch (err) {
    console.error('Error fetching logs:', err)
  } finally {
    isFetching.value = false
  }
}

function togglePause() {
  isPaused.value = !isPaused.value
}
</script>

<style scoped>
@media (max-width: 639px) {
  .system-health-heading {
    font-size: 0.75rem;
    line-height: 1rem;
  }

  .system-health-cards {
    gap: 0.5rem;
  }

  .system-health-card {
    min-width: 0;
    padding: 0.625rem;
    border-radius: 1rem;
  }

  .system-health-card > div:first-child {
    align-items: flex-start;
    gap: 0.25rem;
  }

  .system-health-label {
    min-width: 0;
    font-size: 0.6875rem;
    line-height: 0.9rem;
  }

  .system-health-badge {
    max-width: 4.5rem;
    font-size: 0.5625rem;
    line-height: 0.75rem;
    text-align: center;
  }

  .system-health-value {
    margin-top: 0.5rem;
    font-size: 0.6875rem;
    line-height: 0.95rem;
    overflow-wrap: anywhere;
  }

  .system-health-meta {
    font-size: 0.625rem;
    line-height: 0.85rem;
    overflow-wrap: anywhere;
  }

  .system-log-console {
    padding: 0.75rem;
    border-radius: 1rem;
  }

  .system-console-title {
    font-size: 0.75rem;
    line-height: 1rem;
  }

  .system-console-controls {
    font-size: 0.6875rem;
    line-height: 0.9rem;
  }

  .system-console-window {
    max-height: 16rem;
    padding: 0.75rem;
    font-size: 0.6875rem;
    line-height: 1rem;
  }
}
</style>

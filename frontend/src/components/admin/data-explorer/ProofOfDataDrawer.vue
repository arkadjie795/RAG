<script setup>
import { ref, computed, watch } from 'vue'
import {
  X,
  Grid,
  FileCode,
  RefreshCw,
  Download,
  Search,
  Eye,
  Info,
  FileText,
  AlertCircle,
  AlertTriangle
} from 'lucide-vue-next'
import { getTableCsvExportUrl } from '../../../lib/api'

const props = defineProps({
  open: { type: Boolean, default: false },
  isLoading: { type: Boolean, default: false },
  tableData: { type: Object, default: null },
  errorMessage: { type: String, default: '' }
})

const emit = defineEmits(['close', 'view-pdf'])

const viewMode = ref('human') // 'human' | 'audit'
const rowSearch = ref('')

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      viewMode.value = 'human'
      rowSearch.value = ''
    }
  }
)

const normalizedRows = computed(() => {
  if (!props.tableData) return []
  if (Array.isArray(props.tableData.structured_rows) && props.tableData.structured_rows.length > 0) {
    return props.tableData.structured_rows
  }
  const headers = props.tableData.headers || []
  return (props.tableData.rows || []).map((r) => {
    const vals = Array.isArray(r) ? r : headers.map((h) => r?.[h] ?? null)
    return {
      cells: vals.map((v) => ({
        raw: v,
        display: v === null || v === undefined || v === '' || v === '-' ? '-' : String(v),
        status: v === null || v === undefined || v === '' || v === '-' ? 'NIL' : (v === 0 ? 'ZERO' : 'TEXT')
      }))
    }
  })
})

const filteredRows = computed(() => {
  const q = rowSearch.value.trim().toLowerCase()
  if (!q) return normalizedRows.value
  return normalizedRows.value.filter((row) =>
    row.cells.some((c) => String(c.display || '').toLowerCase().includes(q))
  )
})

const csvDownloadUrl = computed(() => {
  if (!props.tableData?.table_id) return '#'
  return getTableCsvExportUrl(props.tableData.table_id)
})
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[60] overflow-hidden bg-slate-900/40 backdrop-blur-xs flex justify-end transition-opacity"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-4xl bg-white h-full shadow-2xl flex flex-col justify-between">
      <!-- Drawer Header -->
      <div class="p-5 border-b border-slate-200 flex items-start justify-between bg-slate-50 shrink-0">
        <div class="pr-4">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase bg-sky-100 text-sky-800 border border-sky-200">
              Inspeksi Tabel Statistik BPS
            </span>
            <span v-if="tableData?.table_id" class="text-xs font-mono text-slate-500">ID: {{ tableData.table_id }}</span>
          </div>
          <h3 class="text-base font-extrabold text-slate-900 mt-2 leading-snug">
            {{ tableData?.judul_tabel || (errorMessage ? 'Gagal Memuat Tabel' : 'Memuat Tabel...') }}
          </h3>
          <div
            v-if="tableData?.menu_name"
            class="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] font-bold text-indigo-800"
          >
            <span class="px-2 py-0.5 rounded bg-indigo-50 border border-indigo-200">Menu: {{ tableData.menu_name }}</span>
            <span class="text-slate-400">›</span>
            <span class="px-2 py-0.5 rounded bg-sky-50 border border-sky-200 text-sky-800">Submenu: {{ tableData.submenu_name }}</span>
            <template v-if="tableData.subsubmenu_name && tableData.subsubmenu_name !== tableData.submenu_name">
              <span class="text-slate-400">›</span>
              <span class="px-2 py-0.5 rounded bg-slate-100 border border-slate-200 text-slate-700">Subsubmenu: {{ tableData.subsubmenu_name }}</span>
            </template>
          </div>
          <p class="text-xs text-slate-500 mt-0.5">
            Sumber: {{ tableData?.sumber || 'BPS Kabupaten Demak' }} • Hal. {{ tableData?.halaman || '-' }} • Tahun {{ tableData?.tahun || '-' }}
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

      <!-- Mode Switcher Bar -->
      <div v-if="!isLoading && tableData" class="px-5 py-3 border-b border-slate-200 bg-white flex flex-wrap items-center justify-between gap-2 shrink-0">
        <div class="inline-flex rounded-xl bg-slate-100 p-1 border border-slate-200">
          <button
            type="button"
            @click="viewMode = 'human'"
            class="px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-1.5"
            :class="viewMode === 'human' ? 'bg-white text-sky-800 shadow-2xs' : 'text-slate-600 hover:text-slate-900'"
          >
            <Eye class="w-3.5 h-3.5" />
            <span>Mode Baca Manusia</span>
          </button>
          <button
            type="button"
            @click="viewMode = 'audit'"
            class="px-3 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-1.5"
            :class="viewMode === 'audit' ? 'bg-white text-indigo-800 shadow-2xs' : 'text-slate-600 hover:text-slate-900'"
          >
            <FileCode class="w-3.5 h-3.5" />
            <span>Mode Audit AI (Konteks RAG)</span>
          </button>
        </div>

        <div class="flex items-center space-x-2">
          <button
            v-if="tableData?.doc_id"
            type="button"
            @click="emit('view-pdf', { doc_id: tableData.doc_id, judul: tableData.judul_tabel, pdf_url: tableData.pdf_url })"
            class="px-3 py-1.5 rounded-lg text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 transition cursor-pointer inline-flex items-center space-x-1.5"
          >
            <FileText class="w-3.5 h-3.5" />
            <span>Bandingkan PDF Asli</span>
          </button>
          <a
            :href="csvDownloadUrl"
            class="px-3 py-1.5 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white transition inline-flex items-center space-x-1.5 shadow-2xs"
          >
            <Download class="w-3.5 h-3.5" />
            <span>Unduh CSV (Excel)</span>
          </a>
        </div>
      </div>

      <!-- Drawer Body -->
      <div class="p-5 space-y-5 flex-1 overflow-y-auto">
        <div v-if="isLoading" class="text-center py-16 text-slate-400">
          <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-sky-600" />
          <span class="text-xs font-medium">Mengambil sel data langsung dari PostgreSQL...</span>
        </div>

        <div v-else-if="errorMessage" class="p-4 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-start space-x-2.5">
          <AlertCircle class="w-4 h-4 shrink-0 text-rose-600 mt-0.5" />
          <div>
            <p class="font-bold">Gagal mengambil detail tabel dari server</p>
            <p class="mt-0.5 text-rose-700">{{ errorMessage }}</p>
          </div>
        </div>

        <!-- DATA LOADED -->
        <template v-else-if="tableData">
          <!-- Extraction Quality Warning Banner -->
          <div
            v-if="tableData.quality_warning"
            role="alert"
            class="bg-amber-50 border border-amber-200 text-amber-900 rounded-xl p-4 flex flex-wrap items-start justify-between gap-3"
          >
            <div class="flex items-start space-x-3 flex-1 min-w-[240px]">
              <AlertTriangle class="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <div class="text-xs space-y-1">
                <p class="font-bold text-amber-900">Peringatan Kualitas Kolom Tabel</p>
                <p class="text-amber-800 leading-relaxed">{{ tableData.quality_warning }}</p>
                <p class="text-[11px] text-amber-700">
                  Disarankan membandingkan data melalui tombol <strong>Bandingkan PDF Asli</strong> atau melakukan ekstraksi ulang publikasi ini.
                </p>
              </div>
            </div>
            <button
              v-if="tableData.doc_id"
              type="button"
              @click="emit('view-pdf', { doc_id: tableData.doc_id, judul: tableData.judul_tabel, pdf_url: tableData.pdf_url })"
              class="px-3 py-1.5 rounded-lg text-xs font-bold bg-amber-100 hover:bg-amber-200 text-amber-900 border border-amber-300 transition cursor-pointer inline-flex items-center space-x-1.5 shrink-0"
            >
              <FileText class="w-3.5 h-3.5" />
              <span>Bandingkan PDF Asli</span>
            </button>
          </div>

          <!-- MODE 1: HUMAN-READABLE -->
          <div v-if="viewMode === 'human'" class="space-y-4">
            <!-- Ringkasan Awam -->
            <div class="bg-sky-50/70 border border-sky-200 rounded-xl p-4 flex items-start space-x-3">
              <Info class="w-4 h-4 text-sky-700 shrink-0 mt-0.5" />
              <div class="text-xs text-sky-950 space-y-1">
                <p class="font-bold">Ringkasan Data Tabel</p>
                <p class="text-sky-800 leading-relaxed">
                  {{ tableData.summary_text_human || `Tabel memuat ${normalizedRows.length} baris dan ${(tableData.headers || []).length} kolom.` }}
                </p>
                <p class="text-[11px] text-sky-700">
                  Catatan simbol BPS: angka <strong>0</strong> berarti nilai nol murni, sedangkan tanda <strong>-</strong> berarti data tidak tersedia / nihil (bukan nol).
                </p>
              </div>
            </div>

            <!-- Search Inside Table -->
            <div class="flex items-center justify-between gap-3">
              <div class="relative flex-1 max-w-sm">
                <input
                  v-model="rowSearch"
                  type="text"
                  placeholder="Cari baris / kecamatan / indikator di tabel ini..."
                  class="w-full text-xs bg-slate-50 border border-slate-300 rounded-xl pl-8 pr-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
                />
                <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
              </div>
              <span class="text-[11px] text-slate-500 font-medium">
                Menampilkan <strong>{{ filteredRows.length }}</strong> dari {{ normalizedRows.length }} baris
              </span>
            </div>

            <!-- Clean Human-Readable Table -->
            <div class="border border-slate-200 rounded-xl overflow-auto max-h-[52vh] shadow-2xs">
              <table class="w-full text-xs text-left border-collapse">
                <thead class="bg-slate-100 border-b border-slate-200 font-bold text-slate-800 sticky top-0 z-10">
                  <tr>
                    <th class="px-3 py-2.5 border-r border-slate-200 text-center w-10 text-slate-500">#</th>
                    <th
                      v-for="(h, hIdx) in tableData.headers"
                      :key="hIdx"
                      class="px-3 py-2.5 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                    >
                      {{ h }}
                    </th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 text-xs">
                  <tr v-if="filteredRows.length === 0">
                    <td :colspan="(tableData.headers?.length || 1) + 1" class="py-8 text-center text-slate-400">
                      Tidak ada baris yang cocok dengan pencarian "{{ rowSearch }}".
                    </td>
                  </tr>
                  <tr
                    v-else
                    v-for="(row, rIdx) in filteredRows"
                    :key="rIdx"
                    class="hover:bg-sky-50/40 odd:bg-white even:bg-slate-50/40"
                  >
                    <td class="px-3 py-2 border-r border-slate-200 text-center text-[11px] text-slate-400 font-mono">
                      {{ rIdx + 1 }}
                    </td>
                    <td
                      v-for="(cell, cIdx) in row.cells"
                      :key="cIdx"
                      class="px-3 py-2 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                      :class="{
                        'text-right font-mono font-semibold text-slate-900 tabular-nums': cell.status === 'NORMAL' || cell.status === 'ZERO',
                        'text-center text-amber-700 font-semibold': cell.status === 'NIL',
                        'text-left text-slate-800 font-medium': cell.status === 'TEXT'
                      }"
                    >
                      <span
                        v-if="cell.status === 'NIL'"
                        class="px-1.5 py-0.5 rounded bg-amber-50 border border-amber-200 text-[11px]"
                        title="Data tidak ada / nihil (bukan nol)"
                      >
                        {{ cell.display }}
                      </span>
                      <span v-else>{{ cell.display }}</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Footnote & Satuan -->
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs bg-slate-50 p-3.5 rounded-xl border border-slate-200">
              <div>
                <p class="text-slate-400 text-[11px]">Satuan Pengukuran:</p>
                <p class="font-bold text-slate-800">{{ tableData.satuan && tableData.satuan !== 'N/A' ? tableData.satuan : 'Tidak dicantumkan' }}</p>
              </div>
              <div>
                <p class="text-slate-400 text-[11px]">Catatan / Footnote:</p>
                <p class="font-bold text-slate-800">{{ tableData.catatan || '-' }}</p>
              </div>
            </div>
          </div>

          <!-- MODE 2: AUDIT / LLM CONTEXT -->
          <div v-else-if="viewMode === 'audit'" class="space-y-5">
            <div class="space-y-2">
              <div class="flex items-center justify-between">
                <h4 class="text-xs font-bold text-slate-700 flex items-center space-x-1.5">
                  <Grid class="w-4 h-4 text-sky-600" />
                  <span>Matriks Sel Mentah JSONB (PostgreSQL `statistical_tables`):</span>
                </h4>
                <span class="text-[10px] text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded font-bold">
                  ✓ Simbol '-' dipertahankan (Status NIL)
                </span>
              </div>

              <div class="border border-slate-200 rounded-xl overflow-auto max-h-72">
                <table class="w-full text-xs text-left">
                  <thead class="bg-slate-100/80 border-b border-slate-200 font-bold text-slate-700">
                    <tr>
                      <th
                        v-for="(h, hIdx) in tableData.headers"
                        :key="hIdx"
                        class="px-3 py-2 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                      >
                        {{ h }}
                      </th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-100 font-mono text-[11px]">
                    <tr v-for="(row, rIdx) in normalizedRows" :key="rIdx" class="hover:bg-slate-50">
                      <td
                        v-for="(cell, cIdx) in row.cells"
                        :key="cIdx"
                        class="px-3 py-1.5 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                      >
                        <span v-if="cell.status === 'NIL'" class="px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 font-bold text-[10px]">
                          NIL ({{ cell.raw === null ? 'null' : cell.raw }})
                        </span>
                        <span v-else>{{ cell.raw }}</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div class="space-y-2">
              <h4 class="text-xs font-bold text-slate-700 flex items-center space-x-1.5">
                <FileCode class="w-4 h-4 text-indigo-600" />
                <span>Representasi Teks Alami (Konteks RAG di `vector_chunks` untuk AI):</span>
              </h4>
              <div class="bg-slate-900 text-slate-200 p-3.5 rounded-xl text-xs font-mono whitespace-pre-wrap leading-relaxed max-h-52 overflow-y-auto">
                {{ tableData.representasi_teks }}
              </div>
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
          Tutup Inspeksi
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import {
  BookOpen,
  X,
  RefreshCw,
  Grid,
  FileText,
  Search,
  Eye,
  Download,
  AlertCircle,
  AlertTriangle
} from 'lucide-vue-next'
import { getTableCsvExportUrl } from '../../../lib/api'

const props = defineProps({
  open: { type: Boolean, default: false },
  isLoading: { type: Boolean, default: false },
  conversionData: { type: Object, default: null },
  errorMessage: { type: String, default: '' }
})

const emit = defineEmits(['close', 'open-table-detail', 'view-pdf'])

const activeSection = ref('tables') // 'tables' | 'narratives'
const localSearch = ref('')

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      activeSection.value = 'tables'
      localSearch.value = ''
    }
  }
)

const filteredTables = computed(() => {
  const list = props.conversionData?.tables || []
  const q = localSearch.value.trim().toLowerCase()
  if (!q) return list
  return list.filter(
    (t) =>
      (t.judul_tabel || '').toLowerCase().includes(q) ||
      String(t.halaman || '').includes(q)
  )
})

const filteredNarratives = computed(() => {
  const list = props.conversionData?.narratives || []
  const q = localSearch.value.trim().toLowerCase()
  if (!q) return list
  return list.filter(
    (n) =>
      (n.teks_bersih || '').toLowerCase().includes(q) ||
      (n.bab || '').toLowerCase().includes(q) ||
      (n.sub_bab || '').toLowerCase().includes(q)
  )
})
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 overflow-y-auto bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-5xl bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[90vh]">
      <!-- Modal Header -->
      <div class="p-5 border-b border-slate-200 flex items-start justify-between bg-gradient-to-r from-emerald-50 via-white to-sky-50 shrink-0">
        <div class="flex items-start space-x-3 pr-4">
          <div class="w-10 h-10 rounded-xl bg-emerald-100 border border-emerald-200 flex items-center justify-center text-emerald-700 shrink-0">
            <BookOpen class="w-5 h-5" />
          </div>
          <div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase bg-emerald-100 text-emerald-800 border border-emerald-300">
                Hasil Konversi Publikasi (Ramah Manusia)
              </span>
              <span v-if="conversionData?.publication?.doc_id" class="text-[11px] font-mono text-slate-500">
                ID: {{ conversionData.publication.doc_id }}
              </span>
            </div>
            <h3 class="text-sm sm:text-base font-black text-slate-900 mt-1">
              {{ conversionData?.publication?.title || 'Memuat Hasil Konversi...' }}
            </h3>
            <p v-if="conversionData?.publication" class="text-xs text-slate-500 mt-0.5">
              {{ conversionData.publication.daerah }} • Rilis {{ conversionData.publication.release_date }} •
              <strong>{{ conversionData.publication.total_tables }}</strong> Tabel &
              <strong>{{ conversionData.publication.total_narratives }}</strong> Paragraf Narasi
            </p>
          </div>
        </div>

        <button
          type="button"
          @click="emit('close')"
          class="text-slate-400 hover:text-slate-700 p-1.5 rounded-lg hover:bg-slate-200 transition cursor-pointer shrink-0"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <!-- Sub-tab Bar & Filter -->
      <div v-if="!isLoading && conversionData" class="px-5 py-3 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-3 shrink-0">
        <div class="inline-flex rounded-xl bg-slate-200/70 p-1">
          <button
            type="button"
            @click="activeSection = 'tables'"
            class="px-3.5 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-1.5"
            :class="activeSection === 'tables' ? 'bg-white text-sky-800 shadow-2xs' : 'text-slate-600 hover:text-slate-900'"
          >
            <Grid class="w-3.5 h-3.5" />
            <span>Tabel Terkonversi ({{ conversionData.tables?.length || 0 }})</span>
          </button>
          <button
            type="button"
            @click="activeSection = 'narratives'"
            class="px-3.5 py-1.5 rounded-lg text-xs font-bold transition cursor-pointer inline-flex items-center space-x-1.5"
            :class="activeSection === 'narratives' ? 'bg-white text-emerald-800 shadow-2xs' : 'text-slate-600 hover:text-slate-900'"
          >
            <FileText class="w-3.5 h-3.5" />
            <span>Teks & Narasi Terkonversi ({{ conversionData.narratives?.length || 0 }})</span>
          </button>
        </div>

        <div class="flex items-center space-x-2 flex-1 max-w-md justify-end">
          <div class="relative flex-1">
            <input
              v-model="localSearch"
              type="text"
              :placeholder="activeSection === 'tables' ? 'Cari judul tabel atau halaman...' : 'Cari isi tulisan, bab, atau kata kunci...'"
              class="w-full text-xs bg-white border border-slate-300 rounded-xl pl-8 pr-3 py-1.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500"
            />
            <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
          </div>
          <button
            type="button"
            @click="emit('view-pdf', { doc_id: conversionData.publication.doc_id, judul: conversionData.publication.title, pdf_url: conversionData.publication.pdf_url })"
            class="px-3 py-1.5 rounded-xl text-xs font-bold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 transition cursor-pointer inline-flex items-center space-x-1 shrink-0"
          >
            <FileText class="w-3.5 h-3.5" />
            <span>Lihat PDF Asli</span>
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="p-5 overflow-y-auto flex-1 space-y-4 bg-slate-50/40">
        <div v-if="isLoading" class="py-16 text-center text-slate-400">
          <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-emerald-600" />
          <span class="text-xs font-medium">Menyiapkan pratinjau hasil konversi publikasi...</span>
        </div>

        <div v-else-if="errorMessage" class="p-4 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800 flex items-center space-x-2">
          <AlertCircle class="w-4 h-4 shrink-0 text-rose-600" />
          <span>{{ errorMessage }}</span>
        </div>

        <!-- SECTION A: TABEL TERKONVERSI -->
        <template v-else-if="conversionData && activeSection === 'tables'">
          <div v-if="filteredTables.length === 0" class="py-12 text-center text-slate-400 bg-white border border-dashed border-slate-200 rounded-xl">
            <Grid class="w-6 h-6 mx-auto mb-2 text-slate-300" />
            <p class="text-xs">Belum ada tabel statistik hasil konversi yang cocok.</p>
          </div>

          <div
            v-else
            v-for="tbl in filteredTables"
            :key="tbl.table_id"
            class="bg-white border border-slate-200 rounded-2xl p-4 shadow-2xs space-y-3"
          >
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div class="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                  <span class="px-2 py-0.5 rounded bg-sky-50 text-sky-800 font-bold border border-sky-200">Hal. {{ tbl.halaman }}</span>
                  <span
                    v-if="tbl.quality_warning"
                    class="px-2 py-0.5 rounded bg-amber-50 text-amber-800 font-bold border border-amber-200 inline-flex items-center space-x-1"
                  >
                    <AlertTriangle class="w-3 h-3 text-amber-600 shrink-0" />
                    <span>Perlu Cek Kolom</span>
                  </span>
                  <span class="font-mono">{{ tbl.row_count }} baris × {{ tbl.column_count }} kolom</span>
                  <span v-if="tbl.satuan && tbl.satuan !== 'N/A'">• Satuan: <strong>{{ tbl.satuan }}</strong></span>
                </div>
                <h4 class="text-sm font-extrabold text-slate-900 mt-1">{{ tbl.judul_tabel }}</h4>
              </div>

              <div class="flex items-center space-x-1.5">
                <button
                  type="button"
                  @click="emit('open-table-detail', tbl.table_id)"
                  class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-sky-600 hover:bg-sky-700 text-white transition cursor-pointer inline-flex items-center space-x-1"
                >
                  <Eye class="w-3.5 h-3.5" />
                  <span>Buka Tabel Lengkap</span>
                </button>
                <a
                  :href="getTableCsvExportUrl(tbl.table_id)"
                  class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 transition inline-flex items-center space-x-1"
                >
                  <Download class="w-3.5 h-3.5" />
                  <span>CSV</span>
                </a>
              </div>
            </div>

            <!-- Extraction Quality Warning Notice -->
            <div
              v-if="tbl.quality_warning"
              role="alert"
              class="p-2.5 bg-amber-50 border border-amber-200 rounded-xl text-[11px] text-amber-900 flex items-start space-x-2"
            >
              <AlertTriangle class="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" />
              <p class="leading-relaxed">{{ tbl.quality_warning }}</p>
            </div>

            <!-- Preview first 5 rows -->
            <div class="border border-slate-200 rounded-xl overflow-x-auto">
              <table class="w-full text-[11px] text-left">
                <thead class="bg-slate-100 border-b border-slate-200 text-slate-700 font-bold">
                  <tr>
                    <th
                      v-for="(h, hIdx) in tbl.headers"
                      :key="hIdx"
                      class="px-2.5 py-2 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                    >
                      {{ h }}
                    </th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr v-for="(row, rIdx) in tbl.preview_rows" :key="rIdx" class="odd:bg-white even:bg-slate-50/50">
                    <td
                      v-for="(cell, cIdx) in row.cells"
                      :key="cIdx"
                      class="px-2.5 py-1.5 border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                      :class="{
                        'text-right font-mono font-semibold text-slate-900': cell.status === 'NORMAL' || cell.status === 'ZERO',
                        'text-center text-amber-700': cell.status === 'NIL',
                        'text-slate-700': cell.status === 'TEXT'
                      }"
                    >
                      {{ cell.display }}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-if="tbl.row_count > 5" class="text-[11px] text-slate-400">
              Menampilkan 5 baris pertama sebagai pratinjau. Klik <strong>"Buka Tabel Lengkap"</strong> untuk melihat seluruh {{ tbl.row_count }} baris.
            </p>
          </div>
        </template>

        <!-- SECTION B: TEKS & NARASI TERKONVERSI -->
        <template v-else-if="conversionData && activeSection === 'narratives'">
          <div v-if="filteredNarratives.length === 0" class="py-12 text-center text-slate-400 bg-white border border-dashed border-slate-200 rounded-xl">
            <FileText class="w-6 h-6 mx-auto mb-2 text-slate-300" />
            <p class="text-xs">Tidak ada teks narasi terkonversi yang ditemukan untuk publikasi ini (atau dokumen sepenuhnya berupa tabel/scan).</p>
          </div>

          <div
            v-else
            v-for="nar in filteredNarratives"
            :key="nar.chunk_id"
            class="bg-white border border-slate-200 rounded-2xl p-4 shadow-2xs space-y-2"
          >
            <div class="flex flex-wrap items-center gap-2 text-[11px]">
              <span class="px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 font-bold border border-emerald-200">
                Halaman {{ nar.halaman }}
              </span>
              <span class="font-bold text-slate-700">{{ nar.bab }}</span>
              <span v-if="nar.sub_bab && nar.sub_bab !== 'Umum'" class="text-slate-400">• {{ nar.sub_bab }}</span>
            </div>
            <p class="text-xs sm:text-sm text-slate-800 leading-relaxed whitespace-pre-line">
              {{ nar.teks_bersih }}
            </p>
          </div>
        </template>
      </div>

      <!-- Footer -->
      <div class="p-4 border-t border-slate-200 bg-slate-50 flex justify-end shrink-0">
        <button
          type="button"
          @click="emit('close')"
          class="px-4 py-2 bg-slate-800 hover:bg-slate-900 text-white rounded-xl text-xs font-bold transition cursor-pointer"
        >
          Tutup Pratinjau
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import {
  X,
  GitCompare,
  RefreshCw,
  Search,
  FileText,
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  AlertCircle
} from 'lucide-vue-next'

const props = defineProps({
  open: { type: Boolean, default: false },
  isLoading: { type: Boolean, default: false },
  crossCheckData: { type: Object, default: null },
  errorMessage: { type: String, default: '' }
})

const emit = defineEmits(['close', 'select-pdf-candidate', 'search-pdf-candidates', 'view-pdf'])

const manualSearch = ref('')

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      manualSearch.value = ''
    }
  }
)

const apiTable = computed(() => props.crossCheckData?.api_table || null)
const candidates = computed(() => props.crossCheckData?.candidates || [])
const pdfTable = computed(() => props.crossCheckData?.selected_pdf_table || null)
const rowComparison = computed(() => props.crossCheckData?.row_comparison || [])

function triggerManualSearch() {
  if (!apiTable.value?.table_id) return
  emit('search-pdf-candidates', {
    tableId: apiTable.value.table_id,
    searchPdf: manualSearch.value.trim()
  })
}

function onCandidateChange(pdfTableId) {
  if (!apiTable.value?.table_id || !pdfTableId) return
  emit('select-pdf-candidate', {
    tableId: apiTable.value.table_id,
    pdfTableId,
    searchPdf: manualSearch.value.trim()
  })
}
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[70] bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-3 sm:p-6"
    @click.self="emit('close')"
  >
    <div class="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-7xl max-h-[92vh] flex flex-col overflow-hidden">
      <!-- Modal Header -->
      <div class="px-6 py-4 border-b border-slate-200 bg-slate-50 flex items-start justify-between shrink-0">
        <div class="space-y-1 pr-4">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase bg-amber-100 text-amber-900 border border-amber-300 inline-flex items-center space-x-1">
              <GitCompare class="w-3 h-3" />
              <span>Cross-Check Data: Web API BPS vs Ekstraksi PDF Publikasi</span>
            </span>
            <span v-if="apiTable?.menu_name" class="text-[11px] font-bold text-indigo-700 inline-flex items-center space-x-1">
              <span>{{ apiTable.menu_name }}</span>
              <ChevronRight class="w-3 h-3 text-slate-400" />
              <span>{{ apiTable.submenu_name }}</span>
              <template v-if="apiTable.subsubmenu_name && apiTable.subsubmenu_name !== apiTable.submenu_name">
                <ChevronRight class="w-3 h-3 text-slate-400" />
                <span>{{ apiTable.subsubmenu_name }}</span>
              </template>
            </span>
          </div>
          <h3 class="text-sm sm:text-base font-black text-slate-900 leading-snug">
            {{ apiTable?.judul_tabel || 'Memuat data cross-check...' }}
          </h3>
        </div>

        <button
          type="button"
          @click="emit('close')"
          class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 transition cursor-pointer shrink-0"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <!-- Body -->
      <div class="p-5 overflow-y-auto flex-1 space-y-5">
        <div v-if="isLoading" class="py-16 text-center text-slate-400">
          <RefreshCw class="w-7 h-7 animate-spin mx-auto mb-2 text-amber-600" />
          <p class="text-xs font-semibold">Mencari kandidat tabel PDF & menyusun perbandingan berdampingan...</p>
        </div>

        <div v-else-if="errorMessage" class="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center space-x-2">
          <AlertCircle class="w-4 h-4 shrink-0" />
          <span>{{ errorMessage }}</span>
        </div>

        <template v-else-if="apiTable">
          <!-- Candidate Picker & Manual Search Bar -->
          <div class="bg-slate-50 border border-slate-200 rounded-xl p-4 grid grid-cols-1 lg:grid-cols-12 gap-3 items-end">
            <div class="lg:col-span-5">
              <label class="block text-[11px] font-bold text-slate-600 mb-1">
                Kandidat Tabel Hasil Ekstraksi PDF ({{ candidates.length }} ditemukan):
              </label>
              <select
                :value="pdfTable?.table_id || ''"
                @change="onCandidateChange($event.target.value)"
                class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-amber-500"
              >
                <option v-if="candidates.length === 0" value="">Tidak ada kandidat tabel PDF otomatis</option>
                <option v-for="c in candidates" :key="c.table_id" :value="c.table_id">
                  [Skor {{ c.match_score }}%] {{ c.judul_tabel }} — {{ c.doc_title }} ({{ c.tahun || '-' }}, Hal. {{ c.halaman }})
                </option>
              </select>
            </div>

            <div class="lg:col-span-5">
              <label class="block text-[11px] font-bold text-slate-600 mb-1">Cari Tabel PDF Pembanding Secara Manual:</label>
              <div class="flex space-x-2">
                <div class="relative flex-1">
                  <input
                    v-model="manualSearch"
                    @keyup.enter="triggerManualSearch"
                    type="text"
                    placeholder="Ketik kata kunci judul tabel publikasi..."
                    class="w-full text-xs bg-white border border-slate-300 rounded-xl pl-8 pr-3 py-2 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                  <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                </div>
                <button
                  type="button"
                  @click="triggerManualSearch"
                  class="px-3 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold cursor-pointer"
                >
                  Cari PDF
                </button>
              </div>
            </div>

            <div class="lg:col-span-2 flex justify-end">
              <button
                v-if="pdfTable"
                type="button"
                @click="emit('view-pdf', { publication_id: pdfTable.doc_id, title: pdfTable.doc_title, doc_id: pdfTable.doc_id })"
                class="w-full px-3 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-800 border border-rose-200 text-xs font-bold inline-flex items-center justify-center space-x-1.5 cursor-pointer"
              >
                <FileText class="w-3.5 h-3.5" />
                <span>Lihat PDF Asli</span>
              </button>
            </div>
          </div>

          <!-- Entity-Matched Comparison Summary -->
          <div v-if="rowComparison.length > 0 && pdfTable" class="border border-amber-200 rounded-xl overflow-hidden">
            <div class="px-4 py-2.5 bg-amber-50 border-b border-amber-200 flex items-center justify-between">
              <span class="text-xs font-black text-amber-950">
                Ringkasan Pencocokan Entitas Baris (Kolom Pertama: API BPS vs PDF)
              </span>
              <span class="text-[11px] font-bold text-amber-800">
                {{ rowComparison.filter(r => r.matched_in_pdf).length }} / {{ rowComparison.length }} entitas cocok
              </span>
            </div>
            <div class="overflow-x-auto max-h-60">
              <table class="w-full text-left text-xs">
                <thead class="bg-slate-50 border-b border-slate-200 text-[10px] font-bold text-slate-600 uppercase">
                  <tr>
                    <th class="px-3 py-2">Entitas / Wilayah</th>
                    <th class="px-3 py-2 text-center">Status</th>
                    <th class="px-3 py-2">Nilai Web API BPS (Rujukan Resmi)</th>
                    <th class="px-3 py-2">Nilai Hasil Ekstraksi PDF</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr v-for="(rc, idx) in rowComparison" :key="idx" class="hover:bg-slate-50">
                    <td class="px-3 py-2 font-bold text-slate-800 whitespace-nowrap">{{ rc.entity }}</td>
                    <td class="px-3 py-2 text-center">
                      <span
                        v-if="rc.matched_in_pdf"
                        class="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200"
                      >
                        <CheckCircle2 class="w-3 h-3" />
                        <span>Cocok</span>
                      </span>
                      <span
                        v-else
                        class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-500"
                      >
                        Tidak ada di PDF
                      </span>
                    </td>
                    <td class="px-3 py-2 font-mono text-[11px] text-indigo-900">
                      <span v-for="(v, vi) in rc.api_values" :key="vi" class="inline-block mr-2">
                        <span class="text-slate-400">{{ v.col }}:</span> <strong>{{ v.display }}</strong>
                      </span>
                    </td>
                    <td class="px-3 py-2 font-mono text-[11px] text-slate-800">
                      <template v-if="rc.pdf_values.length > 0">
                        <span v-for="(v, vi) in rc.pdf_values" :key="vi" class="inline-block mr-2">
                          <span class="text-slate-400">{{ v.col }}:</span> <strong>{{ v.display }}</strong>
                        </span>
                      </template>
                      <span v-else class="text-slate-400 italic">-</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Side-by-Side Full Grids -->
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <!-- LEFT: Official Web API BPS -->
            <div class="border border-indigo-200 rounded-xl overflow-hidden flex flex-col">
              <div class="px-4 py-3 bg-indigo-50 border-b border-indigo-200 space-y-1">
                <div class="flex items-center justify-between">
                  <span class="text-[11px] font-black uppercase text-indigo-800">
                    Kiri: Data Resmi Web API BPS
                  </span>
                  <span class="text-[11px] font-mono font-bold text-indigo-700">
                    Tahun {{ apiTable.tahun }} • Satuan: {{ apiTable.satuan || '-' }}
                  </span>
                </div>
                <p class="text-xs font-bold text-slate-900">{{ apiTable.judul_tabel }}</p>
              </div>
              <div class="overflow-auto max-h-96">
                <table class="w-full text-left text-[11px]">
                  <thead class="bg-slate-50 border-b border-slate-200 text-slate-600 font-bold sticky top-0">
                    <tr>
                      <th v-for="(h, hi) in apiTable.headers" :key="hi" class="px-3 py-2 whitespace-nowrap">{{ h }}</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-100">
                    <tr v-for="(r, ri) in apiTable.structured_rows" :key="ri" class="hover:bg-indigo-50/30">
                      <td
                        v-for="(c, ci) in r.cells"
                        :key="ci"
                        class="px-3 py-1.5 whitespace-nowrap font-mono"
                        :class="ci === 0 ? 'font-sans font-bold text-slate-800' : 'text-right text-slate-700'"
                      >
                        {{ c.display }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- RIGHT: PDF Extracted Publication Table -->
            <div class="border border-emerald-200 rounded-xl overflow-hidden flex flex-col">
              <div class="px-4 py-3 bg-emerald-50 border-b border-emerald-200 space-y-1">
                <div class="flex items-center justify-between">
                  <span class="text-[11px] font-black uppercase text-emerald-800">
                    Kanan: Hasil Ekstraksi PDF Publikasi
                  </span>
                  <span v-if="pdfTable" class="text-[11px] font-mono font-bold text-emerald-700">
                    {{ pdfTable.tahun || '-' }} • Hal. {{ pdfTable.halaman || '-' }}
                  </span>
                </div>
                <p class="text-xs font-bold text-slate-900">
                  {{ pdfTable ? `${pdfTable.judul_tabel} (${pdfTable.doc_title})` : 'Belum ada tabel PDF pembanding terpilih' }}
                </p>
                <div
                  v-if="pdfTable?.quality_warning"
                  class="text-[11px] text-amber-800 bg-amber-100/80 border border-amber-300 px-2 py-1 rounded flex items-center space-x-1.5"
                >
                  <AlertTriangle class="w-3.5 h-3.5 shrink-0" />
                  <span>{{ pdfTable.quality_warning }}</span>
                </div>
              </div>
              <div v-if="pdfTable" class="overflow-auto max-h-96">
                <table class="w-full text-left text-[11px]">
                  <thead class="bg-slate-50 border-b border-slate-200 text-slate-600 font-bold sticky top-0">
                    <tr>
                      <th v-for="(h, hi) in pdfTable.headers" :key="hi" class="px-3 py-2 whitespace-nowrap">{{ h }}</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-slate-100">
                    <tr v-for="(r, ri) in pdfTable.structured_rows" :key="ri" class="hover:bg-emerald-50/30">
                      <td
                        v-for="(c, ci) in r.cells"
                        :key="ci"
                        class="px-3 py-1.5 whitespace-nowrap font-mono"
                        :class="ci === 0 ? 'font-sans font-bold text-slate-800' : 'text-right text-slate-700'"
                      >
                        {{ c.display }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div v-else class="p-10 text-center text-xs text-slate-400">
                Coba masukkan kata kunci manual di kotak pencarian PDF di atas untuk membandingkan dengan tabel publikasi terkait.
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

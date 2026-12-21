<script setup>
import { computed } from 'vue'
import {
  Database,
  RefreshCw,
  Grid,
  ChevronRight,
  ChevronDown,
  FileCheck,
  FileText,
  AlertCircle,
  BookOpen,
  Eye,
  Globe
} from 'lucide-vue-next'

const props = defineProps({
  publications: { type: Array, required: true },
  totalPubs: { type: Number, required: true },
  isLoading: { type: Boolean, default: false },
  errorMessage: { type: String, default: '' },
  currentPage: { type: Number, default: 1 },
  totalPages: { type: Number, default: 1 },
  pageSize: { type: Number, default: 25 },
  expandedPubIds: { type: Object, required: true },
  pubTablesCache: { type: Object, required: true },
  isLoadingTables: { type: Object, required: true }
})

const emit = defineEmits([
  'toggle-publication',
  'refresh-tables',
  'verify-publication',
  'preview-conversion',
  'view-pdf',
  'open-table-detail',
  'prev-page',
  'next-page'
])

const startIndex = computed(() => (props.totalPubs === 0 ? 0 : (props.currentPage - 1) * props.pageSize + 1))
const endIndex = computed(() => Math.min(props.currentPage * props.pageSize, props.totalPubs))

function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`
}
</script>

<template>
  <div class="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
    <div class="overflow-x-auto">
      <table class="w-full text-left text-xs text-slate-700">
        <thead class="bg-slate-50/80 border-b border-slate-200 text-slate-600 uppercase text-[10px] font-bold tracking-wider">
          <tr>
            <th class="w-10 px-3 py-3.5 text-center">#</th>
            <th class="px-4 py-3.5">Judul Tabel Statistik</th>
            <th class="px-4 py-3.5">Wilayah</th>
            <th class="px-4 py-3.5">Rilis / Tahun</th>
            <th class="px-4 py-3.5">Jml Tabel</th>
            <th class="px-4 py-3.5">Status Berkas</th>
            <th class="px-4 py-3.5">Link Situs Resmi</th>
            <th class="px-4 py-3.5 text-right">Aksi & Inspeksi</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <!-- Loading Row -->
          <tr v-if="isLoading" class="text-center">
            <td colspan="8" class="py-14 text-slate-400">
              <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-sky-600" />
              <span class="font-medium text-xs">Memuat katalog publikasi BPS dari PostgreSQL...</span>
            </td>
          </tr>

          <!-- Empty Row -->
          <tr v-else-if="publications.length === 0" class="text-center">
            <td colspan="8" class="py-14 text-slate-400">
              <template v-if="errorMessage">
                <AlertCircle class="w-8 h-8 mx-auto mb-2 text-rose-400" />
                <span class="font-bold text-xs text-rose-700 block">Koneksi ke Basis Data PostgreSQL Terputus</span>
                <span class="text-[11px] text-slate-500 mt-1 block max-w-md mx-auto">
                  Katalog publikasi tidak dapat dimuat karena server basis data tidak merespons.
                </span>
              </template>
              <template v-else>
                <Database class="w-7 h-7 mx-auto mb-2 text-slate-300" />
                <span class="font-medium text-xs">Tidak ada publikasi BPS yang cocok dengan kriteria filter.</span>
              </template>
            </td>
          </tr>

          <!-- Publication Rows -->
          <template v-else v-for="pub in publications" :key="pub.doc_id">
            <tr
              class="hover:bg-sky-50/30 transition group cursor-pointer"
              :class="{ 'bg-amber-50 hover:bg-amber-50': expandedPubIds.has(pub.doc_id) }"
              @click="emit('toggle-publication', pub.doc_id)"
            >
              <td class="px-3 py-3.5 text-center" @click.stop="emit('toggle-publication', pub.doc_id)">
                <button
                  type="button"
                  class="p-1 rounded hover:bg-slate-200 text-slate-400 group-hover:text-sky-700 transition cursor-pointer"
                  :title="expandedPubIds.has(pub.doc_id) ? 'Tutup daftar tabel' : 'Buka daftar tabel'"
                >
                  <ChevronDown v-if="expandedPubIds.has(pub.doc_id)" class="w-4 h-4 text-sky-700" />
                  <ChevronRight v-else class="w-4 h-4" />
                </button>
              </td>

              <td
                class="px-4 py-3.5 font-bold text-slate-900 group-hover:text-sky-900 transition"
                :class="{ 'text-amber-950': expandedPubIds.has(pub.doc_id) }"
              >
                <div class="flex items-center space-x-2">
                  <span class="text-xs font-bold leading-snug">{{ pub.judul }}</span>
                </div>
                <div class="flex items-center space-x-2 mt-1">
                  <span class="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-100 text-slate-600 border border-slate-200">
                    ID: {{ pub.doc_id }}
                  </span>
                  <span v-if="pub.kategori" class="text-[10px] text-slate-400 font-medium">
                    • {{ pub.kategori }}
                  </span>
                </div>
              </td>

              <td class="px-4 py-3.5 whitespace-nowrap">
                <span
                  class="px-2 py-0.5 rounded-full text-[10px] font-semibold border"
                  :class="pub.daerah.includes('Kecamatan')
                    ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                    : 'bg-slate-100 text-slate-700 border-slate-200'"
                >
                  {{ pub.daerah }}
                </span>
              </td>

              <td class="px-4 py-3.5 font-mono text-slate-600 whitespace-nowrap">
                {{ pub.tahun || '-' }}
              </td>

              <td class="px-4 py-3.5 whitespace-nowrap">
                <span
                  class="px-2 py-0.5 rounded-full text-[10px] font-bold border"
                  :class="pub.total_tabel > 0
                    ? 'bg-sky-50 text-sky-700 border-sky-200'
                    : 'bg-amber-50 text-amber-700 border-amber-200'"
                >
                  {{ pub.total_tabel }} Tabel
                </span>
              </td>

              <td class="px-4 py-3.5 whitespace-nowrap">
                <span
                  v-if="pub.file_path"
                  class="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200"
                  :title="pub.file_path"
                >
                  <FileCheck class="w-3 h-3 text-emerald-600" />
                  <span>PDF ({{ formatBytes(pub.file_size_bytes) }})</span>
                </span>
                <span
                  v-else
                  class="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-500 border border-slate-200"
                >
                  <span>Belum Diunduh</span>
                </span>
              </td>

              <td class="px-4 py-3.5 whitespace-nowrap">
                <a
                  v-if="pub.link_publikasi"
                  :href="pub.link_publikasi"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-sky-50 hover:bg-sky-100 text-sky-700 border border-sky-200 transition"
                  title="Buka halaman publikasi resmi di demakkab.bps.go.id"
                >
                  <Globe class="w-3 h-3" />
                  <span>Buka Link</span>
                </a>
                <span
                  v-else
                  class="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-400 border border-slate-200"
                  title="Belum tersedia link publikasi resmi"
                >
                  <span class="text-opacity-60">-</span>
                </span>
              </td>

              <td class="px-4 py-3.5 text-right whitespace-nowrap" @click.stop>
                <div class="flex items-center justify-end space-x-1.5">
                  <button
                    type="button"
                    @click="emit('view-pdf', pub)"
                    class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 transition cursor-pointer inline-flex items-center space-x-1"
                    title="Lihat berkas PDF asli BPS untuk cross-check"
                  >
                    <FileText class="w-3.5 h-3.5" />
                    <span>Lihat PDF</span>
                  </button>

                  <button
                    type="button"
                    @click="emit('preview-conversion', pub.doc_id)"
                    class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 transition cursor-pointer inline-flex items-center space-x-1"
                    title="Baca hasil konversi tabel & narasi dalam tampilan ramah manusia"
                  >
                    <BookOpen class="w-3.5 h-3.5" />
                    <span>Hasil Konversi</span>
                  </button>

                  <button
                    type="button"
                    @click="emit('verify-publication', pub.doc_id)"
                    class="px-2 py-1.5 rounded-lg text-[11px] font-bold bg-white hover:bg-sky-50 text-sky-700 border border-sky-300 transition cursor-pointer inline-flex items-center space-x-1"
                    title="Periksa integritas SHA-256 berkas PDF"
                  >
                    <FileCheck class="w-3.5 h-3.5 text-sky-600" />
                    <span>Cek</span>
                  </button>

                  <button
                    type="button"
                    @click="emit('toggle-publication', pub.doc_id)"
                    class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold transition cursor-pointer inline-flex items-center space-x-1"
                    :class="expandedPubIds.has(pub.doc_id)
                      ? 'bg-sky-700 text-white shadow-2xs'
                      : 'bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200'"
                  >
                    <span>Tabel ({{ pub.total_tabel }})</span>
                    <ChevronDown v-if="expandedPubIds.has(pub.doc_id)" class="w-3.5 h-3.5" />
                    <ChevronRight v-else class="w-3.5 h-3.5" />
                  </button>
                </div>
              </td>
            </tr>

            <!-- EXPANDED ACCORDION ROW -->
            <tr v-if="expandedPubIds.has(pub.doc_id)" class="bg-sky-50 border-b border-sky-200">
              <td colspan="8" class="p-0">
                <div class="w-full box-border py-4 px-6 sm:px-10 bg-gradient-to-b from-sky-100/80 to-sky-50 border-y border-sky-200">
                  <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div class="flex items-center space-x-2">
                      <span class="text-xs font-black text-sky-950 uppercase tracking-wider flex items-center space-x-1.5">
                        <Grid class="w-3.5 h-3.5 text-sky-700" />
                        <span>Daftar Tabel Hasil Ekstraksi: {{ pub.judul }}</span>
                      </span>
                      <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-sky-100 text-sky-800 border border-sky-200">
                        {{ (pubTablesCache[pub.doc_id] || []).length }} Tabel Valid
                      </span>
                      <button
                        type="button"
                        @click.stop="emit('refresh-tables', pub.doc_id)"
                        class="p-1 rounded text-slate-400 hover:text-sky-700 hover:bg-sky-100 transition cursor-pointer"
                        title="Muat ulang tabel publikasi"
                      >
                        <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': isLoadingTables[pub.doc_id] }" />
                      </button>
                    </div>
                    <span class="text-[11px] text-slate-500">
                      Klik <strong>"Baca Tabel"</strong> untuk memeriksa data dalam format rapi manusia.
                    </span>
                  </div>

                  <div v-if="isLoadingTables[pub.doc_id]" class="py-8 text-center text-slate-400">
                    <RefreshCw class="w-5 h-5 animate-spin mx-auto mb-1.5 text-sky-600" />
                    <span class="text-xs font-medium">Mengambil data tabel dari PostgreSQL...</span>
                  </div>

                  <div
                    v-else-if="!pubTablesCache[pub.doc_id] || pubTablesCache[pub.doc_id].length === 0"
                    class="py-6 text-center text-slate-400 border border-dashed border-slate-200 rounded-xl bg-white"
                  >
                    <Database class="w-5 h-5 mx-auto mb-1 text-slate-300" />
                    <span class="text-xs">Tidak ada tabel statistik yang diekstrak dari publikasi ini.</span>
                  </div>

                  <div v-else class="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-2xs">
                    <table class="w-full text-left text-xs">
                      <thead class="bg-sky-100 border-b border-sky-200 text-slate-700 uppercase text-[9px] font-bold tracking-wider">
                        <tr>
                          <th class="w-8 px-3 py-2 text-center">No.</th>
                          <th class="px-3 py-2">Judul Tabel Statistik</th>
                          <th class="px-3 py-2 text-center">Hal.</th>
                          <th class="px-3 py-2">Dimensi</th>
                          <th class="px-3 py-2">Satuan</th>
                          <th class="px-3 py-2">Sumber</th>
                          <th class="px-3 py-2 text-right">Aksi</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-slate-100 text-[11px]">
                        <tr
                          v-for="(tbl, tIdx) in pubTablesCache[pub.doc_id]"
                          :key="tbl.table_id"
                          class="hover:bg-sky-50/40 transition group cursor-pointer"
                          @click="emit('open-table-detail', tbl.table_id)"
                        >
                          <td class="px-3 py-2 text-center font-mono text-slate-400">{{ tIdx + 1 }}</td>
                          <td class="px-3 py-2 font-bold text-slate-900 group-hover:text-sky-800 transition">
                            <div>{{ tbl.judul_tabel }}</div>
                            <span class="text-[9px] font-mono text-slate-400">ID: {{ tbl.table_id }}</span>
                          </td>
                          <td class="px-3 py-2 text-center font-mono font-bold text-slate-600">
                            <span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">Hal. {{ tbl.halaman }}</span>
                          </td>
                          <td class="px-3 py-2 text-slate-600 font-mono">
                            <span class="font-bold text-slate-800">{{ tbl.row_count }}</span> baris ×
                            <span class="font-bold text-slate-800">{{ tbl.column_count }}</span> kolom
                          </td>
                          <td class="px-3 py-2 text-slate-500 truncate max-w-[120px]">{{ tbl.satuan || '-' }}</td>
                          <td class="px-3 py-2 text-slate-500 truncate max-w-[130px]">{{ tbl.sumber || 'BPS Kabupaten Demak' }}</td>
                          <td class="px-3 py-2 text-right whitespace-nowrap">
                            <button
                              type="button"
                              @click.stop="emit('open-table-detail', tbl.table_id)"
                              class="px-2.5 py-1 rounded text-[10px] font-bold bg-sky-50 hover:bg-sky-100 text-sky-800 border border-sky-200 transition cursor-pointer inline-flex items-center space-x-1"
                            >
                              <Eye class="w-3 h-3" />
                              <span>Baca Tabel</span>
                            </button>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>

    <!-- Pagination Toolbar -->
    <div class="px-5 py-4 border-t border-slate-200 bg-slate-50/50 flex flex-col sm:flex-row items-center justify-between gap-3">
      <div class="text-xs text-slate-500">
        Menampilkan <span class="font-bold text-slate-800">{{ startIndex }}</span>
        hingga <span class="font-bold text-slate-800">{{ endIndex }}</span>
        dari <span class="font-bold text-slate-800">{{ totalPubs }}</span> publikasi resmi
      </div>

      <div class="flex items-center space-x-2">
        <button
          type="button"
          @click="emit('prev-page')"
          :disabled="currentPage === 1"
          class="px-3 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed transition cursor-pointer"
        >
          ← Sebelumnya
        </button>
        <span class="text-xs font-mono font-bold text-slate-600 px-2">
          Hal {{ currentPage }} / {{ totalPages }}
        </span>
        <button
          type="button"
          @click="emit('next-page')"
          :disabled="currentPage >= totalPages"
          class="px-3 py-1.5 bg-white border border-slate-200 rounded-lg text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed transition cursor-pointer"
        >
          Berikutnya →
        </button>
      </div>
    </div>
  </div>
</template>

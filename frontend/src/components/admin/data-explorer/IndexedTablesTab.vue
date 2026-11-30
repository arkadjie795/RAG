<script setup>
import { computed } from 'vue'
import {
  Database,
  RefreshCw,
  AlertCircle,
  Eye,
  Download,
  BookOpen
} from 'lucide-vue-next'
import { getTableCsvExportUrl } from '../../../lib/api'

const props = defineProps({
  tables: { type: Array, required: true },
  totalTables: { type: Number, required: true },
  isLoading: { type: Boolean, default: false },
  errorMessage: { type: String, default: '' },
  currentPage: { type: Number, default: 1 },
  totalPages: { type: Number, default: 1 },
  pageSize: { type: Number, default: 25 }
})

const emit = defineEmits([
  'open-table-detail',
  'preview-publication',
  'prev-page',
  'next-page'
])

const startIndex = computed(() => (props.totalTables === 0 ? 0 : (props.currentPage - 1) * props.pageSize + 1))
const endIndex = computed(() => Math.min(props.currentPage * props.pageSize, props.totalTables))
</script>

<template>
  <div class="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
    <div class="overflow-x-auto">
      <table class="w-full text-left text-xs text-slate-700">
        <thead class="bg-slate-50/80 border-b border-slate-200 text-slate-600 uppercase text-[10px] font-bold tracking-wider">
          <tr>
            <th class="px-4 py-3.5">Judul Tabel Statistik</th>
            <th class="px-4 py-3.5">Publikasi Asal</th>
            <th class="px-4 py-3.5">Wilayah</th>
            <th class="px-4 py-3.5 text-center">Tahun / Hal.</th>
            <th class="px-4 py-3.5">Dimensi & Satuan</th>
            <th class="px-4 py-3.5 text-right">Aksi</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <!-- Loading -->
          <tr v-if="isLoading" class="text-center">
            <td colspan="6" class="py-14 text-slate-400">
              <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-sky-600" />
              <span class="font-medium text-xs">Memuat daftar tabel terindeks dari PostgreSQL...</span>
            </td>
          </tr>

          <!-- Empty -->
          <tr v-else-if="tables.length === 0" class="text-center">
            <td colspan="6" class="py-14 text-slate-400">
              <template v-if="errorMessage">
                <AlertCircle class="w-8 h-8 mx-auto mb-2 text-rose-400" />
                <span class="font-bold text-xs text-rose-700 block">Gagal Memuat Tabel Terindeks</span>
              </template>
              <template v-else>
                <Database class="w-7 h-7 mx-auto mb-2 text-slate-300" />
                <span class="font-medium text-xs">Tidak ada tabel statistik terindeks yang cocok dengan filter.</span>
              </template>
            </td>
          </tr>

          <!-- Rows -->
          <tr
            v-else
            v-for="tbl in tables"
            :key="tbl.table_id"
            class="hover:bg-sky-50/30 transition group cursor-pointer"
            @click="emit('open-table-detail', tbl.table_id)"
          >
            <td class="px-4 py-3.5 font-bold text-slate-900 group-hover:text-sky-900 transition max-w-md">
              <div class="text-xs font-bold leading-snug">{{ tbl.judul_tabel }}</div>
              <div class="flex items-center space-x-2 mt-1">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-100 text-slate-500 border border-slate-200">
                  {{ tbl.table_id }}
                </span>
              </div>
            </td>

            <td class="px-4 py-3.5 max-w-xs" @click.stop>
              <button
                type="button"
                @click="emit('preview-publication', tbl.doc_id)"
                class="text-left text-[11px] font-semibold text-sky-700 hover:text-sky-900 hover:underline inline-flex items-start space-x-1 cursor-pointer"
                title="Lihat seluruh hasil konversi publikasi ini"
              >
                <BookOpen class="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span class="line-clamp-2">{{ tbl.doc_title || tbl.doc_id }}</span>
              </button>
            </td>

            <td class="px-4 py-3.5 whitespace-nowrap">
              <span
                class="px-2 py-0.5 rounded-full text-[10px] font-semibold border"
                :class="(tbl.daerah || '').includes('Kecamatan')
                  ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                  : 'bg-slate-100 text-slate-700 border-slate-200'"
              >
                {{ tbl.daerah || 'Kabupaten Demak' }}
              </span>
            </td>

            <td class="px-4 py-3.5 text-center whitespace-nowrap font-mono text-[11px]">
              <span class="font-bold text-slate-800">{{ tbl.tahun || '-' }}</span>
              <span class="text-slate-400 mx-1">•</span>
              <span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">Hal. {{ tbl.halaman || 1 }}</span>
            </td>

            <td class="px-4 py-3.5 whitespace-nowrap text-[11px]">
              <div class="font-mono text-slate-700">
                <span class="font-bold">{{ tbl.row_count }}</span> baris ×
                <span class="font-bold">{{ tbl.column_count }}</span> kolom
              </div>
              <div class="text-[10px] text-slate-400 truncate max-w-[160px]">
                Satuan: {{ tbl.satuan && tbl.satuan !== 'N/A' ? tbl.satuan : '-' }}
              </div>
            </td>

            <td class="px-4 py-3.5 text-right whitespace-nowrap" @click.stop>
              <div class="flex items-center justify-end space-x-1.5">
                <button
                  type="button"
                  @click="emit('open-table-detail', tbl.table_id)"
                  class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-sky-50 hover:bg-sky-100 text-sky-800 border border-sky-200 transition cursor-pointer inline-flex items-center space-x-1"
                >
                  <Eye class="w-3.5 h-3.5" />
                  <span>Baca Tabel</span>
                </button>
                <a
                  :href="getTableCsvExportUrl(tbl.table_id)"
                  class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 transition inline-flex items-center space-x-1"
                  title="Unduh tabel sebagai CSV (Excel)"
                >
                  <Download class="w-3.5 h-3.5" />
                  <span>CSV</span>
                </a>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Pagination -->
    <div class="px-5 py-4 border-t border-slate-200 bg-slate-50/50 flex flex-col sm:flex-row items-center justify-between gap-3">
      <div class="text-xs text-slate-500">
        Menampilkan <span class="font-bold text-slate-800">{{ startIndex }}</span>
        hingga <span class="font-bold text-slate-800">{{ endIndex }}</span>
        dari <span class="font-bold text-slate-800">{{ totalTables.toLocaleString('id-ID') }}</span> tabel terindeks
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

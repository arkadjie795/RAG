<script setup>
import { computed } from 'vue'
import {
  Globe,
  RefreshCw,
  AlertCircle,
  Eye,
  Download,
  GitCompare,
  ChevronRight,
  RotateCcw
} from 'lucide-vue-next'
import { getTableCsvExportUrl } from '../../../lib/api'

const props = defineProps({
  tables: { type: Array, required: true },
  totalTables: { type: Number, required: true },
  facets: {
    type: Object,
    default: () => ({ menus: [], submenus: [], subsubmenus: [], counts_by_type: {} })
  },
  filterSourceType: { type: String, default: '' },
  filterMenu: { type: String, default: '' },
  filterSubmenu: { type: String, default: '' },
  filterSubsubmenu: { type: String, default: '' },
  isLoading: { type: Boolean, default: false },
  errorMessage: { type: String, default: '' },
  currentPage: { type: Number, default: 1 },
  totalPages: { type: Number, default: 1 },
  pageSize: { type: Number, default: 25 }
})

const emit = defineEmits([
  'update:filterSourceType',
  'update:filterMenu',
  'update:filterSubmenu',
  'update:filterSubsubmenu',
  'apply-filters',
  'reset-taxonomy',
  'open-table-detail',
  'open-cross-check',
  'prev-page',
  'next-page'
])

const startIndex = computed(() => (props.totalTables === 0 ? 0 : (props.currentPage - 1) * props.pageSize + 1))
const endIndex = computed(() => Math.min(props.currentPage * props.pageSize, props.totalTables))

const hasTaxonomyFilter = computed(() =>
  Boolean(props.filterSourceType || props.filterMenu || props.filterSubmenu || props.filterSubsubmenu)
)

function onSourceChange(val) {
  emit('update:filterSourceType', val)
  emit('apply-filters')
}

function onMenuChange(val) {
  emit('update:filterMenu', val)
  emit('update:filterSubmenu', '')
  emit('update:filterSubsubmenu', '')
  emit('apply-filters')
}

function onSubmenuChange(val) {
  emit('update:filterSubmenu', val)
  emit('update:filterSubsubmenu', '')
  emit('apply-filters')
}

function onSubsubmenuChange(val) {
  emit('update:filterSubsubmenu', val)
  emit('apply-filters')
}
</script>

<template>
  <div class="space-y-4">
    <!-- Dedicated API Taxonomy Filter Card (Menu -> Submenu -> Subsubmenu) -->
    <div class="bg-indigo-50/50 border border-indigo-200 rounded-2xl p-4 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center space-x-2">
          <Globe class="w-4 h-4 text-indigo-600" />
          <span class="text-xs font-black text-indigo-950">
            Taksonomi Resmi Web API BPS (Menu → Submenu → Subsubmenu)
          </span>
        </div>
        <div class="flex items-center space-x-2 text-[11px]">
          <span class="px-2 py-0.5 rounded-full bg-white border border-indigo-200 font-bold text-indigo-800">
            Statis: {{ facets?.counts_by_type?.bps_api_statictable || 0 }}
          </span>
          <span class="px-2 py-0.5 rounded-full bg-white border border-teal-200 font-bold text-teal-800">
            Dinamis: {{ facets?.counts_by_type?.bps_api_dynamic || 0 }}
          </span>
          <button
            v-if="hasTaxonomyFilter"
            type="button"
            @click="emit('reset-taxonomy')"
            class="px-2 py-0.5 rounded-lg bg-white hover:bg-slate-100 text-slate-600 border border-slate-300 font-bold inline-flex items-center space-x-1 cursor-pointer"
          >
            <RotateCcw class="w-3 h-3" />
            <span>Reset Menu</span>
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div>
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Jenis Tabel API:</label>
          <select
            :value="filterSourceType"
            @change="onSourceChange($event.target.value)"
            class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Semua Tabel Web API</option>
            <option value="bps_api_statictable">Tabel Statis (HTML/Excel Resmi)</option>
            <option value="bps_api_dynamic">Tabel Dinamis (Variabel Multi-Tahun)</option>
          </select>
        </div>

        <div>
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Menu Utama (subcat):</label>
          <select
            :value="filterMenu"
            @change="onMenuChange($event.target.value)"
            class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Semua Menu</option>
            <option v-for="m in facets?.menus || []" :key="m" :value="m">{{ m }}</option>
          </select>
        </div>

        <div>
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Submenu (subject):</label>
          <select
            :value="filterSubmenu"
            @change="onSubmenuChange($event.target.value)"
            class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Semua Submenu</option>
            <option v-for="sm in facets?.submenus || []" :key="sm" :value="sm">{{ sm }}</option>
          </select>
        </div>

        <div>
          <label class="block text-[11px] font-bold text-slate-600 mb-1">Subsubmenu (subcsa):</label>
          <select
            :value="filterSubsubmenu"
            @change="onSubsubmenuChange($event.target.value)"
            class="w-full text-xs bg-white border border-slate-300 rounded-xl px-3 py-2 text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Semua Subsubmenu</option>
            <option v-for="ssm in facets?.subsubmenus || []" :key="ssm" :value="ssm">{{ ssm }}</option>
          </select>
        </div>
      </div>
    </div>

    <!-- Dedicated BPS API Tables Table -->
    <div class="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs text-slate-700">
          <thead class="bg-slate-50/80 border-b border-slate-200 text-slate-600 uppercase text-[10px] font-bold tracking-wider">
            <tr>
              <th class="px-4 py-3.5">Judul Tabel & Hierarki Menu BPS</th>
              <th class="px-4 py-3.5">Jenis API</th>
              <th class="px-4 py-3.5 text-center">Tahun Data</th>
              <th class="px-4 py-3.5">Dimensi & Satuan</th>
              <th class="px-4 py-3.5 text-right">Aksi & Cross-Check</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-if="isLoading" class="text-center">
              <td colspan="5" class="py-14 text-slate-400">
                <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-indigo-600" />
                <span class="font-medium text-xs">Memuat katalog tabel resmi Web API BPS...</span>
              </td>
            </tr>

            <tr v-else-if="tables.length === 0" class="text-center">
              <td colspan="5" class="py-14 text-slate-400">
                <template v-if="errorMessage">
                  <AlertCircle class="w-8 h-8 mx-auto mb-2 text-rose-400" />
                  <span class="font-bold text-xs text-rose-700 block">Gagal Memuat Tabel Web API BPS</span>
                </template>
                <template v-else>
                  <Globe class="w-7 h-7 mx-auto mb-2 text-slate-300" />
                  <span class="font-medium text-xs block">Belum ada tabel Web API BPS tersinkronisasi atau tidak cocok dengan filter.</span>
                  <span class="text-[11px] text-slate-400 mt-1 block">Gunakan menu Ingestion Hub untuk menarik Tabel Statis / Dinamis resmi Web API BPS.</span>
                </template>
              </td>
            </tr>

            <tr
              v-else
              v-for="tbl in tables"
              :key="tbl.table_id"
              class="hover:bg-indigo-50/30 transition group cursor-pointer"
              @click="emit('open-table-detail', tbl.table_id)"
            >
              <td class="px-4 py-3.5 max-w-xl">
                <!-- Breadcrumb Menu > Submenu > Subsubmenu -->
                <div class="flex flex-wrap items-center gap-1 text-[10px] font-bold text-indigo-700 mb-1">
                  <span class="px-1.5 py-0.5 rounded bg-indigo-50 border border-indigo-200">{{ tbl.menu_name }}</span>
                  <ChevronRight class="w-3 h-3 text-slate-400" />
                  <span class="px-1.5 py-0.5 rounded bg-sky-50 border border-sky-200 text-sky-800">{{ tbl.submenu_name }}</span>
                  <template v-if="tbl.subsubmenu_name && tbl.subsubmenu_name !== tbl.submenu_name">
                    <ChevronRight class="w-3 h-3 text-slate-400" />
                    <span class="px-1.5 py-0.5 rounded bg-slate-100 border border-slate-200 text-slate-700">{{ tbl.subsubmenu_name }}</span>
                  </template>
                </div>
                <div class="text-xs font-bold text-slate-900 group-hover:text-indigo-950 leading-snug">
                  {{ tbl.judul_tabel }}
                </div>
                <div class="flex items-center space-x-2 mt-1">
                  <span class="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-100 text-slate-500 border border-slate-200">
                    {{ tbl.table_number || tbl.table_id }}
                  </span>
                </div>
              </td>

              <td class="px-4 py-3.5 whitespace-nowrap">
                <span
                  class="px-2.5 py-1 rounded-full text-[10px] font-black border"
                  :class="tbl.source_type === 'bps_api_dynamic'
                    ? 'bg-teal-50 text-teal-800 border-teal-200'
                    : 'bg-indigo-50 text-indigo-800 border-indigo-200'"
                >
                  {{ tbl.source_type === 'bps_api_dynamic' ? 'API Dinamis' : 'API Statis' }}
                </span>
              </td>

              <td class="px-4 py-3.5 text-center whitespace-nowrap font-mono text-[11px] font-bold text-slate-800">
                {{ tbl.tahun || '-' }}
              </td>

              <td class="px-4 py-3.5 whitespace-nowrap text-[11px]">
                <div class="font-mono text-slate-700">
                  <span class="font-bold">{{ tbl.row_count }}</span> baris ×
                  <span class="font-bold">{{ tbl.column_count }}</span> kolom
                </div>
                <div class="text-[10px] text-slate-400 truncate max-w-[170px]">
                  Satuan: {{ tbl.satuan && tbl.satuan !== 'N/A' ? tbl.satuan : '-' }}
                </div>
              </td>

              <td class="px-4 py-3.5 text-right whitespace-nowrap" @click.stop>
                <div class="flex items-center justify-end space-x-1.5">
                  <button
                    type="button"
                    @click="emit('open-cross-check', tbl.table_id)"
                    class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-amber-50 hover:bg-amber-100 text-amber-900 border border-amber-300 transition cursor-pointer inline-flex items-center space-x-1"
                    title="Bandingkan langsung angka Web API BPS dengan tabel hasil ekstraksi PDF publikasi"
                  >
                    <GitCompare class="w-3.5 h-3.5 text-amber-700" />
                    <span>Cross-Check PDF</span>
                  </button>
                  <button
                    type="button"
                    @click="emit('open-table-detail', tbl.table_id)"
                    class="px-2.5 py-1.5 rounded-lg text-[11px] font-bold bg-indigo-50 hover:bg-indigo-100 text-indigo-800 border border-indigo-200 transition cursor-pointer inline-flex items-center space-x-1"
                  >
                    <Eye class="w-3.5 h-3.5" />
                    <span>Baca</span>
                  </button>
                  <a
                    :href="getTableCsvExportUrl(tbl.table_id)"
                    class="px-2 py-1.5 rounded-lg text-[11px] font-bold bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 transition inline-flex items-center"
                    title="Unduh CSV"
                  >
                    <Download class="w-3.5 h-3.5" />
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
          dari <span class="font-bold text-slate-800">{{ totalTables.toLocaleString('id-ID') }}</span> tabel Web API BPS
        </div>

        <div class="flex items-center space-x-2">
          <button
            type="button"
            @click="emit('prev-page')"
            :disabled="currentPage <= 1"
            class="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
          >
            Sebelumnya
          </button>
          <span class="text-xs font-mono font-bold text-slate-600 px-2">
            Hal. {{ currentPage }} / {{ totalPages }}
          </span>
          <button
            type="button"
            @click="emit('next-page')"
            :disabled="currentPage >= totalPages"
            class="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
          >
            Berikutnya
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import {
  FileCheck,
  FileText,
  X,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  Copy,
  Check
} from 'lucide-vue-next'

defineProps({
  open: { type: Boolean, default: false },
  isVerifying: { type: Boolean, default: false },
  verifyData: { type: Object, default: null },
  copiedChecksum: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'copy-checksum', 'view-pdf'])
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 overflow-y-auto bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 transition-opacity"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-2xl bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col">
      <!-- Modal Header -->
      <div class="p-5 border-b border-slate-200 flex items-start justify-between bg-gradient-to-r from-sky-50 via-white to-slate-50">
        <div class="flex items-center space-x-3">
          <div class="w-10 h-10 rounded-xl bg-sky-100 border border-sky-200 flex items-center justify-center text-sky-700">
            <FileCheck class="w-5 h-5" />
          </div>
          <div>
            <div class="flex items-center space-x-2">
              <span class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase bg-emerald-100 text-emerald-800 border border-emerald-300">
                Verifikasi Berkas Resmi BPS
              </span>
              <span class="text-[11px] font-mono text-slate-500">ID: {{ verifyData?.doc_id }}</span>
            </div>
            <h3 class="text-sm sm:text-base font-black text-slate-900 mt-1">
              {{ verifyData?.title || 'Memeriksa Dokumen...' }}
            </h3>
          </div>
        </div>

        <button
          @click="emit('close')"
          class="text-slate-400 hover:text-slate-700 p-1 rounded-lg hover:bg-slate-200 transition cursor-pointer"
        >
          <X class="w-5 h-5" />
        </button>
      </div>

      <!-- Modal Body -->
      <div class="p-5 sm:p-6 space-y-5 overflow-y-auto max-h-[75vh]">
        <div v-if="isVerifying" class="py-12 text-center text-slate-400">
          <RefreshCw class="w-6 h-6 animate-spin mx-auto mb-2 text-sky-600" />
          <span class="text-xs font-medium">Melakukan verifikasi integritas checksum SHA-256 berkas fisik di server...</span>
        </div>

        <div v-else-if="verifyData" class="space-y-4">
          <div
            class="p-4 rounded-xl border flex items-center space-x-3"
            :class="verifyData.file_exists
              ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
              : 'bg-amber-50/70 border-amber-200 text-amber-900'"
          >
            <CheckCircle2 v-if="verifyData.file_exists" class="w-5 h-5 text-emerald-600 shrink-0" />
            <AlertCircle v-else class="w-5 h-5 text-amber-600 shrink-0" />
            <div>
              <p class="text-xs font-bold">
                {{ verifyData.file_exists ? 'Berkas Fisik Terverifikasi Ada di Server' : 'Berkas Fisik Belum Ditemukan di Storage' }}
              </p>
              <p class="text-[11px] text-slate-600 mt-0.5">
                {{ verifyData.file_exists
                  ? 'Berkas PDF resmi tersimpan valid di penyimpanan lokal server dan siap diproses.'
                  : 'Sistem mencatat metadata namun berkas PDF fisik belum berada di direktori lokal.' }}
              </p>
            </div>
          </div>

          <div class="border border-slate-200 rounded-xl overflow-hidden bg-slate-50/40">
            <div class="bg-slate-100/70 px-4 py-2 border-b border-slate-200">
              <span class="text-[11px] font-bold text-slate-700 uppercase tracking-wider">Spesifikasi & Integritas Dokumen</span>
            </div>
            <div class="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <span class="text-slate-400 text-[11px]">Tanggal Rilis BPS:</span>
                <p class="font-bold text-slate-800">{{ verifyData.release_date }}</p>
              </div>
              <div>
                <span class="text-slate-400 text-[11px]">Cakupan Wilayah:</span>
                <p class="font-bold text-slate-800">{{ verifyData.daerah }}</p>
              </div>
              <div>
                <span class="text-slate-400 text-[11px]">Kategori Publikasi:</span>
                <p class="font-bold text-slate-800">{{ verifyData.category }}</p>
              </div>
              <div>
                <span class="text-slate-400 text-[11px]">Jumlah Halaman PDF:</span>
                <p class="font-bold text-slate-800">{{ verifyData.page_count ? `${verifyData.page_count} Halaman` : 'Tidak terdeteksi' }}</p>
              </div>
              <div>
                <span class="text-slate-400 text-[11px]">Ukuran Berkas:</span>
                <p class="font-bold text-slate-800">{{ verifyData.file_size_formatted }} ({{ verifyData.file_size_bytes.toLocaleString('id-ID') }} bytes)</p>
              </div>
              <div>
                <span class="text-slate-400 text-[11px]">Status Ekstraksi:</span>
                <span class="inline-block px-2 py-0.5 rounded text-[10px] font-black uppercase bg-sky-100 text-sky-800">
                  {{ verifyData.extraction_status }}
                </span>
              </div>
            </div>
          </div>

          <div class="space-y-1.5">
            <label class="block text-[11px] font-bold text-slate-700">Checksum Integritas SHA-256 (Anti-Tampering):</label>
            <div class="flex items-center space-x-2">
              <div class="bg-slate-900 text-emerald-400 p-2.5 rounded-xl font-mono text-[11px] flex-1 break-all select-all border border-slate-800">
                {{ verifyData.checksum_sha256 || 'Checksum belum dihitung' }}
              </div>
              <button
                type="button"
                @click="emit('copy-checksum', verifyData.checksum_sha256)"
                class="px-3 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold transition cursor-pointer flex items-center space-x-1"
                title="Salin Checksum SHA-256"
              >
                <Check v-if="copiedChecksum" class="w-4 h-4 text-emerald-600" />
                <Copy v-else class="w-4 h-4" />
              </button>
            </div>
          </div>

          <div class="space-y-1.5">
            <label class="block text-[11px] font-bold text-slate-700">Jalur File di Server (Local Storage Path):</label>
            <div class="bg-slate-100 text-slate-700 p-2.5 rounded-xl font-mono text-[11px] break-all border border-slate-200">
              {{ verifyData.local_file_path || 'Tidak ada jalur berkas lokal' }}
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3 text-xs">
            <div class="bg-sky-50 border border-sky-200 p-3 rounded-xl text-center">
              <span class="text-[10px] font-bold text-sky-600 uppercase tracking-wider">Tabel Statistik PostgreSQL</span>
              <p class="text-xl font-black text-sky-900 mt-0.5">{{ verifyData.total_tables }} Tabel</p>
              <span class="text-[10px] text-sky-700">Tersimpan di `statistical_tables`</span>
            </div>
            <div class="bg-indigo-50 border border-indigo-200 p-3 rounded-xl text-center">
              <span class="text-[10px] font-bold text-indigo-600 uppercase tracking-wider">Vektor Terindeks pgvector</span>
              <p class="text-xl font-black text-indigo-900 mt-0.5">{{ verifyData.total_chunks }} Chunks</p>
              <span class="text-[10px] text-indigo-700">Tersimpan di `vector_chunks`</span>
            </div>
          </div>

          <div v-if="verifyData.pdf_url" class="pt-1 flex items-center justify-between text-xs text-slate-500">
            <span>Sumber Portal Web BPS:</span>
            <a
              :href="verifyData.pdf_url"
              target="_blank"
              rel="noopener noreferrer"
              class="text-sky-600 hover:text-sky-800 font-bold flex items-center space-x-1"
            >
              <span>Buka Tautan Asli BPS</span>
              <ExternalLink class="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      </div>

      <!-- Modal Footer -->
      <div class="p-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
        <button
          v-if="verifyData?.file_exists"
          type="button"
          @click="emit('view-pdf', { doc_id: verifyData.doc_id, judul: verifyData.title, pdf_url: verifyData.pdf_url, file_path: verifyData.local_file_path })"
          class="px-3.5 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-bold transition cursor-pointer inline-flex items-center space-x-1.5"
        >
          <FileText class="w-3.5 h-3.5" />
          <span>Buka PDF Viewer</span>
        </button>
        <div v-else></div>

        <button
          type="button"
          @click="emit('close')"
          class="px-4 py-2 bg-slate-800 hover:bg-slate-900 text-white rounded-xl text-xs font-bold transition cursor-pointer"
        >
          Tutup Verifikasi
        </button>
      </div>
    </div>
  </div>
</template>

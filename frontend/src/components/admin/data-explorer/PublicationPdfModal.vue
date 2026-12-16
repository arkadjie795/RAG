<script setup>
import { ref, computed, watch } from 'vue'
import {
  FileText,
  X,
  ExternalLink,
  Download,
  RefreshCw,
  AlertCircle
} from 'lucide-vue-next'
import { getPublicationPdfUrl } from '../../../lib/api'

const props = defineProps({
  open: { type: Boolean, default: false },
  publication: { type: Object, default: null }
})

const emit = defineEmits(['close'])

const isChecking = ref(false)
const pdfAvailable = ref(true)
const errorDetail = ref('')

const pdfStreamUrl = computed(() => {
  if (!props.publication?.doc_id) return ''
  return getPublicationPdfUrl(props.publication.doc_id)
})

const pageNumber = computed(() => {
  const num = Number(props.publication?.halaman)
  return Number.isInteger(num) && num > 0 ? num : null
})

const pdfViewerUrl = computed(() => {
  if (!pdfStreamUrl.value) return ''
  return pageNumber.value ? `${pdfStreamUrl.value}#page=${pageNumber.value}` : pdfStreamUrl.value
})

watch(
  () => [props.open, props.publication?.doc_id],
  async ([isOpen, docId], _prev, onCleanup) => {
    if (!isOpen) return
    if (!docId) {
      isChecking.value = false
      pdfAvailable.value = false
      errorDetail.value = 'ID publikasi tidak tersedia untuk memuat berkas PDF.'
      return
    }
    const controller = new AbortController()
    onCleanup(() => controller.abort())

    isChecking.value = true
    pdfAvailable.value = true
    errorDetail.value = ''
    try {
      const resp = await fetch(getPublicationPdfUrl(docId), {
        method: 'HEAD',
        signal: controller.signal
      })
      if (!resp.ok) {
        pdfAvailable.value = false
        errorDetail.value = `Berkas PDF lokal tidak tersedia di server (HTTP ${resp.status}).`
      }
    } catch (err) {
      if (err?.name === 'AbortError') return
      pdfAvailable.value = false
      errorDetail.value = err.message || 'Gagal memuat berkas PDF dari server.'
    } finally {
      if (!controller.signal.aborted) {
        isChecking.value = false
      }
    }
  }
)
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-[70] bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-3 sm:p-5"
    @click.self="emit('close')"
  >
    <div class="w-full max-w-6xl h-[90vh] bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col">
      <!-- Header -->
      <div class="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center space-x-3 min-w-0">
          <div class="w-9 h-9 rounded-xl bg-rose-100 border border-rose-200 flex items-center justify-center text-rose-700 shrink-0">
            <FileText class="w-4 h-4" />
          </div>
          <div class="min-w-0">
            <div class="flex items-center space-x-2">
              <span class="px-2 py-0.5 rounded-full text-[10px] font-black uppercase bg-rose-100 text-rose-800 border border-rose-200">
                PDF Viewer Publikasi Asli BPS
              </span>
              <span
                v-if="pageNumber"
                class="px-2 py-0.5 rounded-full text-[10px] font-black bg-sky-100 text-sky-800 border border-sky-200"
              >
                Hal. {{ pageNumber }}
              </span>
              <span class="text-[11px] font-mono text-slate-500 truncate">{{ publication?.doc_id }}</span>
            </div>
            <h3 class="text-xs sm:text-sm font-extrabold text-slate-900 truncate mt-0.5">
              {{ publication?.judul || publication?.title || 'Dokumen PDF BPS' }}
            </h3>
          </div>
        </div>

        <div class="flex items-center space-x-2 shrink-0">
          <a
            v-if="pdfAvailable && pdfViewerUrl"
            :href="pdfViewerUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="px-3 py-1.5 rounded-lg text-xs font-bold bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 transition inline-flex items-center space-x-1"
          >
            <ExternalLink class="w-3.5 h-3.5" />
            <span class="hidden sm:inline">Tab Baru</span>
          </a>

          <a
            v-if="pdfAvailable && pdfStreamUrl"
            :href="pdfStreamUrl"
            download
            class="px-3 py-1.5 rounded-lg text-xs font-bold bg-sky-700 hover:bg-sky-800 text-white transition inline-flex items-center space-x-1"
          >
            <Download class="w-3.5 h-3.5" />
            <span class="hidden sm:inline">Unduh PDF</span>
          </a>

          <button
            type="button"
            @click="emit('close')"
            class="text-slate-400 hover:text-slate-700 p-1.5 rounded-lg hover:bg-slate-200 transition cursor-pointer"
          >
            <X class="w-5 h-5" />
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="flex-1 bg-slate-100 relative overflow-hidden">
        <div v-if="isChecking" class="h-full flex flex-col items-center justify-center text-slate-500">
          <RefreshCw class="w-7 h-7 animate-spin text-sky-600 mb-2" />
          <span class="text-xs font-semibold">Memuat berkas PDF publikasi...</span>
        </div>

        <div v-else-if="!pdfAvailable" class="h-full flex items-center justify-center p-6">
          <div class="max-w-md w-full bg-white border border-amber-200 rounded-2xl p-6 text-center space-y-3 shadow-xs">
            <AlertCircle class="w-9 h-9 text-amber-500 mx-auto" />
            <h4 class="text-sm font-extrabold text-slate-900">Berkas PDF Lokal Tidak Tersedia</h4>
            <p class="text-xs text-slate-600 leading-relaxed">
              {{ errorDetail || 'Berkas PDF belum terunduh di penyimpanan lokal server.' }}
            </p>
            <div v-if="publication?.pdf_url" class="pt-2">
              <a
                :href="publication.pdf_url"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex items-center space-x-1.5 px-4 py-2 bg-sky-700 hover:bg-sky-800 text-white rounded-xl text-xs font-bold transition"
              >
                <span>Buka PDF dari Portal Resmi BPS</span>
                <ExternalLink class="w-3.5 h-3.5" />
              </a>
            </div>
          </div>
        </div>

        <iframe
          v-else
          :src="pdfViewerUrl"
          title="PDF Viewer Publikasi BPS"
          class="w-full h-full border-0 bg-white"
        />
      </div>
    </div>
  </div>
</template>

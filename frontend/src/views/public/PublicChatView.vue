<template>
  <div class="public-chat-page flex-1 flex flex-col max-w-[1360px] w-full mx-auto">
    <!-- TOP STATS / BANNER -->
    <section class="public-chat-hero">
      <div class="hero-robot" aria-hidden="true">
        <div class="robot-head">
          <span class="robot-antenna"></span>
          <div class="robot-eyes"><i></i><i></i></div>
        </div>
        <div class="robot-body">S<span>D</span></div>
      </div>

      <div class="hero-copy">
        <h1 class="public-chat-title">📊 Sahabat Data BPS Kabupaten Demak</h1>
        <p class="public-chat-description">
          Ajukan pertanyaan seputar indikator statistik resmi (Kependudukan, Pertanian, IPM, Kemiskinan, PDRB) Kabupaten Demak.
        </p>
      </div>

      <!-- Filter Controls -->
      <div class="hero-filters">
        <select
          v-model="selectedKecamatan"
          aria-label="Pilih kecamatan"
          class="focus:outline-none focus:ring-2 focus:ring-sky-500"
        >
          <option value="">Semua Kecamatan (Otomatis)</option>
          <option v-for="kec in KECAMATAN_LIST" :key="kec" :value="kec">{{ kec }}</option>
        </select>

        <select
          v-model="selectedTahun"
          aria-label="Pilih tahun"
          class="focus:outline-none focus:ring-2 focus:ring-sky-500"
        >
          <option value="">Semua Tahun</option>
          <option value="2025">2025</option>
          <option value="2024">2024</option>
          <option value="2023">2023</option>
          <option value="2022">2022</option>
        </select>

        <button
          type="button"
          :disabled="isLoading"
          @click="clearChat"
          class="reset-button"
          title="Bersihkan riwayat percakapan"
        >
          <RotateCcw class="w-4 h-4" />
          <span>Reset</span>
        </button>
      </div>
    </section>

    <!-- CHAT MESSAGES CONTAINER -->
    <section class="public-chat-window" aria-label="Percakapan Sahabat Data">
      <div class="chat-dots chat-dots-one" aria-hidden="true"></div>
      <div class="chat-dots chat-dots-two" aria-hidden="true"></div>
      <div class="public-chat-content space-y-5 overflow-y-auto pr-2">
        <!-- Empty State with Quick Prompts -->
        <div v-if="messages.length === 0" class="public-chat-welcome">
          <div class="public-chat-empty-icon">
            <MessageSquareText class="w-10 h-10" />
          </div>
          <div>
            <h3 class="public-chat-empty-title">Mulai Percakapan dengan Sahabat Data</h3>
            <p class="public-chat-empty-description">
              Pilih pertanyaan contoh di bawah ini atau ketik pertanyaan langsung di kolom chat:
            </p>
          </div>

          <div class="quick-prompt-grid">
            <button
              v-for="(prompt, idx) in QUICK_PROMPTS"
              :key="idx"
              @click="submitPrompt(prompt)"
              class="quick-prompt-card"
            >
              <span class="quick-prompt-icon" aria-hidden="true">
                <MessageSquareText class="w-5 h-5" />
              </span>
              <span>{{ prompt }}</span>
              <span class="quick-prompt-arrow" aria-hidden="true">›</span>
            </button>
          </div>
        </div>

        <!-- Render Messages -->
        <div
          v-for="(msg, index) in messages"
          :key="index"
          class="flex items-start space-x-3"
          :class="msg.role === 'user' ? 'justify-end' : 'justify-start'"
        >
          <!-- Assistant Avatar -->
          <div
            v-if="msg.role === 'assistant'"
            class="w-10 h-10 rounded-2xl bg-[#145b70] text-white flex items-center justify-center font-black text-xs shrink-0 shadow-sm"
          >
            BPS
          </div>

          <!-- Message Body -->
          <div
            class="max-w-[90%] sm:max-w-[80%] rounded-2xl p-4 sm:p-5 text-sm sm:text-base leading-relaxed"
            :class="msg.role === 'user'
              ? 'bg-[#173d55] text-white rounded-br-xs'
              : 'bg-[#f3f7f8] border border-slate-200 text-slate-900 rounded-bl-xs'"
          >
            <!-- Formatted Content -->
            <div class="whitespace-pre-wrap">{{ msg.content }}</div>

            <!-- Citations Accordion (Assistant only) -->
            <div v-if="msg.citations && msg.citations.length > 0" class="mt-3 pt-3 border-t border-slate-200/80">
              <span class="text-[11px] font-bold text-slate-500 flex items-center space-x-1 mb-2">
                <BookOpen class="w-3.5 h-3.5 text-sky-600" />
                <span>{{ msg.citations.length }} Sumber Referensi Publikasi BPS:</span>
              </span>

              <div class="space-y-1.5">
                <div
                  v-for="(cit, cIdx) in msg.citations"
                  :key="cIdx"
                  class="bg-white border border-slate-200 p-2.5 rounded-lg text-xs hover:border-sky-300 transition"
                >
                  <p class="font-bold text-sky-800">
                    <a
                      v-if="cit.link_publikasi"
                      :href="cit.link_publikasi"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="hover:underline hover:text-sky-700 transition flex items-center space-x-1"
                      title="Buka halaman publikasi resmi di demakkab.bps.go.id"
                    >
                      <span>{{ cit.dokumen_sumber || cit.dokumen || 'Publikasi BPS Kabupaten Demak' }}</span>
                      <ExternalLink class="w-3 h-3 text-sky-500" />
                    </a>
                    <span v-else>
                      {{ cit.dokumen_sumber || cit.dokumen || 'Publikasi BPS Kabupaten Demak' }}
                    </span>
                    <span v-if="cit.tahun" class="font-normal text-slate-500">({{ cit.tahun }})</span>
                  </p>
                  <div class="flex items-center space-x-3 text-[11px] text-slate-500 mt-1">
                    <span v-if="cit.halaman">Hal: <strong>{{ cit.halaman }}</strong></span>
                    <span v-if="cit.judul_tabel" class="truncate">Tabel: <strong>{{ cit.judul_tabel }}</strong></span>
                  </div>
                  <a
                    v-if="cit.link_publikasi"
                    :href="cit.link_publikasi"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="inline-flex items-center space-x-1 mt-2 text-[11px] font-bold text-sky-600 hover:text-sky-800 hover:underline transition"
                    title="Buka halaman publikasi resmi di demakkab.bps.go.id"
                  >
                    <ExternalLink class="w-3 h-3" />
                    <span>Buka di Situs Resmi BPS</span>
                  </a>
                </div>
              </div>
            </div>
          </div>

          <!-- User Avatar -->
          <div
            v-if="msg.role === 'user'"
            class="w-10 h-10 rounded-2xl bg-[#a84e16] text-white flex items-center justify-center font-bold text-xs shrink-0 shadow-sm"
          >
            You
          </div>
        </div>

        <!-- Loading Indicator -->
        <div v-if="isLoading" class="flex items-start space-x-3">
          <div class="w-10 h-10 rounded-2xl bg-[#145b70] text-white flex items-center justify-center font-bold text-xs shrink-0">
            BPS
          </div>
          <div class="bg-slate-50 border border-slate-200 rounded-2xl rounded-bl-xs p-4 flex items-center space-x-3 text-sm text-slate-700">
            <span class="flex h-2 w-2 relative">
              <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-sky-400 opacity-75"></span>
              <span class="relative inline-flex rounded-full h-2 w-2 bg-sky-500"></span>
            </span>
            <span>{{ loadingStatus }}</span>
          </div>
        </div>
      </div>

      <!-- INPUT BAR -->
      <div class="public-chat-composer">
        <form @submit.prevent="sendMessage" class="composer-form">
          <div class="composer-input-wrap">
            <MessageSquareText class="composer-input-icon" />
            <input
              v-model="inputQuery"
              type="text"
              placeholder="Ketik pertanyaan data statistik Demak di sini..."
              aria-label="Pertanyaan statistik"
              :disabled="isLoading"
            />
          </div>

          <button
            type="submit"
            :disabled="!inputQuery.trim() || isLoading"
            class="composer-send"
          >
            <Send class="w-4 h-4" />
            <span class="hidden sm:inline">Kirim</span>
          </button>
        </form>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, shallowRef } from 'vue'
import {
  MessageSquareText,
  Send,
  RotateCcw,
  BookOpen,
  ExternalLink
} from 'lucide-vue-next'
import {
  clearPublicChatSession,
  sendPublicChatMessage,
  streamPublicChatMessage
} from '../../lib/api'
import {
  getOrCreatePublicSessionId,
  rotatePublicSessionId
} from '../../lib/chatSession'

const KECAMATAN_LIST = [
  'Bonang', 'Demak', 'Dempet', 'Gajah', 'Guntur', 'Karanganyar',
  'Karangawen', 'Karangtengah', 'Kebonagung', 'Mijen', 'Mranggen',
  'Sayung', 'Wedung', 'Wonosalam'
]

const QUICK_PROMPTS = [
  'Berapa jumlah penduduk Kabupaten Demak tahun 2024?',
  'Bagaimana capaian Indeks Pembangunan Manusia (IPM) Demak?',
  'Berapa produksi padi sawah di Kecamatan Dempet?',
  'Siapa nama Kepala BPS Kabupaten Demak saat ini?'
]

const DEFAULT_LOADING_STATUS = 'Mencari data resmi di database BPS Demak...'

const messages = ref([])
const inputQuery = ref('')
const isLoading = ref(false)
const loadingStatus = shallowRef(DEFAULT_LOADING_STATUS)
const sessionId = shallowRef(getOrCreatePublicSessionId())
const selectedKecamatan = ref('')
const selectedTahun = ref('')

function submitPrompt(promptText) {
  inputQuery.value = promptText
  sendMessage()
}

async function sendMessage() {
  const query = inputQuery.value.trim()
  if (!query || isLoading.value) return

  // Add user message
  messages.value.push({ role: 'user', content: query })
  inputQuery.value = ''
  loadingStatus.value = DEFAULT_LOADING_STATUS
  isLoading.value = true

  // Add placeholder assistant message for streaming typing effect
  const assistantMsg = {
    role: 'assistant',
    content: '',
    citations: []
  }
  messages.value.push(assistantMsg)

  try {
    const payload = {
      message: query,
      session_id: sessionId.value,
      daerah: selectedKecamatan.value || null,
      tahun: selectedTahun.value || null,
      top_k: 4
    }

    try {
      await streamPublicChatMessage(
        payload,
        (token) => {
          assistantMsg.content += token
        },
        (meta) => {
          if (meta.citations) {
            assistantMsg.citations = meta.citations
          }
        },
        (status) => {
          const nextStatus = typeof status === 'string' ? status : status?.message
          if (nextStatus) {
            loadingStatus.value = nextStatus
          }
        }
      )
      if (!assistantMsg.content.trim()) {
        assistantMsg.content = 'Tidak ada respons yang dapat ditampilkan.'
      }
    } catch (streamErr) {
      console.warn('Streaming failed, fallback to standard POST:', streamErr)
      const res = await sendPublicChatMessage(payload)
      const assistantData = res.data || {}
      assistantMsg.content = assistantData.answer || 'Tidak ada respons yang dapat ditampilkan.'
      assistantMsg.citations = assistantData.citations || []
    }
  } catch (error) {
    assistantMsg.content = `Terjadi kendala saat menghubungi server data: ${error.message}. Silakan coba lagi.`
  } finally {
    isLoading.value = false
    loadingStatus.value = DEFAULT_LOADING_STATUS
  }
}

async function clearChat() {
  if (isLoading.value) return
  const previousSessionId = sessionId.value
  messages.value = []
  sessionId.value = rotatePublicSessionId()
  try {
    await clearPublicChatSession(previousSessionId)
  } catch (err) {
    console.warn('Failed to clear remote chat session:', err)
  }
}
</script>

<style scoped>
.public-chat-page {
  width: min(1360px, calc(100% - 48px));
  padding: 28px 0 30px;
}

.public-chat-hero {
  min-height: 162px;
  display: grid;
  grid-template-columns: 170px minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px;
  padding: 20px 30px;
  position: relative;
  overflow: hidden;
  border: 1px solid #d9e8fa;
  border-radius: 25px;
  background: linear-gradient(105deg, #dceeff 0%, #f4f9ff 55%, #dcecff 100%);
  box-shadow: 0 12px 30px rgb(35 78 124 / 7%);
}

.public-chat-hero::after {
  content: "";
  position: absolute;
  top: -175px;
  right: 14%;
  width: 250px;
  height: 250px;
  border-radius: 50%;
  background: rgb(255 255 255 / 33%);
}

.hero-robot {
  position: relative;
  z-index: 1;
  display: grid;
  width: 140px;
  height: 125px;
  place-items: center;
}

.robot-head {
  position: relative;
  width: 94px;
  height: 82px;
  border: 5px solid #174f83;
  border-radius: 30px 30px 25px 25px;
  background: linear-gradient(145deg, #fff, #d8edff);
  box-shadow: inset 0 -6px #c1dcf5, 0 7px 12px rgb(26 71 117 / 16%);
}

.robot-head::before {
  content: "";
  position: absolute;
  inset: 13px 10px 17px;
  border-radius: 18px;
  background: #123c65;
}

.robot-eyes {
  position: absolute;
  z-index: 1;
  top: 29px;
  left: 22px;
  display: flex;
  gap: 18px;
}

.robot-eyes i {
  width: 9px;
  height: 13px;
  border-radius: 50%;
  background: #75e3ff;
  box-shadow: 0 0 8px #75e3ff;
}

.robot-antenna {
  position: absolute;
  top: -19px;
  left: 40px;
  width: 6px;
  height: 22px;
  transform: rotate(-10deg);
  border-radius: 8px;
  background: #1b649e;
}

.robot-antenna::after {
  content: "";
  position: absolute;
  top: -5px;
  left: -3px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #ff9418;
}

.robot-body {
  position: absolute;
  bottom: 0;
  display: grid;
  width: 74px;
  height: 38px;
  place-items: center;
  border: 4px solid #174f83;
  border-radius: 18px 18px 9px 9px;
  background: #fff;
  color: #1593c5;
  font-size: 20px;
  font-weight: 900;
}

.robot-body span {
  color: #f28a16;
}

.hero-copy {
  position: relative;
  z-index: 1;
  padding-left: 24px;
  border-left: 3px solid #ff9418;
}

.public-chat-title {
  margin: 0 0 8px;
  color: #102b59;
  font-size: clamp(20px, 2.1vw, 29px);
  font-weight: 850;
  line-height: 1.2;
  letter-spacing: -0.6px;
}

.public-chat-description {
  max-width: 650px;
  margin: 0;
  color: #3c506c;
  font-size: 14px;
  line-height: 1.6;
}

.hero-filters {
  position: relative;
  z-index: 1;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.hero-filters select,
.reset-button {
  min-height: 44px;
  padding: 0 14px;
  border: 1px solid #cddced;
  border-radius: 13px;
  background: #fff;
  color: #233a5c;
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  box-shadow: 0 4px 12px rgb(36 75 117 / 6%);
}

.reset-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-weight: 700;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s, background-color 0.2s;
}

.reset-button:hover:not(:disabled) {
  border-color: #1676bd;
  color: #1676bd;
}

.reset-button:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.public-chat-window {
  position: relative;
  display: flex;
  min-height: 535px;
  flex-direction: column;
  overflow: hidden;
  margin-top: 27px;
  padding: 34px clamp(22px, 5vw, 68px) 22px;
  border: 1px solid #dbe6f3;
  border-radius: 27px;
  background: rgb(255 255 255 / 94%);
  box-shadow: 0 16px 40px rgb(25 62 104 / 6%);
}

.chat-dots {
  position: absolute;
  z-index: 0;
  width: 115px;
  height: 115px;
  opacity: 0.45;
  background-image: radial-gradient(#8dbdff 2px, transparent 2px);
  background-size: 15px 15px;
  pointer-events: none;
}

.chat-dots-one {
  top: 14px;
  left: 12px;
}

.chat-dots-two {
  right: 12px;
  bottom: 145px;
}

.public-chat-content {
  position: relative;
  z-index: 1;
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
}

.public-chat-welcome {
  position: relative;
  width: 100%;
  margin: auto auto 0;
  padding: 0 0 42px;
  text-align: center;
}

.public-chat-empty-icon {
  display: grid;
  width: 86px;
  height: 86px;
  place-items: center;
  margin: 0 auto 14px;
  border-radius: 28px;
  background: linear-gradient(145deg, #edf6ff, #d9ebff);
  color: #12639d;
  box-shadow: inset 0 0 0 1px #d5e8fb;
}

.public-chat-empty-icon :deep(svg) {
  width: 43px;
  height: 43px;
}

.public-chat-empty-title {
  margin: 0 0 8px;
  color: #102b59;
  font-size: 25px;
  font-weight: 750;
  letter-spacing: -0.5px;
}

.public-chat-empty-description {
  max-width: 560px;
  margin: 0 auto 27px;
  color: #65758c;
  font-size: 14px;
}

.quick-prompt-grid {
  display: grid;
  width: 100%;
  max-width: 930px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin: auto;
  text-align: left;
}

.quick-prompt-card {
  display: flex;
  min-width: 0;
  min-height: 76px;
  align-items: center;
  gap: 15px;
  padding: 13px 17px;
  border: 1px solid #d7e4f5;
  border-radius: 18px;
  background: #fff;
  color: #183153;
  font-family: inherit;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.45;
  text-align: left;
  box-shadow: 0 5px 16px rgb(28 71 114 / 4%);
  cursor: pointer;
  transition: transform 0.2s, border-color 0.2s, box-shadow 0.2s;
}

.quick-prompt-card:hover {
  transform: translateY(-2px);
  border-color: #9fc7f5;
  box-shadow: 0 9px 20px rgb(28 71 114 / 9%);
}

.quick-prompt-icon {
  display: grid;
  width: 43px;
  height: 43px;
  flex: none;
  place-items: center;
  border-radius: 50%;
  background: #e6f1ff;
  color: #1674c1;
}

.quick-prompt-card:nth-child(2) .quick-prompt-icon {
  background: #fff0dc;
  color: #e9820b;
}

.quick-prompt-card:nth-child(3) .quick-prompt-icon {
  background: #e1f7eb;
  color: #159653;
}

.quick-prompt-card:nth-child(4) .quick-prompt-icon {
  background: #eee9ff;
  color: #7955d9;
}

.quick-prompt-arrow {
  margin-left: auto;
  color: #102b59;
  font-size: 22px;
}

.public-chat-content > .flex.items-start {
  flex-shrink: 0;
}

.public-chat-composer {
  position: relative;
  z-index: 2;
  width: 100%;
  margin-top: auto;
  padding-top: 20px;
  border-top: 1px solid #edf1f6;
}

.composer-form {
  display: flex;
  align-items: center;
  gap: 12px;
}

.composer-input-wrap {
  display: flex;
  height: 62px;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 13px;
  padding: 0 19px;
  border: 1px solid #cfdced;
  border-radius: 18px;
  background: #fbfcff;
  box-shadow: inset 0 1px 3px rgb(20 47 76 / 3%);
}

.composer-input-icon {
  width: 21px;
  flex: none;
  color: #8b9cb3;
}

.composer-input-wrap input {
  width: 100%;
  min-width: 0;
  min-height: 44px;
  padding: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: #243b5b;
  font-family: inherit;
  font-size: 15px;
}

.composer-input-wrap input::placeholder {
  color: #9aa7b8;
}

.composer-send {
  display: inline-flex;
  height: 62px;
  min-width: 108px;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 0 22px;
  border: 0;
  border-radius: 17px;
  background: linear-gradient(135deg, #ffa21e, #ff8500);
  color: #fff;
  font-size: 14px;
  font-weight: 800;
  box-shadow: 0 6px 14px rgb(255 148 24 / 20%);
  cursor: pointer;
  transition: transform 0.2s, filter 0.2s;
}

.composer-send:hover:not(:disabled) {
  transform: translateY(-2px);
  filter: saturate(1.1);
}

.composer-send:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

@media (max-width: 900px) {
  .public-chat-hero {
    grid-template-columns: 115px minmax(0, 1fr);
  }

  .hero-robot {
    transform: scale(0.85);
    transform-origin: left center;
  }

  .hero-filters {
    grid-column: 2;
    justify-content: flex-start;
  }

  .hero-copy {
    padding-left: 17px;
  }

  .public-chat-window {
    min-height: 520px;
  }
}

@media (max-width: 639px) {
  .public-chat-page {
    width: calc(100% - 24px);
    padding: 15px 0 20px;
  }

  .public-chat-hero {
    display: block;
    min-height: 0;
    padding: 20px;
    border-radius: 20px;
  }

  .hero-robot {
    display: none;
  }

  .hero-copy {
    padding-left: 14px;
  }

  .public-chat-title {
    margin-bottom: 8px;
    font-size: 21px;
    line-height: 1.25;
  }

  .public-chat-description {
    font-size: 12px;
    line-height: 1.6;
  }

  .hero-filters {
    margin-top: 17px;
    gap: 8px;
  }

  .hero-filters select {
    min-width: 130px;
    flex: 1;
  }

  .reset-button {
    padding: 0 12px;
  }

  .public-chat-window {
    min-height: 560px;
    margin-top: 15px;
    padding: 25px 15px 15px;
    border-radius: 21px;
  }

  .public-chat-content {
    max-height: 390px;
  }

  .public-chat-welcome {
    padding-bottom: 30px;
  }

  .public-chat-empty-icon {
    width: 70px;
    height: 70px;
    margin-bottom: 14px;
    border-radius: 23px;
  }

  .public-chat-empty-icon :deep(svg) {
    width: 36px;
    height: 36px;
  }

  .public-chat-empty-title {
    font-size: 20px;
  }

  .public-chat-empty-description {
    margin-bottom: 20px;
    font-size: 12px;
    line-height: 1.5;
  }

  .quick-prompt-grid {
    gap: 9px;
  }

  .quick-prompt-card {
    min-height: 70px;
    gap: 8px;
    padding: 10px;
    border-radius: 15px;
    font-size: 12px;
  }

  .quick-prompt-icon {
    width: 34px;
    height: 34px;
  }

  .quick-prompt-icon :deep(svg) {
    width: 17px;
    height: 17px;
  }

  .quick-prompt-arrow {
    font-size: 18px;
  }

  .public-chat-composer {
    padding-top: 14px;
  }

  .composer-form {
    gap: 8px;
  }

  .composer-input-wrap {
    height: 54px;
    gap: 9px;
    padding: 0 12px;
  }

  .composer-input-icon {
    width: 18px;
  }

  .composer-input-wrap input {
    font-size: 12px;
  }

  .composer-send {
    height: 54px;
    min-width: 54px;
    padding: 0 15px;
    font-size: 13px;
  }
}
</style>

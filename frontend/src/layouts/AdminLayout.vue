<template>
  <div class="admin-shell">
    <header class="admin-topbar">
      <div class="admin-brand">
        <button
          type="button"
          class="admin-menu-toggle"
          :aria-label="isMobileNavOpen ? 'Tutup menu navigasi' : 'Buka menu navigasi'"
          :aria-expanded="isMobileNavOpen"
          aria-controls="admin-navigation"
          @click="isMobileNavOpen = !isMobileNavOpen"
        >
          <X v-if="isMobileNavOpen" class="w-5 h-5" />
          <Menu v-else class="w-5 h-5" />
        </button>
        <img
          src="https://upload.wikimedia.org/wikipedia/commons/2/28/Lambang_Badan_Pusat_Statistik_%28BPS%29_Indonesia.svg"
          alt="Logo BPS"
          class="admin-brand-logo"
        />
        <div class="admin-brand-copy">
          <div class="admin-brand-title">
            Sahabat Data
            <span class="admin-brand-tag">RAG3321 Admin</span>
          </div>
          <p class="admin-brand-subtitle">Pusat Kendali Pipeline Data BPS Kabupaten Demak</p>
        </div>
      </div>

      <div class="admin-topbar-right">
        <div
          v-if="dbConnected === true"
          class="admin-status-pill admin-db-pill is-connected"
          title="Basis data PostgreSQL terhubung aktif"
        >
          <span class="admin-status-dot"></span>
          <span class="admin-db-detail">{{ dbHost }} ({{ dbName }})</span>
          <span class="admin-db-compact">DB terhubung</span>
        </div>

        <div
          v-else-if="dbConnected === false"
          class="admin-status-pill admin-db-pill is-disconnected"
          :title="dbError ? `Koneksi Terputus: ${dbError}` : 'PostgreSQL tidak dapat dihubungi. Pastikan VPN FortiClient BPS aktif.'"
        >
          <span class="admin-status-dot"></span>
          <span class="admin-db-detail">{{ dbHost }} (Terputus / Cek VPN)</span>
          <span class="admin-db-compact">DB terputus</span>
        </div>

        <div v-else class="admin-status-pill admin-db-pill is-pending">
          <span class="admin-status-dot"></span>
          <span class="admin-db-compact">Memeriksa DB</span>
        </div>

        <span class="admin-status-pill admin-ai-pill">Gemini 3.5</span>
        <router-link to="/" class="admin-home-link">
          <span>Halaman Sahabat Data</span>
          <ExternalLink class="w-4 h-4" />
        </router-link>
      </div>
    </header>

    <div class="admin-workspace">
      <button
        v-if="isMobileNavOpen"
        type="button"
        class="admin-sidebar-overlay"
        aria-label="Tutup menu navigasi"
        @click="closeMobileNav"
      ></button>

      <aside class="admin-sidebar" :class="{ 'is-open': isMobileNavOpen }">
        <nav id="admin-navigation" class="admin-navigation" aria-label="Navigasi admin">
          <router-link
            to="/admin/ingestion"
            class="admin-nav-link"
            @click="closeMobileNav"
            :class="{ active: $route.path.includes('/admin/ingestion') }"
          >
            <DownloadCloud class="w-4 h-4" />
            <span>Ingestion &amp; Scraper Hub</span>
          </router-link>

          <router-link
            to="/admin/data"
            class="admin-nav-link"
            @click="closeMobileNav"
            :class="{ active: $route.path.includes('/admin/data') }"
          >
            <Database class="w-4 h-4" />
            <span>Data &amp; Table Explorer</span>
          </router-link>

          <router-link
            to="/admin/audit"
            class="flex items-center space-x-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition"
            :class="$route.path.includes('/admin/audit')
              ? 'bg-sky-50 text-sky-800 border border-sky-200 font-bold'
              : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'"
          >
            <ShieldAlert class="w-4 h-4 text-sky-600" />
            <span>Audit & Konsistensi</span>
          </router-link>

          <router-link
            to="/admin/vector"
            class="admin-nav-link"
            @click="closeMobileNav"
            :class="{ active: $route.path.includes('/admin/vector') }"
          >
            <Layers class="w-4 h-4" />
            <span>Vector Observability</span>
          </router-link>

          <router-link
            to="/admin/logs"
            class="admin-nav-link"
            @click="closeMobileNav"
            :class="{ active: $route.path.includes('/admin/logs') }"
          >
            <Activity class="w-4 h-4" />
            <span>System Logs &amp; Health</span>
          </router-link>
        </nav>

        <div class="admin-sidebar-footer">
          <div class="admin-user">
            <div class="admin-avatar">{{ (currentUser?.name || 'A').charAt(0).toUpperCase() }}</div>
            <div class="admin-user-copy">
              <strong>{{ currentUser?.name || 'Administrator' }}</strong>
              <small>{{ currentUser?.nip || 'Pegawai BPS' }}</small>
            </div>
            <button
              type="button"
              @click="handleLogout"
              class="admin-logout"
              title="Keluar"
              aria-label="Keluar"
            >
              <LogOut class="w-4 h-4" />
            </button>
          </div>

          <router-link
            to="/"
            target="_blank"
            class="admin-public-link"
            @click="closeMobileNav"
          >
            <span>Buka Portal Publik</span>
            <ExternalLink class="w-4 h-4" />
          </router-link>
        </div>
      </aside>

      <main id="main-content" tabindex="-1" class="admin-content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  DownloadCloud,
  Database,
  ShieldAlert,
  Layers,
  Activity,
  LogOut,
  ExternalLink,
  Menu,
  X
} from 'lucide-vue-next'
import { getCachedUser, checkAuthStatus, logoutAdmin, getSystemHealth } from '../lib/api'

const router = useRouter()
const currentUser = ref(getCachedUser())
const isMobileNavOpen = ref(false)

const dbConnected = ref(null)
const dbHost = ref('10.133.21.24')
const dbName = ref('bps_rag3321')
const dbError = ref('')

async function checkHealth() {
  try {
    const res = await getSystemHealth()
    dbConnected.value = res.database_connected
    if (res.database_host) dbHost.value = res.database_host
    if (res.database_name) dbName.value = res.database_name
    dbError.value = res.db_error || ''
  } catch (err) {
    dbConnected.value = false
    dbError.value = err.message
  }
}

onMounted(async () => {
  checkHealth()
  try {
    const res = await checkAuthStatus()
    if (res.authenticated) {
      currentUser.value = res.user
    }
  } catch {
    // Ignore error
  }
})

async function handleLogout() {
  await logoutAdmin()
  router.push('/admin/login')
}

function closeMobileNav() {
  isMobileNavOpen.value = false
}
</script>

<style scoped>
.admin-shell {
  --admin-topbar-height: 82px;
  min-height: 100vh;
  color: #20334f;
  background:
    radial-gradient(circle at 12% 15%, #e9f3ff 0, transparent 28%),
    linear-gradient(145deg, #f8fbff, #f3f6fc);
}

.admin-topbar {
  position: sticky;
  top: 0;
  z-index: 50;
  min-height: var(--admin-topbar-height);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 12px clamp(16px, 3vw, 40px);
  background: rgb(255 255 255 / 95%);
  border-bottom: 3px solid #ff9418;
  box-shadow: 0 4px 16px rgb(16 43 89 / 5%);
}

.admin-brand {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}

.admin-brand-logo {
  width: 50px;
  height: 46px;
  object-fit: contain;
  flex: none;
}

.admin-brand-copy {
  min-width: 0;
}

.admin-brand-title {
  color: #102b59;
  font-size: 21px;
  font-weight: 850;
  letter-spacing: -0.5px;
  line-height: 1.2;
  white-space: nowrap;
}

.admin-brand-tag {
  display: inline-block;
  margin-left: 6px;
  padding: 4px 9px;
  border-radius: 20px;
  background: #fff0d9;
  color: #9b4b00;
  font-size: 11px;
  font-weight: 750;
  vertical-align: 3px;
}

.admin-brand-subtitle {
  overflow: hidden;
  margin: 2px 0 0;
  color: #6f7d90;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-menu-toggle {
  display: none;
  width: 40px;
  height: 40px;
  place-items: center;
  flex: none;
  border: 1px solid #dce7f5;
  border-radius: 11px;
  background: #fff;
  color: #102b59;
}

.admin-topbar-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 9px;
  min-width: 0;
}

.admin-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 34px;
  padding: 6px 11px;
  border: 1px solid #dce7f5;
  border-radius: 30px;
  background: #f8fbff;
  color: #40546f;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.admin-db-pill.is-connected {
  border-color: #ccefe2;
  background: #effcf6;
  color: #087b56;
}

.admin-db-pill.is-disconnected {
  border-color: #f4cccc;
  background: #fff0f0;
  color: #a23030;
}

.admin-db-pill.is-pending {
  border-color: #dce3eb;
  background: #f4f6f8;
  color: #66768c;
}

.admin-status-dot {
  width: 8px;
  height: 8px;
  flex: none;
  border-radius: 50%;
  background: #20b981;
  box-shadow: 0 0 0 3px #d8f7e9;
}

.is-disconnected .admin-status-dot {
  background: #d64545;
  box-shadow: 0 0 0 3px #ffe1e1;
}

.is-pending .admin-status-dot {
  background: #8495a8;
  box-shadow: 0 0 0 3px #e9edf2;
}

.admin-db-detail {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px;
}

.admin-db-compact {
  display: none;
}

.admin-ai-pill {
  border-color: #d7e9f5;
  background: #f2f9fd;
  color: #12648f;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.admin-home-link,
.admin-public-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border: 1px solid #d6e2f1;
  border-radius: 12px;
  background: #f8fbff;
  color: #102b59;
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  transition: color 0.18s, border-color 0.18s, background-color 0.18s;
}

.admin-home-link {
  min-height: 40px;
  padding: 0 13px;
}

.admin-home-link:hover {
  border-color: #1676bd;
  color: #1676bd;
}

.admin-workspace {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  align-items: start;
  min-height: calc(100vh - var(--admin-topbar-height));
}

.admin-sidebar {
  position: sticky;
  top: var(--admin-topbar-height);
  z-index: 20;
  display: flex;
  height: calc(100vh - var(--admin-topbar-height));
  flex-direction: column;
  justify-content: space-between;
  padding: 18px 12px;
  border-right: 1px solid #dce7f5;
  background: rgb(255 255 255 / 91%);
}

.admin-navigation {
  display: grid;
  gap: 4px;
}

.admin-nav-link {
  display: flex;
  min-height: 46px;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border: 1px solid transparent;
  border-radius: 12px;
  color: #40546f;
  font-size: 13px;
  font-weight: 650;
  text-decoration: none;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s;
}

.admin-nav-link svg {
  flex: none;
  color: #1676bd;
}

.admin-nav-link:hover {
  background: #f1f7ff;
  color: #1676bd;
}

.admin-nav-link.active {
  border-color: #cce5fa;
  background: linear-gradient(100deg, #e8f4ff, #f3f9ff);
  color: #086da9;
  font-weight: 800;
}

.admin-sidebar-footer {
  display: grid;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid #edf2f8;
}

.admin-user {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px;
  border: 1px solid #dce7f5;
  border-radius: 13px;
  background: #fbfdff;
}

.admin-avatar {
  display: grid;
  width: 34px;
  height: 34px;
  flex: none;
  place-items: center;
  border-radius: 50%;
  background: #e6f1ff;
  color: #1674c1;
  font-size: 13px;
  font-weight: 800;
}

.admin-user-copy {
  display: grid;
  min-width: 0;
  flex: 1;
  gap: 2px;
}

.admin-user-copy strong,
.admin-user-copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-user-copy strong {
  color: #102b59;
  font-size: 12px;
}

.admin-user-copy small {
  color: #66768c;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
}

.admin-logout {
  display: grid;
  width: 34px;
  height: 34px;
  flex: none;
  place-items: center;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #66768c;
  cursor: pointer;
}

.admin-logout:hover {
  background: #fff0f0;
  color: #a23030;
}

.admin-public-link {
  min-height: 39px;
  padding: 0 10px;
  border-color: #f2d7b2;
  background: #fff8ed;
  color: #96500d;
  font-size: 12px;
}

.admin-public-link:hover {
  background: #fff0d9;
}

.admin-content {
  min-width: 0;
  padding: 28px clamp(16px, 3vw, 40px) 32px;
  overflow-x: clip;
}

.admin-sidebar-overlay {
  display: none;
}

@media (max-width: 820px) {
  .admin-workspace {
    display: block;
  }

  .admin-menu-toggle {
    display: grid;
  }

  .admin-brand-subtitle {
    display: none;
  }

  .admin-ai-pill,
  .admin-home-link {
    display: none;
  }

  .admin-sidebar {
    position: fixed;
    top: var(--admin-topbar-height);
    bottom: 0;
    left: 0;
    z-index: 40;
    width: 250px;
    height: auto;
    transform: translateX(-105%);
    transition: transform 0.22s ease;
    box-shadow: 12px 0 30px rgb(16 43 89 / 13%);
  }

  .admin-sidebar.is-open {
    transform: translateX(0);
  }

  .admin-sidebar-overlay {
    position: fixed;
    z-index: 30;
    inset: var(--admin-topbar-height) 0 0;
    display: block;
    border: 0;
    background: rgb(16 43 89 / 28%);
  }
}

@media (max-width: 639px) {
  .admin-shell {
    --admin-topbar-height: 72px;
  }

  .admin-topbar {
    gap: 10px;
    padding: 8px 16px;
  }

  .admin-brand {
    gap: 8px;
  }

  .admin-brand-logo {
    width: 40px;
    height: 38px;
  }

  .admin-brand-title {
    font-size: 17px;
  }

  .admin-brand-tag {
    display: none;
  }

  .admin-brand-subtitle {
    max-width: 190px;
    margin-top: 2px;
    font-size: 10px;
  }

  .admin-topbar-right {
    gap: 6px;
  }

  .admin-status-pill {
    min-height: 32px;
    padding: 5px 8px;
    font-size: 11px;
  }

  .admin-db-detail {
    display: none;
  }

  .admin-db-compact {
    display: inline;
  }

  .admin-content {
    padding: 16px 16px 32px;
  }
}

@media (max-width: 430px) {
  .admin-db-pill {
    display: none;
  }
}
</style>

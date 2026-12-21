<template>
  <div class="public-layout-shell min-h-screen flex flex-col text-slate-800">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-3 focus:text-slate-900 focus:shadow-lg"
    >
      Lewati ke konten utama
    </a>
    <!-- ========================================== -->
    <!-- PUBLIC PORTAL HEADER -->
    <!-- ========================================== -->
    <header class="public-topbar sticky top-0 z-30">
      <div class="public-topbar-inner max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 min-h-20 py-3 flex items-center justify-between gap-4">
        <!-- Logo & Branding -->
        <div class="public-brand flex items-center space-x-3">
          <img
            src="https://upload.wikimedia.org/wikipedia/commons/2/28/Lambang_Badan_Pusat_Statistik_%28BPS%29_Indonesia.svg"
            alt="Logo BPS"
            class="h-11 w-auto"
          />
          <div>
            <div class="flex items-center space-x-2">
              <span class="font-extrabold text-lg sm:text-xl text-slate-900 tracking-tight">Sahabat Data</span>
              <span class="public-brand-tag hidden sm:inline-flex whitespace-nowrap px-2.5 py-1 text-xs font-bold rounded-full bg-orange-100 text-orange-900 border border-orange-300">
                BPS Demak 3321
              </span>
            </div>
            <p class="public-brand-line text-xs text-slate-600 hidden sm:block">
              Layanan Informasi & Konsultasi Statistik Resmi Berbasis AI
            </p>
          </div>
        </div>

        <!-- Right Quick Actions -->
        <div class="flex items-center space-x-2 sm:space-x-3">
          <a
            href="https://demakkab.bps.go.id"
            target="_blank"
            rel="noopener noreferrer"
            class="hidden md:inline-flex items-center text-sm font-semibold text-slate-700 hover:text-sky-800 transition px-3 py-2 rounded-lg hover:bg-slate-100"
          >
            <span>Portal BPS Demak</span>
            <ExternalLink class="w-3.5 h-3.5 ml-1 text-slate-400" />
          </a>

          <div class="h-4 w-px bg-slate-200 hidden md:block"></div>

          <!-- Link to Admin Command Center -->
          <router-link
            to="/admin"
            class="inline-flex items-center space-x-1.5 px-3 py-2 text-sm font-semibold rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 border border-slate-300 transition"
          >
            <ShieldCheck class="w-3.5 h-3.5 text-sky-700" />
            <span>Admin / PST</span>
          </router-link>
        </div>
      </div>
    </header>

    <!-- MAIN VIEW AREA -->
    <main id="main-content" tabindex="-1" class="flex-1 flex flex-col">
      <router-view />
    </main>

    <!-- FOOTER -->
    <footer class="bg-white border-t border-slate-200 py-5 px-4 text-center text-xs text-slate-600">
      <p>
        © 2026 Badan Pusat Statistik Kabupaten Demak | Jl. Kyai Singkil No. 23 Demak | Telp: (0291) 685121
      </p>
    </footer>
  </div>
</template>

<script setup>
import { ExternalLink, ShieldCheck } from 'lucide-vue-next'
</script>

<style scoped>
.public-layout-shell {
  background:
    radial-gradient(circle at 12% 15%, #e9f3ff 0, transparent 28%),
    linear-gradient(145deg, #f8fbff, #f3f6fc);
}

.public-topbar {
  background: rgb(255 255 255 / 94%);
  border-bottom: 3px solid #ff9418;
  backdrop-filter: blur(12px);
  box-shadow: 0 4px 16px rgb(25 62 104 / 6%);
}

@media (max-width: 639px) {
  .public-topbar-inner {
    min-height: 4.75rem;
    padding: 0.625rem 1rem;
    gap: 0.5rem;
  }

  .public-brand {
    gap: 0.625rem;
    min-width: 0;
  }

  .public-brand img {
    height: 2.5rem;
  }

  .public-brand > div {
    min-width: 0;
  }
}
</style>

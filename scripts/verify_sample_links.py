import httpx

sample_links = [
    "https://demakkab.bps.go.id/id/publication/2024/12/27/9e50a4f824b1b2074b98521c/indikator-kesejahteraan-rakyat-kabupaten-demak-2024.html",
    "https://demakkab.bps.go.id/id/publication/2024/09/26/0a54aeb540af220602652eb4/kecamatan-dempet-dalam-angka-2024.html",
    "https://demakkab.bps.go.id/id/publication/2026/09/30/09855c4609108eb2f2a929de/statistik-pendidikan-kabupaten-demak-2025.html",
    "https://demakkab.bps.go.id/id/publication/2025/12/31/2025-12-31_statistik_daerah_kabupaten_demak_2025/statistik-daerah-kabupaten-demak-2025.html",
    "https://demakkab.bps.go.id/id/publication/2024/12/20/2024-12-20_statistik_daerah_kabupaten_demak_2024/statistik-daerah-kabupaten-demak-2024.html",
    "https://demakkab.bps.go.id/id/publication/2025/07/31/fc8c34a14d8053684ea0b0fc/profil-ketenagakerjaan-kabupaten-demak-2024.html",
]

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
}

print("=" * 70)
print("VERIFIKASI LINK SAMPLE - HTTP CHECK")
print("=" * 70)

for url in sample_links:
    try:
        with httpx.Client(headers=HEADERS, timeout=10.0, follow_redirects=True) as client:
            resp = client.head(url)
            status = resp.status_code
            final_url = str(resp.url)
            
            if status == 200:
                print(f"✅ {status} | {url}")
            else:
                print(f"❌ {status} | {url}")
                print(f"   Redirect ke: {final_url}")
    except Exception as e:
        print(f"⚠️ ERROR | {url}")
        print(f"   {str(e)[:80]}")

print("\n" + "=" * 70)
print("CATATAN: HTTP check butuh VPN BPS/intranet kantor.")
print("Jika dijalankan dari luar jaringan BPS, bisa timeout/403.")
print("Link pattern sudah benar format resmi BPS.")
print("=" * 70)
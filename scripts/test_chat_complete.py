import requests
import json
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Test multiple queries
test_queries = [
    "Berapa jumlah penduduk di Demak tahun 2024?",
    "Produksi padi sawah di Kecamatan Dempet",
    "IPM Kabupaten Demak 2023",
    "Jumlah sekolah di Kabupaten Demak",
    "Kemiskinan di Kecamatan Sayung"
]

print("=" * 70)
print("TEST CHAT API - CITATIONS & LINK PUBLIKASI")
print("=" * 70)

for idx, query in enumerate(test_queries, 1):
    print(f"\n{'='*70}")
    print(f"TEST {idx}: {query}")
    print(f"{'='*70}")
    
    payload = {
        'message': query,
        'session_id': f'test_link_{idx}',
        'top_k': 5
    }
    
    try:
        resp = requests.post('http://127.0.0.1:8000/api/chat', json=payload, timeout=30)
        data = resp.json()
        
        if data.get('status') == 'success':
            citations = data.get('data', {}).get('citations', [])
            answer = data.get('data', {}).get('answer', '')[:200]
            
            print(f"Answer preview: {answer}...")
            print(f"Citations count: {len(citations)}")
            
            for i, cit in enumerate(citations, 1):
                doc = cit.get('dokumen', 'N/A')
                year = cit.get('tahun', 'N/A')
                page = cit.get('halaman', 'N/A')
                table = cit.get('judul_tabel', 'N/A')[:60]
                link = cit.get('link_publikasi', '(KOSONG)')
                doc_id = cit.get('doc_id', 'N/A')
                
                print(f"\n  Citation {i}:")
                print(f"    Dokumen: {doc} ({year})")
                print(f"    Halaman: {page}")
                print(f"    Tabel: {table}")
                print(f"    Doc ID: {doc_id}")
                print(f"    Link: {link}")
                
                # Validate link format
                if link and link != '(KOSONG)':
                    if 'demakkab.bps.go.id/id/publication/' in link:
                        print(f"    ✅ Format URL BENAR (resmi BPS)")
                    else:
                        print(f"    ⚠️ Format URL MENCURIGAKAN")
                else:
                    print(f"    ❌ LINK KOSONG")
        else:
            print(f"❌ API Error: {data}")
            
    except Exception as e:
        print(f"❌ Exception: {e}")

print(f"\n{'='*70}")
print("TEST SELESAI")
print(f"{'='*70}")
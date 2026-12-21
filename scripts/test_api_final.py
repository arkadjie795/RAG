import requests
import json
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

test_cases = [
    "Jumlah sekolah di Kabupaten Demak",
    "Berapa jumlah penduduk di Demak tahun 2024?",
    "Produksi padi sawah di Kecamatan Dempet",
]

for query in test_cases:
    print(f"\n{'='*70}")
    print(f"QUERY: {query}")
    print(f"{'='*70}")
    
    payload = {'message': query, 'session_id': f'test_{hash(query)}', 'top_k': 5}
    
    try:
        r = requests.post('http://127.0.0.1:8000/api/chat', json=payload, timeout=30)
        data = r.json()
        
        if data.get('status') == 'success':
            citations = data.get('data', {}).get('citations', [])
            answer = data.get('data', {}).get('answer', '')[:150]
            
            print(f"Answer: {answer}...")
            print(f"Citations: {len(citations)}")
            
            all_have_links = True
            for i, cit in enumerate(citations, 1):
                link = cit.get('link_publikasi', '(KOSONG)')
                has_link = link and link != '(KOSONG)'
                if not has_link:
                    all_have_links = False
                status = "✅" if has_link else "❌"
                print(f"  {i}. {status} {cit.get('dokumen')} | {link[:80] if has_link else 'KOSONG'}")
            
            if all_have_links:
                print("  🎉 SEMUA CITATION PUNYA LINK!")
            else:
                print("  ⚠️ ADA YANG KOSONG")
        else:
            print(f"Error: {data}")
            
    except Exception as e:
        print(f"Exception: {e}")

print(f"\n{'='*70}")
print("TEST API SELESAI")
print(f"{'='*70}")
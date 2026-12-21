import sys
sys.path.insert(0, '.')

from chatbot.rag_feeder import RAGFeeder
from chatbot.config import bot_config

print("=" * 70)
print("TEST RAGFeeder - LANGSUNG TANPA LLM")
print("=" * 70)

# Initialize
feeder = RAGFeeder()

test_queries = [
    "Berapa jumlah penduduk di Demak tahun 2024?",
    "Produksi padi sawah di Kecamatan Dempet",
    "IPM Kabupaten Demak 2023",
    "Jumlah sekolah di Kabupaten Demak",
]

for idx, query in enumerate(test_queries, 1):
    print(f"\n{'='*70}")
    print(f"TEST {idx}: {query}")
    print(f"{'='*70}")
    
    try:
        result = feeder.feed_context(query, top_k=5)
        
        print(f"Context length: {len(result.get('context', ''))}")
        print(f"Citations count: {len(result.get('citations', []))}")
        
        for i, cit in enumerate(result.get('citations', []), 1):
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
                    print(f"    ⚠️ Format URL MENCURIGAKAN: {link[:80]}")
            else:
                print(f"    ❌ LINK KOSONG")
                
    except Exception as e:
        print(f"❌ Exception: {e}")
        import traceback
        traceback.print_exc()

print(f"\n{'='*70}")
print("TEST RAGFeeder SELESAI")
print(f"{'='*70}")
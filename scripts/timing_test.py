#!/usr/bin/env python3
"""
Timing Test Script untuk Chatbot RAG BPS Demak
Jalankan: python scripts/timing_test.py
"""

import requests
import json
import sys
import time

API_URL = "http://127.0.0.1:8000/api/chat"

TEST_QUERIES = [
    "Berapa jumlah penduduk di Demak tahun 2024?",
    "Produksi padi sawah di Kecamatan Dempet 2024",
    "IPM Kabupaten Demak 2023",
    "Jumlah sekolah di Kabupaten Demak",
    "Kemiskinan di Kecamatan Sayung 2024",
    "PDRB Kabupaten Demak 2022-2025",
]

def test_query(query: str, session_id: str, top_k: int = 5):
    payload = {
        "message": query,
        "session_id": session_id,
        "top_k": top_k
    }
    
    start = time.perf_counter()
    try:
        resp = requests.post(API_URL, json=payload, timeout=120)
        elapsed = time.perf_counter() - start
        data = resp.json()
        
        if data.get("status") == "success":
            timing = data.get("data", {}).get("timing", {})
            citations = len(data.get("data", {}).get("citations", []))
            
            print(f"\n{'='*70}")
            print(f"QUERY: {query}")
            print(f"{'='*70}")
            print(f"Total HTTP time:     {elapsed:.3f}s")
            print(f"  feed_context:      {timing.get('feed_context_total', 0):.3f}s")
            print(f"    retrieve:        {timing.get('retrieve', 0):.3f}s")
            print(f"    link_lookup_id:  {timing.get('link_lookup_id', 0):.3f}s")
            print(f"    link_lookup_title:{timing.get('link_lookup_title', 0):.3f}s")
            print(f"    format_context:  {timing.get('format_context', 0):.3f}s")
            print(f"  llm_generate:      {timing.get('llm_generate', 0):.3f}s")
            print(f"Citations: {citations}")
            
            # Identify bottleneck
            retrieve = timing.get('retrieve', 0)
            llm = timing.get('llm_generate', 0)
            if retrieve > llm:
                print("[BOTTLENECK] Database/Vector Search (" + f"{retrieve:.3f}" + "s)")
            elif llm > retrieve:
                print("[BOTTLENECK] LLM API (" + f"{llm:.3f}" + "s)")
            else:
                print("[BALANCED]")
                
            return elapsed, timing
        else:
            print(f"❌ Error: {data}")
            return None, None
            
    except Exception as e:
        elapsed = time.perf_counter() - start
        print(f"❌ Exception after {elapsed:.3f}s: {e}")
        return None, None

def main():
    print("=" * 70)
    print("CHATBOT TIMING TEST")
    print(f"API: {API_URL}")
    print(f"Test queries: {len(TEST_QUERIES)}")
    print("=" * 70)
    
    # Warmup
    print("\n[WARMUP]")
    test_query("Test warmup query", "warmup", top_k=3)
    
    # Actual tests
    results = []
    for i, query in enumerate(TEST_QUERIES, 1):
        print(f"\n[{i}/{len(TEST_QUERIES)}] Testing...")
        elapsed, timing = test_query(query, f"timing_test_{i}", top_k=5)
        if elapsed:
            results.append((query, elapsed, timing))
    
    # Summary
    print(f"\n{'='*70}")
    print("RINGKASAN")
    print(f"{'='*70}")
    
    if results:
        avg_http = sum(r[1] for r in results) / len(results)
        avg_retrieve = sum(r[2].get('retrieve', 0) for r in results) / len(results)
        avg_llm = sum(r[2].get('llm_generate', 0) for r in results) / len(results)
        avg_feed = sum(r[2].get('feed_context_total', 0) for r in results) / len(results)
        
        print(f"Rata-rata HTTP total:      {avg_http:.3f}s")
        print(f"Rata-rata feed_context:    {avg_feed:.3f}s")
        print(f"  └─ retrieve (DB):          {avg_retrieve:.3f}s")
        print(f"  └─ llm_generate (AI):      {avg_llm:.3f}s")
        
        print(f"\n📊 REKOMENDASI:")
        if avg_retrieve > 2.0:
            print(f"  - Database/Vector Search LAMBAT ({avg_retrieve:.3f}s)")
            print(f"    → Kurangi top_k, optimasi HNSW index, cek ef_search")
        if avg_llm > 4.0:
            print(f"  - LLM API LAMBAT ({avg_llm:.3f}s)")
            print(f"    → Gunakan streaming, model flash, kurangi context")
        if avg_retrieve < 1.0 and avg_llm < 3.0:
            print(f"  ✅ Performa BAIK!")

if __name__ == "__main__":
    main()
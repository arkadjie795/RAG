from chatbot.bot import BPSChatbot
import json

bot = BPSChatbot()

# Test vague queries that should route to conversational
test_queries = [
    "Pertanyaan statistik di sini",
    "Data di sini",
    "Info ini",
    "Bisa kasih data",
    "Minta data",
]

print("=" * 60)
print("TEST VAGUE QUERIES (should be conversational)")
print("=" * 60)

for q in test_queries:
    r = bot.ask(q, session_id=f'test_vague_{hash(q)}', top_k=3)
    print(f"\nQuery: {q}")
    print(f"  Type: {r.get('type')}")
    print(f"  Mode: {r.get('mode')}")
    print(f"  Time: {r.get('timing', {}).get('feed_context_total', 0):.3f}s")

print("\n" + "=" * 60)
print("TEST SPECIFIC QUERIES (should be rag_data)")
print("=" * 60)

specific_queries = [
    "Data jumlah penduduk Kabupaten Demak 2024",
    "Produksi padi Kecamatan Dempet 2024",
]

for q in specific_queries:
    r = bot.ask(q, session_id=f'test_spec_{hash(q)}', top_k=3)
    print(f"\nQuery: {q}")
    print(f"  Type: {r.get('type')}")
    print(f"  Mode: {r.get('mode')}")
    print(f"  Time: {r.get('timing', {}).get('feed_context_total', 0):.3f}s")
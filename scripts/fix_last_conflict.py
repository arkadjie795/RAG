with open('chatbot/rag_feeder.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the remaining conflict
old = """<<<<<<< Updated upstream
            "timings": {
                "search_ms": round(search_ms, 2),
                "enrich_ms": round(enrich_ms, 2),
                "total_ms": round(total_ms, 2),
            },
=======
            "timing": {
                "retrieve": t_retrieve,
                "link_lookup": t_link_lookup,
                "format_context": t_format
            },
>>>>>>> Stashed changes"""

new = """            "timings": {
                "search_ms": round(search_ms, 2),
                "enrich_ms": round(enrich_ms, 2),
                "total_ms": round(total_ms, 2),
            },"""

content = content.replace(old, new)

with open('chatbot/rag_feeder.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Conflict resolved')
with open('chatbot/rag_feeder.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace conflict 1
old1 = """<<<<<<< Updated upstream
        enrich_ms = (time.perf_counter() - t_enrich_start) * 1000.0
        total_ms = (time.perf_counter() - t_start) * 1000.0
        logger.info(
            f"[RAGFeeder] timings total={total_ms:.1f}ms search={search_ms:.1f}ms "
            f"enrich={enrich_ms:.1f}ms chunks={len(enriched_blocks)}"
        )
=======
        t_format = time.perf_counter() - t0
        logger.info(f"[TIMING] Format context: {t_format:.3f}s")
        logger.info(f"[RAGFeeder] Feeding {len(enriched_blocks)} chunks to AI Chatbot for query: '{query}'")
>>>>>>> Stashed changes"""

new1 = """        enrich_ms = (time.perf_counter() - t_enrich_start) * 1000.0
        total_ms = (time.perf_counter() - t_start) * 1000.0
        logger.info(
            f"[RAGFeeder] timings total={total_ms:.1f}ms search={search_ms:.1f}ms "
            f"enrich={enrich_ms:.1f}ms chunks={len(enriched_blocks)}"
        )"""

# Replace conflict 2
old2 = """<<<<<<< Updated upstream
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

new2 = """            "timings": {
                "search_ms": round(search_ms, 2),
                "enrich_ms": round(enrich_ms, 2),
                "total_ms": round(total_ms, 2),
            },"""

content = content.replace(old1, new1)
content = content.replace(old2, new2)

with open('chatbot/rag_feeder.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Conflicts resolved in rag_feeder.py')
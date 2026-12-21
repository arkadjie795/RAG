import requests
import json

payload = {
    'message': 'Berapa jumlah penduduk Kabupaten Demak tahun 2024?',
    'session_id': 'test_groq_real',
    'top_k': 3
}

r = requests.post('http://127.0.0.1:8000/api/chat', json=payload, timeout=60)
data = r.json()

print('Status:', data.get('status'))
d = data.get('data', {})
print('Timing:', json.dumps(d.get('timing', {}), indent=2))
print('Citations:', len(d.get('citations', [])))

for i, c in enumerate(d.get('citations', [])):
    link = c.get('link_publikasi', '')
    print(f'  {i+1}. {c.get("dokumen")} | {link[:80]}')

print()
print('Answer:')
print(d.get('answer', '')[:800])
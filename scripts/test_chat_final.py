import requests
import json
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

payload = {
    'message': 'Berapa jumlah penduduk di Demak tahun 2024?',
    'session_id': 'test_link_123',
    'top_k': 3
}

resp = requests.post('http://127.0.0.1:8000/api/chat', json=payload, timeout=30)
data = resp.json()

# Response uses 'status' not 'success'
if data.get('status') == 'success':
    citations = data.get('data', {}).get('citations', [])
    print('Jumlah citations: ' + str(len(citations)))
    for i, cit in enumerate(citations, 1):
        link = cit.get('link_publikasi', '(kosong)')
        print(str(i) + '. ' + str(cit.get('dokumen')) + ' | link: ' + link[:100])
else:
    print('Error response')
    print('Body:', resp.text[:500])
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

try:
    resp = requests.post('http://127.0.0.1:8000/api/chat', json=payload, timeout=30)
    print('Status: ' + str(resp.status_code))
    print('Body: ' + resp.text[:3000])
except Exception as e:
    print('Error: ' + repr(e).encode('ascii', errors='replace').decode('ascii'))

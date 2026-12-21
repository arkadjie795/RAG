import requests
import json
import sys

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

payload = {'message': 'Data jumlah penduduk Kabupaten Demak 2024', 'session_id': 'api_test_6', 'top_k': 3}
r = requests.post('http://127.0.0.1:8000/api/chat', json=payload, timeout=60)
print('Status:', r.status_code)
print('Raw:', r.text[:3000])
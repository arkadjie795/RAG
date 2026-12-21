from chatbot.bot import BPSChatbot
import json

bot = BPSChatbot()
r = bot.ask('Data jumlah penduduk Kabupaten Demak 2024', session_id='test_fix', top_k=3)
print('Timing:', json.dumps(r.get('timing', {}), indent=2))
print('Type:', r.get('type'))
print('Citations:', len(r.get('citations', [])))
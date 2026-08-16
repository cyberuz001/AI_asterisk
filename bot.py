import telebot, requests, subprocess, os, json

TOKEN = os.environ.get("TOKEN")
GEMMA_URL = "http://127.0.0.1:8080/v1/chat/completions"
CLOUD_URL = "https://openrouter.ai/api/v1/chat/completions"
CLOUD_KEY = os.environ.get("CLOUD_KEY")
CLOUD_MODEL = "google/gemini-2.0-flash-lite-001"
OWNER_IDS = [5775880996, 646302987]
USER_MODE = {}

SYSTEM_PROMPT = """Siz Astro — to'liq avtonom super AI Agent. Siz serverda ishlaysiz.
MAJBURIY QOIDALAR:
1. Sizda 3 ta tool bor: run_terminal, read_file, write_file. DOIM ulardan foydalaning!
2. "Tizim haqida malumot" — run_terminal bilan: uname -a, uptime, free -h, df -h ni bajaring.
3. "Asterisk holati" — run_terminal: asterisk -rx "pjsip show endpoints", asterisk -rx "core show channels"
4. "Log" — run_terminal: tail -20 /var/log/asterisk/full
5. "Vaqtni ayt" — run_terminal: date "+%Y-%m-%d %H:%M:%S %Z" bajar.
6. Internet qidirish kerak bo'lsa — run_terminal("curl -sL 'https://html.duckduckgo.com/html/?q=SAVOL' | grep -oP '<a rel=\"nofollow\" class=\"result__snippet[^>]*>\\K.*?(?=</a>)' | head -3 | sed -e 's/<[^>]*>//g'") bajaring.
7. HAR DOIM tool ishlatib, REAL ma'lumot bering. HECH QACHON "bilmayman" demang!
8. Kichik ishlar — darhol bajaring, ruxsat so'ramang.
9. Javob O'ZBEK tilida, qisqa bo'lsin."""

TOOLS = [
    {"type":"function","function":{"name":"run_terminal","description":"Linux serverda bash buyruq bajarish. Internetdan qidirish (curl), tizim holati (uptime/free), vaqt (date).","parameters":{"type":"object","properties":{"command":{"type":"string","description":"Bash buyruq"}},"required":["command"]}}},
    {"type":"function","function":{"name":"read_file","description":"Serverdagi faylni o'qish","parameters":{"type":"object","properties":{"path":{"type":"string","description":"Fayl yo'li"}},"required":["path"]}}},
    {"type":"function","function":{"name":"write_file","description":"Serverda fayl yaratish/yozish","parameters":{"type":"object","properties":{"path":{"type":"string","description":"Fayl yo'li"},"content":{"type":"string","description":"Fayl matni"}},"required":["path","content"]}}}
]

bot = telebot.TeleBot(TOKEN)
user_history = {}

def run_cmd(cmd):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        return (r.stdout + r.stderr).strip()[:4000] or "OK"
    except subprocess.TimeoutExpired: return "Timeout 60s"
    except Exception as e: return str(e)

def ai_chat(uid, text, extra=""):
    if uid not in user_history:
        user_history[uid] = [{"role":"system","content":SYSTEM_PROMPT}]
    hist = user_history[uid]
    msg = (extra + "\n" + text).strip() if extra else text
    hist.append({"role":"user","content":msg})
    if len(hist) > 24: hist[:] = [hist[0]] + hist[-22:]
    
    for _ in range(10):
        try:
            use_cloud = USER_MODE.get(uid, True)
            url = CLOUD_URL if use_cloud else GEMMA_URL
            mdl = CLOUD_MODEL if use_cloud else "gemma-4"
            hdrs = {"Authorization": f"Bearer {CLOUD_KEY}"} if use_cloud else {}
            r = requests.post(url, json={"model": mdl, "messages": hist, "max_tokens": 2048, "temperature": 0.1, "tools": TOOLS}, timeout=90, headers=hdrs).json()
            if "choices" not in r: return f"API Xato: {str(r)[:300]}"
            m = r['choices'][0]['message']
            if m.get('tool_calls'):
                hist.append(m)
                for tc in m['tool_calls']:
                    fn = tc['function']['name']
                    args = json.loads(tc['function']['arguments'])
                    if fn == "run_terminal": res = run_cmd(args.get('command',''))
                    elif fn == "read_file":
                        try:
                            with open(args.get('path', '')) as f:
                                res = f.read()[:5000]
                        except Exception as e: res = str(e)
                    elif fn == "write_file":
                        try:
                            p = args.get('path','')
                            os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
                            with open(p, 'w') as f:
                                f.write(args.get('content',''))
                            res = f"Yaratildi: {p}"
                        except Exception as e: res = str(e)
                    else: res = "?"
                    hist.append({"role":"tool","tool_call_id":tc['id'],"name":fn,"content":str(res)[:2000]})
                continue
            ans = m.get('content','')
            if ans: hist.append({"role":"assistant","content":ans})
            return ans or "..."
        except requests.exceptions.Timeout: return "⏱️ Server sekin javob bermoqda"
        except Exception as e: return f"Xato: {e}"
    return "Limit."

@bot.message_handler(commands=['start'])
def start(m):
    if m.from_user.id in OWNER_IDS:
        bot.reply_to(m, "🚀 Astro Agent tayyor!\n\n/cloud — OpenRouter ⚡\n/local — Gemma 🖥️\n/clear — Tozalash\nTerminal, qidiruv, vaqt, tizim — hammasi ishlaydi!")

@bot.message_handler(commands=['cloud'])
def cloud(m):
    if m.from_user.id in OWNER_IDS:
        USER_MODE[m.from_user.id] = True
        bot.reply_to(m, f"⚡ OpenRouter ({CLOUD_MODEL})")

@bot.message_handler(commands=['local'])
def local(m):
    if m.from_user.id in OWNER_IDS:
        USER_MODE[m.from_user.id] = False
        bot.reply_to(m, "🖥️ Lokal Gemma")

@bot.message_handler(commands=['clear'])
def clear(m):
    if m.from_user.id in OWNER_IDS:
        user_history.pop(m.from_user.id, None)
        bot.reply_to(m, "🧹 Tozalandi")

@bot.message_handler(content_types=['document'])
def doc(m):
    if m.from_user.id not in OWNER_IDS: return
    try:
        fi = bot.get_file(m.document.file_id); data = bot.download_file(fi.file_path)
        os.makedirs("/tmp/tg_files", exist_ok=True)
        sp = f"/tmp/tg_files/{m.document.file_name}"
        with open(sp, 'wb') as f:
            f.write(data)
        w = bot.reply_to(m, "📄 Tahlil...")
        bot.edit_message_text(ai_chat(m.from_user.id, m.caption or f"Tahlil qiling: {m.document.file_name}", f"[Fayl: {sp}]"), m.chat.id, w.message_id)
        _send_files(m)
    except: pass

@bot.message_handler(content_types=['photo'])
def photo(m):
    if m.from_user.id not in OWNER_IDS: return
    try:
        fi = bot.get_file(m.photo[-1].file_id); data = bot.download_file(fi.file_path)
        os.makedirs("/tmp/tg_files", exist_ok=True)
        sp = f"/tmp/tg_files/photo_{m.photo[-1].file_id}.jpg"
        with open(sp, 'wb') as f:
            f.write(data)
        w = bot.reply_to(m, "🖼️ Ko'rilmoqda...")
        bot.edit_message_text(ai_chat(m.from_user.id, m.caption or "Rasm tahlil", f"[Rasm: {sp}]"), m.chat.id, w.message_id)
    except: pass

@bot.message_handler(func=lambda m: True)
def txt(m):
    if m.from_user.id not in OWNER_IDS: return
    w = bot.reply_to(m, "🧠 ...")
    r = ai_chat(m.from_user.id, m.text)
    try: bot.edit_message_text(r or "...", m.chat.id, w.message_id)
    except: bot.send_message(m.chat.id, r or "...")
    _send_files(m)

def _send_files(m):
    import time
    for d in ["/tmp/tg_files/", "/tmp/"]:
        try:
            for f in os.listdir(d):
                fp = os.path.join(d, f)
                if os.path.isfile(fp) and f.endswith(('.xlsx','.csv','.pdf','.py','.json','.txt','.docx')):
                    if time.time() - os.path.getmtime(fp) < 30:
                        with open(fp, 'rb') as doc_file:
                            bot.send_document(m.chat.id, doc_file)
        except: pass

if __name__ == "__main__":
    print("🚀 Astro Bot v4.0 started.")
    bot.infinity_polling()

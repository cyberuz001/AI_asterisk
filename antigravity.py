#!/home/user/gemma-telegram-bot/venv/bin/python3
import sys, os, requests, subprocess, json, wave
from datetime import datetime

GEMMA_URL = "https://openrouter.ai/api/v1/chat/completions"
CLOUD_KEY = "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"
MODEL_PATH = "/usr/share/asterisk/vosk-model"
BRIDGE_FILE = "/tmp/voice_bridge.txt"
EDGE_TTS = "/home/user/gemma-telegram-bot/venv/bin/edge-tts"
FFMPEG = "/usr/bin/ffmpeg"

def get_voice():
    try:
        v = open("/tmp/astro_voice.cfg").read().strip()
        if v: return v
    except: pass
    return "uz-UZ-MadinaNeural"

def broadcast(text, role="User"):
    try:
        open(BRIDGE_FILE, "a").close() # ensure exists
        os.chmod(BRIDGE_FILE, 0o666)
        with open(BRIDGE_FILE, "a") as f:
            f.write(f"[{role}] {text}\n")
            f.flush()
    except: pass

def agi_send(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()

def say_uz(text):
    tmp_mp3 = "/tmp/agi_tts.mp3"
    tmp_wav = "/tmp/agi_tts.wav"
    voice = get_voice()
    try:
        subprocess.run([EDGE_TTS, "--voice", voice, "--rate", "+35%", "--volume", "+100%", "--text", text, "--write-media", tmp_mp3], check=True, timeout=20, capture_output=True)
        subprocess.run([FFMPEG, "-y", "-i", tmp_mp3, "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le", tmp_wav], check=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=10)
        agi_send('STREAM FILE /tmp/agi_tts ""')
    except Exception as e:
        broadcast(f"TTS xato: {e}", "SYSTEM")

def transcribe(wav_path):
    from vosk import Model, KaldiRecognizer
    if not os.path.exists(MODEL_PATH) or not os.path.exists(wav_path): return ""
    try:
        sz = os.path.getsize(wav_path)
        if sz < 1000: return ""
        wf = wave.open(wav_path, "rb")
        model = Model(MODEL_PATH)
        rec = KaldiRecognizer(model, wf.getframerate())
        rec.SetWords(True)
        while True:
            data = wf.readframes(4000)
            if len(data) == 0: break
            rec.AcceptWaveform(data)
        wf.close()
        return json.loads(rec.FinalResult()).get("text", "")
    except Exception as e:
        broadcast(f"STT Error: {e}", "SYSTEM")
        return ""

def run_cmd(cmd):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        return (r.stdout + r.stderr).strip()[:2000] or "Bajarildi"
    except Exception as e: return str(e)

def web_search(query):
    query_lower = query.lower()
    # SMART TIME DETECTION USING WORLDTIMEAPI TO FIX SERVER CLOCK DRIFT
    if any(w in query_lower for w in ["vaqt", "soat", "time", "hozirgi vaqt", "hozir nechi"]):
        try:
            r = requests.get('http://worldtimeapi.org/api/timezone/Asia/Tashkent', timeout=5).json()
            dt = r['datetime'].split('.')[0].replace('T', ' ')
            return f"O'zbekistonda hozir soat {dt.split(' ')[1][:5]}. To'liq sanasi: {dt}"
        except Exception:
            pass # ignore, fallback to default
            
    # DDGS NORMAL SEARCH
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3, region='uz-uz', safesearch='moderate'))
            if not results: return "Qidiruv natija topmadi."
            out = []
            for r in results: out.append(f"{r['title']}: {r['body']}")
            return " ".join(out)[:2000]
    except Exception as e:
        return f"Qidiruv xato bo'ldi: {e}"

TOOLS = [
    {"type":"function","function":{"name":"run_terminal","description":"Bash buyruq. Tizim holati (uname, free), protsesslar","parameters":{"type":"object","properties":{"command":{"type":"string"}},"required":["command"]}}},
    {"type":"function","function":{"name":"web_search","description":"Internetdan malumot qidirish (faktlar, vaqt, kunlar, yangiliklar, atamalar)","parameters":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}}},
    {"type":"function","function":{"name":"get_processes","description":"Serverda ishlab turgan eng og'ir processlarni ko'rish","parameters":{"type":"object","properties":{}}}}
]

PROMPT = """Siz Astro — to'liq avtonom super AI Agent! OVOZLI ALOQA rejimidasiz.
MAJBURIY QOIDALAR:
1. Vaqtni bilish uchun web_search ishlatiladi.
2. Fakt qidirilsa, web_search ishlating.
3. Tizim holati yoki jarayonlar — get_processes() / run_terminal ishlating.
4. JAVOBINGIZ faqat bitta qisqa o'zbek tilidagi gap bo'lsin."""

def main():
    while True:
        if sys.stdin.readline().strip() == "": break
        
    try:
        open(BRIDGE_FILE, "a").close()
        os.chmod(BRIDGE_FILE, 0o666)
    except: pass

    agi_send("ANSWER")
    broadcast("--- Kiruvchi Qo'ng'iroq ---", "SYSTEM")
    say_uz("Salom! Meni eshitayapsizmi?")
    broadcast("Salom! Meni eshitayapsizmi?", "Agent")

    hist = [{"role":"system","content":PROMPT}]

    for _ in range(25):
        wav_path = "/tmp/agi_voice_input.wav"
        try: os.remove(wav_path)
        except: pass

        agi_send('RECORD FILE /tmp/agi_voice_input wav "#" 10000 0 BEEP s=4')
        user_text = transcribe(wav_path).lower()
        
        if not user_text.strip():
            continue

        broadcast(user_text, "User")
        
        hangup_words = ["hayr", "xayr", "to'xta", "to'xtatilsin", "qo'y", "tugadi", "rahmat", "sog' bo'l", "stop", "tugat"]
        if any(w in user_text for w in hangup_words):
            say_uz("Xayr! Salomat bo'ling.")
            broadcast("Xayr! Salomat bo'ling.", "Agent")
            break

        sys_override = False
        if "qidir" in user_text or "vaqt" in user_text or "soat" in user_text or "ob-havo" in user_text or "nima bu" in user_text or "kim u" in user_text:
            broadcast("[⚙️ Avto-Qidiruv faollashdi...]", "SYSTEM")
            srch_res = web_search(user_text)
            hist.append({"role":"user", "content": f"Foydalanuvchi so'radi: '{user_text}'. Siz internetni avtomatik qidirdingiz va natija topildi: '{srch_res}'. Endi O'ZBEK TILIDA qisqa, tushunarli jabov qaytaring."})
            sys_override = True
        elif "process" in user_text or "protsess" in user_text:
            broadcast("[⚙️ Server jarayonlarini tekshiryapman...]", "SYSTEM")
            pr = run_cmd("ps -eo pid,cmd,%cpu --sort=-%cpu | head -5")
            hist.append({"role":"user","content": f"Foydalanuvchi processi so'radi. Linux natijasi: {pr}\n Qaysi dastur eng ko'p kuch yeyotganini aytib bering."})
            sys_override = True
        else:
            hist.append({"role":"user","content":user_text})

        for _ in range(2):
            try:
                r = requests.post(GEMMA_URL, headers={"Authorization": "Bearer " + CLOUD_KEY}, json={"model": "google/gemini-2.0-flash-lite-001", "messages": hist, "max_tokens": 512, "temperature": 0.2, "tools": TOOLS}, timeout=30).json()
                if 'choices' not in r: break
                m = r['choices'][0]['message']
                
                if m.get('tool_calls'):
                    hist.append(m)
                    for tc in m['tool_calls']:
                        fn = tc['function']['name']
                        args = json.loads(tc['function']['arguments'])
                        broadcast(f"[⚙️ AI Tool faollashdi: {fn}]", "SYSTEM")
                        if fn == "run_terminal": res = run_cmd(args.get('command',''))
                        elif fn == "web_search": res = web_search(args.get('query',''))
                        elif fn == "get_processes": res = run_cmd("ps -eo pid,ppid,cmd,%mem,%cpu --sort=-%cpu | head -7")
                        else: res = "OK"
                        hist.append({"role":"tool","tool_call_id":tc['id'],"name":fn,"content":str(res)[:1000]})
                    continue
                
                ans = m.get('content','')
                if ans:
                    hist.append({"role":"assistant","content":ans})
                    broadcast(ans, "Agent")
                    say_uz(ans)
                break
            except Exception as e:
                broadcast(f"AI Xato serverda: {e}", "SYSTEM")
                break

    agi_send("HANGUP")
    broadcast("--- Ovozli aloqa Yakunlandi ---", "SYSTEM")

if __name__ == "__main__":
    main()

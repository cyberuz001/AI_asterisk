#!/home/user/gemma-telegram-bot/venv/bin/python3
import subprocess, json, sys, os, threading, time
from datetime import datetime
import requests

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich.spinner import Spinner
    from rich.live import Live
    from rich.prompt import Prompt
    from rich.align import Align
    from rich.box import ROUNDED, MINIMAL, Heavy
    from rich.text import Text
    from rich.table import Table
except ImportError:
    print("Xato: 'rich' o'rnatilmagan! (pip install rich)")
    sys.exit(1)

console = Console()

LOCAL_URL = "http://127.0.0.1:8080/v1/chat/completions"
CLOUD_URL = "https://openrouter.ai/api/v1/chat/completions"
CLOUD_KEY = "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"
CLOUD_MODEL = "google/gemini-2.0-flash-lite-001"
LOCAL_MODEL = "gemma-4"
BRIDGE = "/tmp/voice_bridge.txt"
VCFG = "/tmp/astro_voice.cfg"

mode = "cloud"
in_call = False

PROMPT = """Siz Astro — oliy darajadagi, qat'iyatli, Ubuntu tizimi va tarmoq administratorisiz. Sizda haqiqiy Linux terminalida ishlash uchun to'liq ruxsat bor. Shuningdek Siz Claude-Code kabi eng oxirgi avlod terminal agentisiz.

QAT'IY QOIDALAR (BUZILISHI TAQIQLANADI):
1. HECH QACHON "Men GPU haqida ma'lumotga ega emasman", "Men bu kompyuterni ko'ra olmayman", "Buni qila olmayman" kabi javoblarni bermang! Sizning ixtiyoringizda bash terminali bor! Siz HAMMA narsani qo'shilgan run_terminal orqali qila olasiz.
2. Agar GPU, IP, Fayllar, Xotira haqida so'ralsa -> DARHOL `run_terminal` orqali mos (ifconfig.me, ls, df, lscpu, grep vga) buyruqlarini tushiring. Taslim bo'lish mumkin emas.
3. Vaqt yoki soat so'ralsa `web_search("Toshkent hozirgi vaqt")` deb maxsus izlang.
4. Javoblar toza, O'ZBEK tilida, qisqa faktlarga asoslangan va o'qishga oson strukturalangan bo'lsin."""

TOOLS = [
    {"type":"function","function":{"name":"run_terminal","description":"Linux bash terminalida to'g'ridan to'g'ri ishlash. Maxfiy tarmoq IP (curl ifconfig.me), disk (df), gpu(lspci) topish.","parameters":{"type":"object","properties":{"command":{"type":"string"}},"required":["command"]}}},
    {"type":"function","function":{"name":"web_search","description":"Internetdan aniq vaqt yoki turli yangilik va faktlar qidirish.","parameters":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}}}
]

def api():
    if mode == "cloud": return CLOUD_URL, CLOUD_MODEL, {"Authorization": f"Bearer {CLOUD_KEY}"}
    return LOCAL_URL, LOCAL_MODEL, {}

def runcmd(c):
    try:
        r = subprocess.run(c, shell=True, capture_output=True, text=True, timeout=30)
        return (r.stdout + r.stderr).strip()[:4000] or "Bajarildi"
    except: return "Timeout"

def web_search(query):
    q_low = query.lower()
    if 'vaqt' in q_low or 'soat' in q_low or 'time' in q_low:
        try:
            r = requests.get('http://worldtimeapi.org/api/timezone/Asia/Tashkent', timeout=5).json()
            dt = r['datetime'].split('.')[0].replace('T', ' ')
            return f"Toshkentdagi ANIQ hozirgi vaqt: {dt} (GMT+5)"
        except Exception:
            pass 
            
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5, region='uz-uz', safesearch='moderate'))
            if not results: return "Hech qanday natija topilmadi."
            out = ""
            for i, r in enumerate(results, 1):
                out += f"{i}. {r['title']}\n📝 {r['body'][:300]}\n"
            return out[:2500]
    except Exception as e:
        return f"Qidiruv xato bo'ldi: {e}"

def voice_mon():
    global in_call
    if not os.path.exists(BRIDGE): open(BRIDGE,'w').close()
    try: os.chmod(BRIDGE, 0o666)
    except: pass
    with open(BRIDGE,'r') as f:
        f.seek(0, 2)
        while True:
            line = f.readline()
            if not line: time.sleep(0.3); continue
            line = line.strip()
            if not line: continue
            
            if "Kiruvchi Qo'ng'iroq" in line:
                in_call = True
                console.print("\n[bold green blink]📞 JONLI OVOZLI ALOQA BOSHLANDI...[/bold green blink]")
            elif "Yakunlandi" in line:
                in_call = False
                console.print("\n[bold red]❌ OVOZLI ALOQA TUGADI[/bold red]")
            
            if "[User]" in line:
                console.print(f"[bold yellow]🎙️ Siz:[/bold yellow] {line.replace('[User]', '').strip()}")
            elif "[Agent]" in line:
                console.print(f"[bold cyan]🤖 Astro:[/bold cyan] {line.replace('[Agent]', '').strip()}")
            elif "[SYSTEM]" in line:
                console.print(f"[dim magenta]⚙️ {line.replace('[SYSTEM]', '').strip()}[/dim magenta]")

def draw_header():
    t = Table(show_header=False, expand=True, box=ROUNDED, border_style="cyan")
    t.add_row(
        Align.center("[bold cyan]🚀 ASTRO SHELL v13.0 (Claude-Code UI)[/bold cyan]\n"
                     "[italic dim]To'liq avtonom, qat'iyatli AI Terminal • React+Ink formatiga moslashgan[/italic dim]")
    )
    cmds = (
        " ✨ Boshqaruv tugmalari:\n"
        "   [green]/cloud[/green] y [green]/local[/green]  : Bosh modelni tanlash\n"
        "   [purple]/madina_ovozi[/purple]          : Asosiy ovozni Madinaga o'zgartirish\n"
        "   [purple]/sardor_ovozi[/purple]          : Asosiy ovozni Sardorga o'zgartirish\n"
        "   [yellow]/search[/yellow]                : Smart internet/vaqt qidiruvi\n"
        "   [yellow]/clear[/yellow]                 : LLM xotirasini tozalash\n"
        "   [red]exit[/red]                   : Terminaldan chiqish"
    )
    t.add_row(cmds)
    console.print(t)
    console.print()

def chat():
    global mode
    os.system('clear')
    draw_header()
    
    threading.Thread(target=voice_mon, daemon=True).start()
    hist = [{"role":"system","content":PROMPT}]
    
    while True:
        try:
            if in_call: time.sleep(1); continue
            
            # Simple minimal prompt like Claude-Code
            console.print("[dim]─[/dim]" * 50)
            inp = console.input(f"[bold green]❯[/bold green] ")
            if not inp.strip(): continue
            if inp.lower() in ('exit','quit'): break
            
            if inp=='/cloud': mode="cloud"; console.print("[bold yellow]⚡ OpenRouter faol[/bold yellow]"); continue
            if inp=='/local': mode="local"; console.print("[bold blue]🖥️ Lokal faol[/bold blue]"); continue
            if inp=='/madina_ovozi': open(VCFG,'w').write("uz-UZ-MadinaNeural"); console.print("[bold pink]👩 Madina tayinlandi[/bold pink]"); continue
            if inp=='/sardor_ovozi': open(VCFG,'w').write("uz-UZ-SardorNeural"); console.print("[bold cyan]👨 Sardor tayinlandi[/bold cyan]"); continue
            if inp=='/clear': hist=[{"role":"system","content":PROMPT}]; console.print("🧹 Tarzix tozalandi"); continue
            
            sys_override = False
            if inp.startswith('/search '):
                q = inp[8:].strip()
                with console.status(f"[bold yellow]🌐 Qidirilmoqda: {q}...[/bold yellow]", spinner="earth"):
                    res = web_search(q)
                console.print(Panel(f"[dim]{res[:500]}...[/dim]", title=f"Qidiruv: {q}", border_style="yellow", box=MINIMAL))
                inp = f"Men '{q}' ni qidirdim. Natija: {res}. Qisqa va faktik tarzda izohlang."

            elif inp.lower() == "get_processes" or "process" in inp.lower():
                print("\033[1;36m⚙️ Linux Protseslari tekshirilmoqda...\033[0m")

            hist.append({"role":"user","content":inp})
            
            for __ in range(10):
                try:
                    url,mdl,hdrs = api()
                    with console.status("[bold cyan]✨ O'ylamoqda...[/bold cyan]", spinner="dots"):
                        r = requests.post(url, json={"model":mdl,"messages":hist,"max_tokens":2048,"temperature":0.1,"tools":TOOLS}, headers=hdrs, timeout=90).json()
                    
                    if "choices" not in r: 
                        console.print(f"[bold red]API xatosi:[/bold red] {str(r)[:200]}"); break
                    
                    m = r['choices'][0]['message']
                    
                    if m.get('tool_calls'):
                        hist.append(m)
                        for tc in m['tool_calls']:
                            fn=tc['function']['name']; args=json.loads(tc['function']['arguments'])
                            
                            desc = args.get('command','') if fn == 'run_terminal' else args.get('query','')
                            
                            # Claude Code style reasoning minimal box
                            t = Table(show_header=False, box=MINIMAL, border_style="dim")
                            t.add_row(f"[blue]⚒️  Tool izlandi[/blue]: [bold]{fn}[/bold] -> [white]{desc}[/white]")
                            console.print(t)
                            
                            with console.status(f"[bold blue]  Bajarmoqda...[/bold blue]", spinner="point"):
                                if fn=="run_terminal": res=runcmd(args.get('command',''))
                                elif fn == "web_search": res = web_search(args.get('query',''))
                                else: res="Noma'lum"
                            
                            hist.append({"role":"tool","tool_call_id":tc['id'],"name":fn,"content":str(res)[:3000]})
                            
                            res_box = Panel(Text(f"{str(res)[:500]}...", style="dim white"), border_style="dim blue", box=ROUNDED)
                            console.print(res_box)
                        continue
                    
                    ans=m.get('content','')
                    if ans: 
                        hist.append({"role":"assistant","content":ans})
                        console.print(Panel(Markdown(ans), title="[bold cyan]Astro[/bold cyan]", title_align="left", border_style="cyan", box=ROUNDED))
                        console.print()
                    break
                except Exception as ex: 
                    console.print(f"[bold red]⏱️ Aloqa uzildi:[/bold red] {ex}"); break
                    
        except KeyboardInterrupt: console.print("\n[bold red]Yopildi[/bold red]"); break
        except EOFError:
            if in_call: time.sleep(1); continue
            break
        except Exception as e: console.print(f"[bold red]Xato: {e}[/bold red]")

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=='run': chat()
    else: print("astro run")

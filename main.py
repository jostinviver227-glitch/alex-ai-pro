import os, json, time, threading, urllib.request
from collections import defaultdict, deque
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
TOKEN = os.getenv("BOT_TOKEN", "")
URL = "https://alex-ai-pro.onrender.com"
SYMBOLS = {"EURUSD_otc":"EURUSD=X","GBPUSD_otc":"GBPUSD=X","USDJPY_otc":"JPY=X",
"AUDUSD_otc":"AUDUSD=X","EURGBP_otc":"EURGBP=X","BTCUSD_otc":"BTC-USD",
"ETHUSD_otc":"ETH-USD","XAUUSD_otc":"GC=F"}
TF_SEC = {"S5":5,"S15":15,"S30":30,"M1":60,"M5":300,"M15":900}
TICKS = defaultdict(lambda: deque(maxlen=4000))

def fetch(pair):
    sym = SYMBOLS.get(pair, "EURUSD=X")
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&range=1d"
    req = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
    data = json.load(urllib.request.urlopen(req, timeout=10))
    r = data["chart"]["result"][0]
    c = [x for x in r["indicators"]["quote"][0]["close"] if x]
    return c, r["meta"].get("regularMarketPrice") or c[-1]

def collector():
    while True:
        for pair in SYMBOLS:
            try:
                _, price = fetch(pair)
                TICKS[pair].append((time.time(), price))
            except Exception:
                pass
        time.sleep(5)

threading.Thread(target=collector, daemon=True).start()

def candles(pair, sec):
    buckets = {}
    for ts, price in TICKS[pair]:
        buckets[int(ts // sec) * sec] = price
    return [buckets[k] for k in sorted(buckets)]

def ema(v, n):
    k = 2/(n+1); e = v[0]
    for x in v[1:]: e = x*k + e*(1-k)
    return e

def rsi(v, n=14):
    g = l = 0
    for i in range(-n, 0):
        d = v[i] - v[i-1]; g += max(d,0); l += max(-d,0)
    return 100 if l == 0 else 100 - 100/(1 + g/l)

@app.get("/", response_class=HTMLResponse)
def home():
    return open("index.html", encoding="utf-8").read()

@app.get("/signal")
def signal(pair: str = "EURUSD_otc", tf: str = "M1"):
    sec = TF_SEC.get(tf, 60)
    c = candles(pair, sec)
    fuente = f"velas {tf} propias"
    if len(c) < 30:
        try:
            yahoo, _ = fetch(pair)
            fuente = f"calentando {tf}: {len(c)}/30 velas, usando 1m"
            c = yahoo
        except Exception as e:
            return {"senal":"COMPRA","votos":[1]*6,"confianza":50,"error":str(e)}
    precio = c[-1]
    e20, e50, e200 = ema(c,20), ema(c,50), ema(c,200)
    r = rsi(c)
    macd = ema(c,12) - ema(c,26)
    macd_prev = ema(c[:-1],12) - ema(c[:-1],26)
    votos = [1 if e20 > e50 else -1, 1 if e50 > e200 else -1,
             1 if precio > c[-11] else -1,
             1 if r > 55 else -1 if r < 45 else (1 if precio > e20 else -1),
             1 if macd > macd_prev else -1, 1 if precio > e20 else -1]
    senal = "COMPRA" if sum(votos) >= 0 else "VENTA"
    return {"senal":senal, "votos":votos,
            "confianza":round(55 + abs(sum(votos))/6*40),
            "precio":precio, "rsi":round(r,1), "tf":tf, "fuente":fuente}

def tg(method, payload):
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{method}",
        data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(req, timeout=15))

@app.get("/set-webhook")
def set_webhook():
    return tg("setWebhook", {"url": URL + "/webhook"})

@app.post("/webhook")
async def webhook(req: Request):
    data = await req.json()
    chat = data.get("message", {}).get("chat", {}).get("id")
    if chat:
        tg("sendMessage", {"chat_id":chat, "text":"Bienvenido a ALEX AI PRO",
          "reply_markup":{"inline_keyboard":[[{"text":"Abrir Alex AI","web_app":{"url":URL}}]]}})
    return {"ok": True}

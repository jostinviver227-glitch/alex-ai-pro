import os, json, time, threading, urllib.request
from collections import defaultdict, deque
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
TOKEN = os.getenv("BOT_TOKEN", "")
URL = "https://alex-ai-pro.onrender.com"
BIN = "https://data-api.binance.vision/api/v3"

CANDIDATES = ["BTC","ETH","BNB","SOL","XRP","DOGE","ADA","TRX","AVAX","LINK",
"DOT","LTC","BCH","NEAR","UNI","ATOM","XLM","ETC","FIL","APT","ARB","OP",
"INJ","SUI","PEPE","SHIB","TON","ICP","HBAR","VET"]
BINANCE = {c+"USD_otc": c+"USDT" for c in CANDIDATES}
TF_SEC = {"S5":5,"S15":15,"S30":30,"M1":60,"M5":300,"M15":900}

def get_json(u):
    req = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=10))

@app.get("/", response_class=HTMLResponse)
def home():
    return open("index.html", encoding="utf-8").read()

@app.get("/pairs")
def pairs():
    try:
        tickers = get_json(f"{BIN}/ticker/24hr")
        alive = {t["symbol"]: t for t in tickers}
        out = []
        for c in CANDIDATES:
            t = alive.get(c+"USDT")
            if t and float(t["volume"]) > 0:
                out.append({"pair": c+"USD_otc", "nombre": c+"USD",
                            "precio": float(t["lastPrice"]),
                            "cambio": float(t["priceChangePercent"])})
        return {"pairs": out, "total": len(out)}
    except Exception as e:
        return {"pairs": [], "error": str(e)}

def history(pair, tf):
    sec = TF_SEC[tf]
    s = BINANCE[pair]
    if sec < 60:
        kl = get_json(f"{BIN}/klines?symbol={s}&interval=1s&limit=1000")
        buckets = {}
        for k in kl:
            buckets[int(k[0]/1000)//sec*sec] = float(k[4])
        return [buckets[k] for k in sorted(buckets)]
    iv = {60:"1m",300:"5m",900:"15m"}[sec]
    kl = get_json(f"{BIN}/klines?symbol={s}&interval={iv}&limit=300")
    return [float(k[4]) for k in kl]

def ema(v, n):
    k = 2/(n+1); e = v[0]
    for x in v[1:]: e = x*k + e*(1-k)
    return e

def rsi(v, n=14):
    g = l = 0
    for i in range(-n, 0):
        d = v[i] - v[i-1]; g += max(d,0); l += max(-d,0)
    return 100 if l == 0 else 100 - 100/(1 + g/l)

@app.get("/signal")
def signal(pair: str = "BTCUSD_otc", tf: str = "M1"):
    if pair not in BINANCE:
        pair = "BTCUSD_otc"
    try:
        c = history(pair, tf)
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
            "precio":precio, "rsi":round(r,1), "tf":tf,
            "fuente":f"velas {tf} exactas · Binance en vivo"}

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

import os, json, time, threading, urllib.request
from collections import defaultdict, deque
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
TOKEN = os.getenv("BOT_TOKEN", "")
URL = "https://alex-ai-pro.onrender.com"

FOREX = ["EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","USDCHF","NZDUSD",
"EURGBP","EURJPY","GBPJPY","EURAUD","GBPAUD","AUDJPY","CADJPY","CHFJPY",
"EURCAD","GBPCAD","AUDCAD","NZDJPY","EURNZD","GBPNZD","AUDNZD","EURCHF",
"GBPCHF","AUDCHF","USDZAR","USDMXN","USDTRY","USDSGD","USDHKD"]
SYMBOLS = {}
for p in FOREX:
    SYMBOLS[p+"_otc"] = (p[3:]+"=X") if p.startswith("USD") else (p+"=X")
SYMBOLS.update({
"BTCUSD_otc":"BTC-USD","ETHUSD_otc":"ETH-USD","LTCUSD_otc":"LTC-USD",
"XRPUSD_otc":"XRP-USD","SOLUSD_otc":"SOL-USD","DOGEUSD_otc":"DOGE-USD",
"ADAUSD_otc":"ADA-USD","DOTUSD_otc":"DOT-USD","LINKUSD_otc":"LINK-USD",
"BCHUSD_otc":"BCH-USD","XAUUSD_otc":"GC=F","XAGUSD_otc":"SI=F",
"WTI_otc":"CL=F","BRENT_otc":"BZ=F","US100_otc":"^IXIC","US500_otc":"^GSPC",
"US30_otc":"^DJI","DE40_otc":"^GDAXI","AAPL_otc":"AAPL","MSFT_otc":"MSFT",
"AMZN_otc":"AMZN","TSLA_otc":"TSLA","NVDA_otc":"NVDA","META_otc":"META",
"GOOGL_otc":"GOOGL","NFLX_otc":"NFLX"})
BINANCE = {"BTCUSD_otc":"BTCUSDT","ETHUSD_otc":"ETHUSDT","LTCUSD_otc":"LTCUSDT",
"XRPUSD_otc":"XRPUSDT","SOLUSD_otc":"SOLUSDT","DOGEUSD_otc":"DOGEUSDT",
"ADAUSD_otc":"ADAUSDT","DOTUSD_otc":"DOTUSDT","LINKUSD_otc":"LINKUSDT",
"BCHUSD_otc":"BCHUSDT"}
TF_SEC = {"S5":5,"S15":15,"S30":30,"M1":60,"M5":300,"M15":900}
TICKS = defaultdict(lambda: deque(maxlen=6000))
ACTIVE = {"EURUSD_otc","GBPUSD_otc","USDJPY_otc","AUDUSD_otc",
          "EURGBP_otc","BTCUSD_otc","ETHUSD_otc","XAUUSD_otc"}

def get_json(u):
    req = urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=10))

def price_now(pair):
    if pair in BINANCE:
        t = get_json(f"https://api.binance.com/api/v3/ticker/price?symbol={BINANCE[pair]}")
        return float(t["price"])
    sym = SYMBOLS.get(pair, "EURUSD=X")
    d = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1m&range=1d")
    r = d["chart"]["result"][0]
    c = [x for x in r["indicators"]["quote"][0]["close"] if x]
    return r["meta"].get("regularMarketPrice") or c[-1]

def history(pair, tf):
    sec = TF_SEC[tf]
    if pair in BINANCE:
        s = BINANCE[pair]
        if sec < 60:
            kl = get_json(f"https://api.binance.com/api/v3/klines?symbol={s}&interval=1s&limit=1000")
            buckets = {}
            for k in kl:
                buckets[int(k[0]/1000)//sec*sec] = float(k[4])
            return [buckets[k] for k in sorted(buckets)]
        iv = {60:"1m",300:"5m",900:"15m"}[sec]
        kl = get_json(f"https://api.binance.com/api/v3/klines?symbol={s}&interval={iv}&limit=300")
        return [float(k[4]) for k in kl]
    sym = SYMBOLS.get(pair, "EURUSD=X")
    iv = {60:"1m",300:"5m",900:"15m"}.get(sec, "1m")
    d = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={iv}&range=5d")
    r = d["chart"]["result"][0]
    return [x for x in r["indicators"]["quote"][0]["close"] if x]

def collector():
    while True:
        for pair in list(ACTIVE):
            if pair in BINANCE:
                continue
            try:
                TICKS[pair].append((time.time(), price_now(pair)))
            except Exception:
                pass
        time.sleep(3)

threading.Thread(target=collector, daemon=True).start()

def own_candles(pair, sec):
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
    ACTIVE.add(pair)
    sec = TF_SEC.get(tf, 60)
    try:
        if pair in BINANCE or sec >= 60:
            c = history(pair, tf)
            fuente = f"velas {tf} exactas" + (" · Binance en vivo" if pair in BINANCE else "")
        else:
            c = own_candles(pair, sec)
            fuente = f"velas {tf} propias"
            if len(c) < 30:
                fuente = f"calentando {tf}: {len(c)}/30 velas, usando 1m"
                c = history(pair, "M1")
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

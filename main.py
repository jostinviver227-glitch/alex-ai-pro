from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import random, os, json, urllib.request

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
TOKEN = os.environ.get("BOT_TOKEN", "")
URL = "https://alex-ai-pro.onrender.com"

@app.get("/")
def home():
    return FileResponse("index.html")

@app.get("/signal")
def signal(pair: str = "EURUSD_otc", tf: int = 60):
    return {"pair": pair, "tf": tf, "direction": random.choice(["BUY", "SELL"]), "confidence": random.randint(72, 94)}

@app.get("/set-webhook")
def set_webhook():
    urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/setWebhook?url={URL}/webhook")
    return {"ok": True}

@app.post("/webhook")
async def webhook(req: Request):
    data = await req.json()
    msg = data.get("message", {})
    chat = msg.get("chat", {}).get("id")
    if chat:
        body = json.dumps({"chat_id": chat, "text": "🤖 Alex AI Signals\nToca el botón para abrir la Mini App:", "reply_markup": {"inline_keyboard": [[{"text": "🚀 Abrir Alex AI", "web_app": {"url": URL}}]]}}).encode()
        r = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(r)
    return {"ok": True}

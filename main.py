from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import random

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/")
def home():
    return {"status": "Alex AI backend online"}

@app.get("/signal")
def signal(pair: str = "EURUSD_otc", tf: int = 60):
    direction = random.choice(["BUY", "SELL"])
    confidence = random.randint(72, 94)
    return {"pair": pair, "tf": tf, "direction": direction, "confidence": confidence}

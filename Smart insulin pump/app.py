from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path
from datetime import datetime
import random

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "public" / "static"

app = FastAPI(title="Smart Insulin Pump Educational Simulator", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Fictional values for a classroom software demonstration only.
state = {
    "glucose": 112,
    "battery": 86,
    "simulator_active": True,
    "connection": "Demo mode",
    "alerts": [
        {
            "time": datetime.now().strftime("%H:%M:%S"),
            "message": "Simulator started successfully.",
            "level": "info",
        }
    ],
    "history": [],
}


class SimulatorToggle(BaseModel):
    active: bool


@app.get("/", response_class=HTMLResponse)
def home():
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/status")
def get_status():
    return state


@app.post("/api/sample")
def new_sample():
    if not state["simulator_active"]:
        return {
            "ok": False,
            "message": "Simulator is paused. Resume it to generate a sample.",
            "state": state,
        }
    value = random.randint(85, 155)
    state["glucose"] = value
    state["battery"] = max(10, state["battery"] - random.choice([0, 0, 1]))
    now = datetime.now().strftime("%H:%M:%S")
    state["history"].insert(0, {"time": now, "value": value})
    state["history"] = state["history"][:12]
    state["alerts"].insert(
        0,
        {
            "time": now,
            "message": f"New fictional sample generated: {value} mg/dL.",
            "level": "info",
        },
    )
    state["alerts"] = state["alerts"][:20]
    return {"ok": True, "state": state}


@app.post("/api/toggle")
def toggle(payload: SimulatorToggle):
    state["simulator_active"] = payload.active
    now = datetime.now().strftime("%H:%M:%S")
    message = "Simulator resumed." if payload.active else "Simulator paused."
    state["alerts"].insert(0, {"time": now, "message": message, "level": "info"})
    state["alerts"] = state["alerts"][:20]
    return {"ok": True, "state": state}


@app.post("/api/alert")
def create_alert():
    now = datetime.now().strftime("%H:%M:%S")
    state["alerts"].insert(
        0,
        {
            "time": now,
            "message": "Demonstration notification created by the user.",
            "level": "warning",
        },
    )
    state["alerts"] = state["alerts"][:20]
    return {"ok": True, "state": state}


@app.get("/health")
def health():
    return {"status": "ok"}

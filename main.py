"""
Chat-to-Ads Engine -- FastAPI backend.

Bridges Meta WhatsApp Business Agent chats to Meta Advantage+ ads.
Receives WhatsApp webhook messages, stores them in SQLite, and exposes
simple JSON endpoints to export the dialogs for ad-audience analysis.

Run with:  uvicorn main:app --reload --port 8000
"""

import os
import json
import sqlite3
import time
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse, HTMLResponse, FileResponse

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
load_dotenv()  # Load variables from a local .env file if present

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "chat2ads123")  # Meta webhook token
DB_PATH = os.path.join(os.path.dirname(__file__), "chats.db")

app = FastAPI(title="Chat-to-Ads Engine", version="1.0.0")


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def get_conn():
    """Open a SQLite connection. check_same_thread=False so FastAPI workers can reuse it."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create the messages table if it does not already exist."""
    conn = get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS msgs (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            ts        INTEGER,   -- unix timestamp of the message
            wa_id     TEXT,      -- WhatsApp sender id (phone number)
            text      TEXT,      -- message body
            direction TEXT       -- 'in' for inbound, 'out' for outbound
        )
        """
    )
    conn.commit()
    conn.close()


@app.on_event("startup")
def on_startup():
    """Auto-create the SQLite table when the app boots."""
    init_db()
    print(f"[startup] Chat-to-Ads Engine ready. DB={DB_PATH}")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/webhook")
async def verify_webhook(request: Request):
    """
    Meta webhook verification handshake.
    Meta calls this with hub.mode=subscribe, hub.verify_token and hub.challenge.
    We must echo back hub.challenge as plain text when the token matches.
    """
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        print("[webhook] verification OK")
        # challenge must be returned as plain text (not JSON)
        return PlainTextResponse(content=challenge or "", status_code=200)

    print("[webhook] verification FAILED")
    return PlainTextResponse(content="verification failed", status_code=403)


@app.post("/webhook")
async def receive_webhook(request: Request):
    """
    Receive a WhatsApp Business webhook payload, extract text messages,
    and store them in SQLite.
    """
    try:
        body = await request.json()
    except Exception:
        # Malformed JSON -> acknowledge anyway so Meta does not retry forever
        return JSONResponse({"status": "ignored", "reason": "invalid json"}, status_code=200)

    conn = get_conn()
    stored = 0

    try:
        # WhatsApp payload shape:
        # entry[].changes[].value.messages[]
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {}) or {}
                messages = value.get("messages", []) or []

                for msg in messages:
                    # We only handle plain text messages in this MVP
                    if msg.get("type") != "text":
                        continue

                    wa_id = msg.get("from", "")
                    text = (msg.get("text", {}) or {}).get("body", "")
                    # Meta sends timestamp as a string of unix seconds
                    try:
                        ts = int(msg.get("timestamp", time.time()))
                    except (TypeError, ValueError):
                        ts = int(time.time())

                    conn.execute(
                        "INSERT INTO msgs (ts, wa_id, text, direction) VALUES (?, ?, ?, ?)",
                        (ts, wa_id, text, "in"),
                    )
                    stored += 1
                    print(f"[msg] {wa_id}: {text}")

        conn.commit()
    finally:
        conn.close()

    return JSONResponse({"status": "ok", "stored": stored}, status_code=200)


@app.get("/export")
async def export_chats(limit: int = 50):
    """
    Return the last N messages as JSON, oldest-first within the slice.
    Shape: {"chats": [{"ts", "wa_id", "text"}, ...]}
    """
    conn = get_conn()
    rows = conn.execute(
        "SELECT ts, wa_id, text FROM msgs ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()

    # Reverse so the conversation reads chronologically
    chats = [dict(r) for r in rows][::-1]
    return JSONResponse({"chats": chats})


@app.get("/stats")
async def stats():
    """Return total message count and how many arrived today (UTC)."""
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) AS c FROM msgs").fetchone()["c"]

    # Start of today in UTC as a unix timestamp
    now = datetime.now(timezone.utc)
    start_of_day = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    start_ts = int(start_of_day.timestamp())

    today = conn.execute(
        "SELECT COUNT(*) AS c FROM msgs WHERE ts >= ?", (start_ts,)
    ).fetchone()["c"]
    conn.close()

    return JSONResponse({"total": total, "today": today})


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the HTML dashboard at the root URL."""
    dashboard = os.path.join(os.path.dirname(__file__), "dashboard.html")
    if os.path.exists(dashboard):
        return FileResponse(dashboard)
    # Fallback if the dashboard file is missing
    return JSONResponse(
        {
            "service": "Chat-to-Ads Engine",
            "endpoints": ["/webhook", "/export?limit=50", "/stats", "/dashboard"],
        }
    )


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    """Alias route for the dashboard."""
    return FileResponse(os.path.join(os.path.dirname(__file__), "dashboard.html"))


if __name__ == "__main__":
    # Allows: python main.py
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)

# app/main.py

import os
from typing import Optional

import httpx
from fastapi import FastAPI, Request, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from .db import init_db, insert_pulse_event, get_topic_stats
from .classifier import classify_issue

app = FastAPI(title="Public Pulse MVP")

# ----- WhatsApp Config (from environment) -----

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "YOUR_WA_TOKEN_HERE")
WHATSAPP_PHONE_ID = os.getenv("WHATSAPP_PHONE_ID", "YOUR_PHONE_ID_HERE")
WHATSAPP_API_URL = f"https://graph.facebook.com/v21.0/{WHATSAPP_PHONE_ID}/messages"

# This must match the Verify Token you set in Meta's WhatsApp configuration
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "pulse_verify_token")


# ----- Startup: init DB -----

@app.on_event("startup")
def startup_event():
    init_db()


# ----- Models -----

class PulseInput(BaseModel):
    text: str
    phone: Optional[str] = None
    location_text: Optional[str] = None
    source: str = "test"  # later: "whatsapp", "web", etc.


# ----- Basic health -----

@app.get("/")
def root():
    return {"message": "Public Pulse API is running"}


# ----- Core HTTP pulse API (manual / test input) -----

@app.post("/pulse")
def capture_pulse(input: PulseInput):
    cls = classify_issue(input.text)

    insert_pulse_event(
        source=input.source,
        phone=input.phone,
        raw_text=input.text,
        topic=cls["topic"],
        sentiment=cls["sentiment"],
        emotion=cls["emotion"],
        intensity=cls["intensity"],
        location_text=input.location_text,
        meta=None,
    )

    return {
        "stored": True,
        "classification": cls,
    }


@app.get("/stats/topics")
def topic_stats():
    return {
        "stats": get_topic_stats()
    }


# ===================== WhatsApp Webhook: VERIFY (GET) =====================

@app.get("/webhook/whatsapp", response_class=PlainTextResponse)
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
):
    """
    Called by Meta when you click "Verify and save" in WhatsApp configuration.
    We must echo back hub.challenge if the token matches.
    """
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        return hub_challenge or ""
    return "Invalid verification token"


# ===================== WhatsApp Webhook: RECEIVE (POST) =====================

@app.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request):
    """
    This is called by WhatsApp for every incoming message.
    We will:
      1) Extract user text + phone
      2) Classify & store as a pulse event
      3) Send a short summary reply
    """
    body = await request.json()

    try:
        entry = body["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]
        messages = value.get("messages", [])
        if not messages:
            return {"status": "no messages"}

        msg = messages[0]
        from_number = msg["from"]
        msg_type = msg["type"]

        if msg_type == "text":
            user_text = msg["text"]["body"]
        else:
            user_text = ""
    except Exception as e:
        # For MVP, just return an error
        return {"status": "error", "detail": str(e)}

    if not user_text:
        return {"status": "ignored"}

    # --- Classify and store pulse event ---
    cls = classify_issue(user_text)

    insert_pulse_event(
        source="whatsapp",
        phone=from_number,
        raw_text=user_text,
        topic=cls["topic"],
        sentiment=cls["sentiment"],
        emotion=cls["emotion"],
        intensity=cls["intensity"],
        location_text=None,
        meta=None,
    )

    # --- Build reply text ---
    reply_text = (
        "🧭 Thanks for sharing your view.\n"
        f"Detected issue: {cls['topic']}\n"
        f"Sentiment: {cls['sentiment']} ({cls['emotion']}, intensity {cls['intensity']}/100)\n"
        "Your input helps map the public pulse in your area."
    )

    # --- Send reply back to WhatsApp user (if token configured) ---
    if not WHATSAPP_TOKEN.startswith("YOUR_") and not WHATSAPP_PHONE_ID.startswith("YOUR_"):
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    WHATSAPP_API_URL,
                    headers={
                        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "messaging_product": "whatsapp",
                        "to": from_number,
                        "type": "text",
                        "text": {"body": reply_text},
                    },
                )
        except Exception as e:
            # For MVP, we don't crash if sending fails
            return {"status": "stored", "classification": cls, "send_error": str(e)}
    else:
        # No real token configured; only store data
        return {
            "status": "stored_no_send",
            "classification": cls,
            "note": "WHATSAPP_TOKEN/PHONE_ID not configured; skipping reply",
        }

    return {"status": "ok", "classification": cls}

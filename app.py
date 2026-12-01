import os, time
from collections import defaultdict
from datetime import datetime, timezone
from threading import Lock

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template

load_dotenv()
app = Flask(__name__)

HCB_SLUG = os.getenv("HCB_ORG_SLUG", "creek-commanders-robotics")
HCB_API = "https://hcb.hackclub.com/api/v3"
HCB_URL = f"https://hcb.hackclub.com/{HCB_SLUG}"
DONATE_URL = f"https://hcb.hackclub.com/donations/start/{HCB_SLUG}"
GOAL = float(os.getenv("FUNDRAISING_GOAL", "10000"))
CACHE_SECONDS = int(os.getenv("CACHE_SECONDS", "300"))
_cache, _lock = {"at": 0, "data": None}, Lock()

def hcb_get(path):
    r = requests.get(HCB_API + path, timeout=20,
                     headers={"Accept": "application/json", "User-Agent": "FRC9605-Website/1.0"})
    r.raise_for_status()
    return r.json()

def as_list(payload, *keys):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in keys:
            if isinstance(payload.get(key), list):
                return payload[key]
        if isinstance(payload.get("data"), dict):
            for key in keys:
                if isinstance(payload["data"].get(key), list):
                    return payload["data"][key]
    return []

def dollars(tx):
    if tx.get("amount_cents") is not None:
        return float(tx["amount_cents"]) / 100
    try:
        return float(tx.get("amount") or 0)
    except (TypeError, ValueError):
        return 0.0

def tx_date(tx):
    return tx.get("date") or tx.get("created_at") or ""

def expense_category(tx):
    memo = str(tx.get("memo") or "").lower()
    groups = {
        "Registration & travel": ("registration", "competition", "event fee", "hotel", "travel", "lodging"),
        "Robot parts & materials": ("robot", "motor", "swerve", "aluminum", "bearing", "gear", "electronics", "wire", "pneumatic", "parts"),
        "Tools & equipment": ("tool", "drill", "saw", "equipment", "hardware"),
        "Software & operations": ("software", "subscription", "hosting", "domain", "website"),
    }
    for label, words in groups.items():
        if any(word in memo for word in words):
            return label
    return "Other / unclassified"

def build_finances():
    org = hcb_get(f"/organizations/{HCB_SLUG}")
    payload = hcb_get(f"/organizations/{HCB_SLUG}/transactions")
    txs = as_list(payload, "transactions", "data", "results", "items")
    settled = [t for t in txs if not t.get("pending", False)]
    donations = [t for t in settled if str(t.get("type", "")).lower() == "donation"]
    donated = sum(max(0, dollars(t)) for t in donations)

    expense_total, categories = 0.0, defaultdict(float)
    for tx in settled:
        amount = dollars(tx)
        if amount < 0:
            spent = abs(amount)
            expense_total += spent
            categories[expense_category(tx)] += spent

    balance = None
    balances = org.get("balances") if isinstance(org, dict) else None
    if isinstance(balances, dict):
        for key in ("balance", "available", "current"):
            if balances.get(key) is not None:
                try:
                    value = float(balances[key])
                    balance = value / 100 if abs(value) >= 1000 else value
                    break
                except (TypeError, ValueError):
                    pass

    percent = donated / GOAL * 100 if GOAL > 0 else 0
    recent = sorted(donations, key=tx_date, reverse=True)[:6]
    return {
        "total_donated": round(donated, 2), "goal": round(GOAL, 2),
        "percent": round(min(percent, 100), 1),
        "remaining": round(max(GOAL - donated, 0), 2),
        "account_balance": round(balance, 2) if balance is not None else None,
        "donation_count": len(donations),
        "total_expenses": round(expense_total, 2),
        "expense_breakdown": [{"category": k, "amount": round(v, 2)}
                              for k, v in sorted(categories.items(), key=lambda x: x[1], reverse=True)],
        "recent_donations": [{"date": tx_date(t), "amount": round(max(0, dollars(t)), 2),
                              "memo": t.get("memo") or "Donation"} for t in recent],
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "hcb_url": HCB_URL, "donate_url": DONATE_URL,
    }

def cached_finances():
    now = time.time()
    with _lock:
        if _cache["data"] is not None and now - _cache["at"] < CACHE_SECONDS:
            return _cache["data"]
        data = build_finances()
        _cache.update(at=now, data=data)
        return data

@app.get("/")
def home():
    return render_template("index.html", hcb_url=HCB_URL, donate_url=DONATE_URL)

@app.get("/api/finances")
def finances():
    try:
        return jsonify(cached_finances())
    except requests.RequestException as exc:
        app.logger.exception("HCB API request failed")
        return jsonify({"error": "Live HCB data is temporarily unavailable.",
                        "detail": str(exc), "hcb_url": HCB_URL}), 502
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        app.logger.exception("Unexpected HCB API response")
        return jsonify({"error": "HCB returned an unexpected response.",
                        "detail": str(exc), "hcb_url": HCB_URL}), 502

@app.get("/health")
def health():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)

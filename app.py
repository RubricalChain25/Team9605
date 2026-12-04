import os, shutil, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

import requests
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template, send_from_directory, url_for
from PIL import Image

load_dotenv()
app = Flask(__name__)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 60 * 60 * 24 * 7

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
COLLECTIONS = ("cards", "gallery")

def data_root():
    configured = os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or os.getenv("DATA_DIR")
    if configured:
        return Path(configured)
    return Path(app.root_path) / "data"

def safe_image_name(name):
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    path = Path(name)
    if path.name != name or path.suffix.lower() not in IMAGE_EXTS:
        return None
    return path.name

def ensure_collections():
    """Keep cards and gallery on the Railway volume so a new build does not wipe them."""
    root = data_root()
    for name in COLLECTIONS:
        dest = root / name
        try:
            dest.mkdir(parents=True, exist_ok=True)
        except OSError:
            app.logger.exception("Could not create %s", dest)
            continue
        src = Path(app.static_folder) / "images" / name
        if not src.is_dir():
            continue
        for path in src.iterdir():
            if not path.is_file() or path.name.startswith("."):
                continue
            if path.suffix.lower() not in IMAGE_EXTS:
                continue
            target = dest / path.name
            if target.exists():
                continue
            try:
                shutil.copy2(path, target)
            except OSError:
                app.logger.exception("Could not copy %s", path)

def list_images(collection):
    folder = data_root() / collection
    if not folder.is_dir():
        return []
    names = []
    for path in folder.iterdir():
        if path.is_file() and safe_image_name(path.name):
            names.append(path.name)
    present = set(names)
    kept = []
    for name in names:
        stem, ext = os.path.splitext(name)
        # The old 75% exports used names like "Team 9605@0.75x.png".
        if stem.endswith("@0.75x") and f"{stem[:-len('@0.75x')]}{ext}" in present:
            continue
        kept.append(name)
    return sorted(kept, key=str.lower)

ensure_collections()

HCB_SLUG = os.getenv("HCB_ORG_SLUG", "creek-commanders-robotics")
HCB_API = "https://hcb.hackclub.com/api/v3"
HCB_URL = f"https://hcb.hackclub.com/{HCB_SLUG}"
DONATE_URL = f"https://hcb.hackclub.com/donations/start/{HCB_SLUG}"
GOAL = float(os.getenv("FUNDRAISING_GOAL", "20000"))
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

# Official events only. 99 is offseason and 100 is preseason.
OFFICIAL_EVENT_TYPES = {0, 1, 2, 3, 4, 5, 6, 7}
PLAYOFF_LEVELS = {"ef", "qf", "sf", "f"}
TBA_API = "https://www.thebluealliance.com/api/v3"
_tba_cache, _tba_lock = {"at": 0, "data": None}, Lock()
_display_lock = Lock()
_tba_missing_logged = False

def team_key():
    key = os.getenv("TBA_TEAM_KEY", "frc9605").strip()
    return key or "frc9605"

def tba_team_url():
    number = team_key().removeprefix("frc")
    return f"https://www.thebluealliance.com/team/{number}"

def tba_get(session, path):
    response = session.get(TBA_API + path, timeout=20)
    response.raise_for_status()
    return response.json()

def tba_fetch(path):
    """Each call uses its own session so record requests can run together."""
    session = requests.Session()
    session.headers.update({
        "Accept": "application/json",
        "User-Agent": "FRC9605-Website/1.0",
        "X-TBA-Auth-Key": os.getenv("TBA_AUTH_KEY", "").strip(),
    })
    return tba_get(session, path)

def match_side(match, team):
    alliances = match.get("alliances") or {}
    for color in ("red", "blue"):
        block = alliances.get(color) or {}
        if team in (block.get("team_keys") or []):
            return color, block
    return None, None

def match_played(match):
    """A match counts once both alliances have a real score and a winner or a tie."""
    alliances = match.get("alliances") or {}
    scores = []
    for color in ("red", "blue"):
        score = (alliances.get(color) or {}).get("score")
        if not isinstance(score, (int, float)) or score < 0:
            return False
        scores.append(score)
    winner = match.get("winning_alliance") or ""
    if winner not in ("", "red", "blue"):
        return False
    if winner == "" and scores[0] != scores[1]:
        return False
    return True

def counted_match(match, team, official_keys):
    """Leave out surrogates, unplayed matches, and offseason or preseason events."""
    if not isinstance(match, dict):
        return None
    event_key = match.get("event_key")
    if event_key not in official_keys or not match_played(match):
        return None
    color, block = match_side(match, team)
    if not block or team in (block.get("surrogate_team_keys") or []):
        return None
    winner = match.get("winning_alliance") or ""
    if team in (block.get("dq_team_keys") or []):
        result = "loss"
    elif winner == "":
        result = "tie"
    elif winner == color:
        result = "win"
    else:
        result = "loss"
    others = []
    for side in ("red", "blue"):
        for key in ((match.get("alliances") or {}).get(side) or {}).get("team_keys") or []:
            if key != team:
                others.append(key)
    return {
        "result": result,
        "level": match.get("comp_level") or "",
        "event_key": event_key,
        "time": match.get("actual_time") or match.get("time") or 0,
        "key": match.get("key") or "",
        "teams": others,
    }

def tally(rows):
    wins = sum(1 for row in rows if row["result"] == "win")
    losses = sum(1 for row in rows if row["result"] == "loss")
    ties = sum(1 for row in rows if row["result"] == "tie")
    return wins, losses, ties

def rate_text(wins, losses, ties):
    record = f"{wins}-{losses}-{ties}"
    played = wins + losses + ties
    if played == 0:
        return "—", record
    text = f"{(100 * wins) / played:.1f}"
    if text.endswith(".0"):
        text = text[:-2]
    return text + "%", record

def longest_win_streak(rows):
    best = current = 0
    ordered = sorted(rows, key=lambda row: (row["time"] or 0, row["key"]))
    for row in ordered:
        if row["result"] == "win":
            current += 1
            best = max(best, current)
        else:
            current = 0
    return best

def pack_rate(rows):
    wins, losses, ties = tally(rows)
    rate, record = rate_text(wins, losses, ties)
    return {"rate": rate, "record": record, "wins": wins, "losses": losses, "ties": ties}

def summarize_matches(matches, official_keys, team):
    rows = []
    for match in matches:
        row = counted_match(match, team, official_keys)
        if row and row["level"] in {"qm", *PLAYOFF_LEVELS}:
            rows.append(row)
    qual = [row for row in rows if row["level"] == "qm"]
    playoff = [row for row in rows if row["level"] in PLAYOFF_LEVELS]
    seen = set()
    events = set()
    for row in rows:
        seen.update(row["teams"])
        events.add(row["event_key"])
    return {
        "ok": True,
        "qual": pack_rate(qual),
        "playoff": pack_rate(playoff),
        "overall": pack_rate(rows),
        "events": len(events),
        "matches": len(rows),
        "teams_seen": len(seen),
        "streak": longest_win_streak(rows),
        "tba_url": tba_team_url(),
    }

def build_record():
    team = team_key()
    with ThreadPoolExecutor(max_workers=6) as pool:
        years_job = pool.submit(tba_fetch, f"/team/{team}/years_participated")
        events_job = pool.submit(tba_fetch, f"/team/{team}/events")
        years = years_job.result()
        events = events_job.result()
        if not isinstance(years, list) or not isinstance(events, list):
            raise ValueError("Unexpected Blue Alliance payload")
        match_jobs = [
            pool.submit(tba_fetch, f"/team/{team}/matches/{int(year)}/simple")
            for year in years
        ]
        match_lists = [job.result() for job in match_jobs]
    official = {
        event.get("key")
        for event in events
        if isinstance(event, dict)
        and event.get("key")
        and event.get("event_type") in OFFICIAL_EVENT_TYPES
    }
    matches = []
    for payload in match_lists:
        if not isinstance(payload, list):
            raise ValueError("Unexpected Blue Alliance match list")
        matches.extend(payload)
    if matches and not official:
        raise ValueError("Blue Alliance returned matches without official events")
    return summarize_matches(matches, official, team)

def cached_record():
    """Return the cached record, or None when the key is missing or TBA fails."""
    global _tba_missing_logged
    auth = os.getenv("TBA_AUTH_KEY", "").strip()
    if not auth:
        if not _tba_missing_logged:
            app.logger.warning("TBA_AUTH_KEY is not set; match record is hidden")
            _tba_missing_logged = True
        return None
    now = time.time()
    with _tba_lock:
        if _tba_cache["data"] is not None and now - _tba_cache["at"] < CACHE_SECONDS:
            return _tba_cache["data"]
        try:
            data = build_record()
        except (requests.RequestException, ValueError, TypeError) as exc:
            app.logger.exception("Blue Alliance record failed")
            if _tba_cache["data"] is not None:
                return _tba_cache["data"]
            app.logger.error("Blue Alliance record unavailable: %s", type(exc).__name__)
            return None
        _tba_cache.update(at=now, data=data)
        return data

# Newest first. Add the next award at the top of this list.
AWARDS = [
    {
        "year": "2026",
        "name": "Gracious Professionalism Award",
        "detail": "UNC Asheville district event, during Rebuilt.",
    },
]

def card_display_path(filename):
    """Small WebP used by the scroller. The original PNG stays on the volume."""
    safe = safe_image_name(filename)
    source = data_root() / "cards" / safe if safe else None
    if source is None or not source.is_file():
        return None
    dest = data_root() / "card-display" / f"{Path(safe).stem}.webp"
    if dest.is_file() and dest.stat().st_mtime >= source.stat().st_mtime:
        return dest
    with _display_lock:
        if dest.is_file() and dest.stat().st_mtime >= source.stat().st_mtime:
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        temporary = dest.with_suffix(".tmp")
        with Image.open(source) as opened:
            image = opened.convert("RGB")
            image.thumbnail((240, 336), Image.Resampling.LANCZOS)
            image.save(temporary, "WEBP", quality=68, method=1)
        temporary.replace(dest)
    return dest

@app.get("/")
def home():
    cards = []
    for name in list_images("cards"):
        source = data_root() / "cards" / name
        cards.append({
            "src": url_for("card_display", filename=name, v=int(source.stat().st_mtime)),
            "alt": f"Trading card, {name.rsplit('.', 1)[0]}",
        })
    return render_template(
        "index.html",
        hcb_url=HCB_URL,
        cards=cards,
        gallery=list_images("gallery"),
        tba_url=tba_team_url(),
        awards=AWARDS,
    )

@app.get("/donate")
def donate():
    return redirect(DONATE_URL)

@app.get("/drive/<collection>/<filename>")
def drive_file(collection, filename):
    if collection not in COLLECTIONS:
        abort(404)
    safe = safe_image_name(filename)
    folder = data_root() / collection
    if not safe or not (folder / safe).is_file():
        abort(404)
    return send_from_directory(folder, safe, max_age=60 * 60 * 24 * 7)

@app.get("/cards/display/<filename>")
def card_display(filename):
    dest = card_display_path(filename)
    if dest is None:
        abort(404)
    response = send_from_directory(dest.parent, dest.name, mimetype="image/webp")
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response

@app.get("/api/record")
def record():
    data = cached_record()
    if data is None:
        return jsonify({
            "error": "The Blue Alliance record is unavailable.",
            "tba_url": tba_team_url(),
        }), 503
    return jsonify(data)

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

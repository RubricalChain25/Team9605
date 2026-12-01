# FRC Team 9605 — Creek Commanders Robotics

Responsive Flask website with black/orange branding and five expanded features:
- Team gallery with photo placeholders
- Season timeline
- Sponsor recognition section
- HCB ledger-based expense breakdown
- Expanded financial dashboard with donation progress, recent donations, account balance (when exposed by HCB), and last-updated time

## Run locally

Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, set the approved team goal, then run:

```bash
python app.py
```

Open http://127.0.0.1:5000.

## Branding

Main colors: black `#111111`, orange `#F47B20`. `static/images/team-mark.svg` is a temporary 9605 wordmark, not a FIRST corporate logo. Replace it with the official Team 9605 logo asset once obtained.

## Add team photographs

Add approved photographs under `static/images/gallery/`. Replace the `.photo-placeholder` elements in `templates/index.html` with `<img>` elements pointing to the files. Get permission before publishing identifiable student photos.

## Fundraising goal

The `$10,000` default is a placeholder. Change `FUNDRAISING_GOAL` in `.env` to the team's approved target.

## HCB integration

The backend calls the public HCB v3 organization and transactions routes. The dashboard distinguishes donation totals from account balance and estimates expense categories from transaction memo text. Uncategorized transactions remain "Other / unclassified." HCB's public ledger remains the authoritative source.

**Important verification step:** run the site and inspect `/api/finances` against the HCB public ledger before publishing. HCB can change API response formats; if the current API payload differs, update `build_finances()` / `as_list()` in `app.py`. The API was not live-tested while packaging this project. Never substitute guessed financial totals for unavailable API data.

HCB page: https://hcb.hackclub.com/creek-commanders-robotics
Donation page: https://hcb.hackclub.com/donations/start/creek-commanders-robotics
API docs: https://hcb.hackclub.com/docs/api/v3

## Team facts

Timeline wording is intentionally conservative starter copy. Verify seasons, awards, sponsors, and event dates against the official Team 9605 FIRST profile before publishing:
https://frc-events.firstinspires.org/team/9605

## Production

Use a production WSGI server, not Flask's development server:

```bash
pip install gunicorn
gunicorn app:app
```

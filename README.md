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

Main colors: black `#111111`, orange `#F47B20`. The mark on the page is `static/images/frc9605.png`.

## Photos and trading cards

Card images and team photos live on a Railway volume mounted at `/data`, so a new build does not delete them. The app reads `cards/` and `gallery/` inside that mount (`RAILWAY_VOLUME_MOUNT_PATH`). Locally, with no volume, the same folders are `data/cards/` and `data/gallery/`.

Put image files (jpg, png, webp, gif, avif) in the folder. The home page lists them. Cards scroll across the page. Gallery photos replace the placeholder blocks when that folder has files.

On Railway, from this directory after it is linked:

```bash
railway volume files upload ./card.png /cards/card.png
railway volume files upload ./photo.jpg /gallery/photo.jpg
```

Images committed under `static/images/cards/` or `static/images/gallery/` are copied onto the volume at startup only when that filename is not already there. A file already on the volume is left alone. Get permission before publishing identifiable student photos.

## Fundraising goal

The `$10,000` default is a placeholder. Change `FUNDRAISING_GOAL` in `.env` to the team's approved target.

## HCB integration

The backend calls the public HCB v3 organization and transactions routes. The dashboard distinguishes donation totals from account balance and estimates expense categories from transaction memo text. Uncategorized transactions remain "Other / unclassified." HCB's public ledger remains the authoritative source.

**Important verification step:** run the site and inspect `/api/finances` against the HCB public ledger before publishing. HCB can change API response formats; if the current API payload differs, update `build_finances()` / `as_list()` in `app.py`. The API was not live-tested while packaging this project. Never substitute guessed financial totals for unavailable API data.

HCB page: https://hcb.hackclub.com/creek-commanders-robotics
Donation page: https://hcb.hackclub.com/donations/start/creek-commanders-robotics
API docs: https://hcb.hackclub.com/docs/api/v3

## Match record

The record section reads The Blue Alliance API v3. Set `TBA_AUTH_KEY` to a read key from https://www.thebluealliance.com/account. `TBA_TEAM_KEY` defaults to `frc9605`. The same variable has to be set on the Railway service or the live page will say the record is unavailable.

Counts use official matches only. Offseason and preseason events are left out. A future event counts only after a match is played. Surrogate matches are left out. A disqualification counts as a loss. A tie is played and is not a win. Win rate is wins divided by matches played. The page does not fill in a record when the API key is missing or the request fails. `/api/record` returns the same numbers.

## Team facts

Timeline wording is intentionally conservative starter copy. Verify seasons, awards, sponsors, and event dates against the official Team 9605 FIRST profile before publishing:
https://frc-events.firstinspires.org/team/9605

## Persistent files

The Team9605 service on the Creek Commanders Railway project has a volume mounted at `/data`. Card and gallery images go there. They are not part of the git build.

## Production

Use a production WSGI server, not Flask's development server:

```bash
pip install gunicorn
gunicorn app:app
```

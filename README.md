# Human Wrapped (2026 Edition)

A mobile-first, 3-act interactive New Year's story web application blending **Spotify Wrapped** card mechanics with a **Gold & Black *Project Hail Mary* deep-space cinema aesthetic**.

A single creator builds personalized Wrappeds in a desktop/mobile-responsive Admin Portal and shares private `/w/<slug>` links. Recipients see a live countdown to their local target time, can pre-register early via 6-digit Email OTP (receiving their unlocked magic link automatically when their timer hits zero), swipe through custom story cards and an optional video transmission, listen to looping ambient audio, export PNG keepsakes, and send an unlimited-length Reply Letter back.

---

## Tech Stack

- **Backend:** Python 3.12+ (`FastAPI`, `Uvicorn`, `Jinja2`, `itsdangerous`, `cryptography`, `smtplib`)
- **Styling:** Tailwind CSS (compiled via Tailwind Standalone CLI to `static/css/output.css` — zero Node.js/Webpack pipeline)
- **Frontend:** Vanilla JavaScript (`cropper_4x5.js`, `admin_builder.js`, `qr_code.js`, `recipient_gate.js`, `ambient_audio.js`, `story_viewer.js`, `ui_helpers.js`, `html-to-image`)
- **Database & Storage:** Supabase (PostgreSQL + `<your-supabase-bucket>` Storage bucket with browser direct `PUT` signed upload URLs)
- **Email:** Gmail SMTP SSL (`smtp.gmail.com:465` using 2FA App Password)
- **Hosting:** Vercel Python Serverless (`main.py` + `.python-version`)

---

## Folder Structure

```text
human-wrapped/
├── main.py                     # FastAPI app, auth cookies, Admin/Recipient/Cron routes, local unlock loop
├── db.py                       # Supabase queries, SHA-256 hashing, Fernet email crypto, OTP & Wrapped CRUD
├── storage.py                  # Supabase Signed Upload URL generator & recursive BFS bucket wipe helpers
├── emailer.py                  # Gmail SMTP sender with ContextVar batch session reuse (OTPs, magic links, alerts)
├── schema.sql                  # PostgreSQL schema (wrappeds, otp_challenges, reply_letters), RLS, grants & migrations
├── supabase_cors.json          # Storage CORS reference for direct PUT uploads & crossorigin="anonymous" PNG exports
├── tailwind.config.js          # Custom Solar Gold / Obsidian / Tau Ceti palette & font tokens
├── requirements.txt            # Python dependencies
├── .python-version             # Pinned Python 3.12 runtime for Vercel
├── vercel.json                 # Vercel function timeout config (maxDuration: 30)
├── .gitignore                  # Excludes .env, secrets, .venv/, bin/, caches
├── templates/
│   ├── base.html               # Root HTML layout, viewport meta, Google Fonts & cache-busted CSS
│   ├── admin_login.html        # Creator 6-digit OTP login page
│   ├── admin.html              # Responsive Admin Roster, 3-Act Builder, 4:5 Cropper & Wipe modals
│   ├── preview.html            # Authenticated Admin QA Preview (390x844 frame on desktop, full-screen on mobile)
│   ├── teaser.html             # Public countdown teaser, early OTP pre-registration & Transmission Armed view
│   ├── viewer.html             # Recipient full-screen 3-act swipe viewer + PNG export + audio
│   ├── reply.html              # Tau Ceti Reply Letter composer & read-only confirmation terminal
│   ├── not_found.html          # Gold & Black 404 page for missing/draft slugs
│   ├── partials/
│   │   └── viewport_guards.html# Desktop QR blocker (>1024px non-touch), landscape lock & in-app webview banner
│   └── cards/
│       ├── _chrome.html        # Shared segmented progress bars, telemetry header, Save PNG & mute buttons
│       ├── card_1.html         # Template 1: This Year Defines (<=10 words)
│       ├── card_2.html         # Template 2: Our Core Memory (4:5 photo + <=10 words)
│       ├── card_3.html         # Template 3: Hail Mary Log 2026 (2–7 lines, <=45 chars/line)
│       ├── card_4.html         # Template 4: Peak Chaos (4:5 photo + fixed badge + <=10 words)
│       ├── card_5.html         # Template 5: Something You Did That Mattered (<=20 words, "- ASTRO-NOT")
│       ├── card_6.html         # Template 6: Our Unmatched Vibe (4:5 photo + <=10 words + orbital stamp)
│       ├── card_7.html         # Template 7: Your 2026 Superlative (5-star tiara + Eridian notes + <=10 words)
│       ├── card_8.html         # Template 8: Personal Video Transmission (3-blink intro + 30s–120s MP4/MOV)
│       └── closing_letter.html # Template 9: Tau Ceti Crew Briefing closing letter (<=2,000 chars)
└── static/
    ├── audio/
    │   └── moment.mp3          # Single looping ambient track across slides (pauses while Act 2 video plays)
    ├── css/
    │   ├── input.css           # Tailwind entry & custom animations (blinkThreeTimes, serrated-paper, sunburst)
    │   └── output.css          # Compiled minified Tailwind stylesheet
    ├── images/
    │   ├── demo-photo.png      # Local 4:5 sample image for /admin/preview/demo
    │   └── og-preview.png      # Open Graph preview image for WhatsApp/iMessage links
    └── js/
        ├── admin_builder.js    # Roster cards/table, live word/line/char validators, Act 2 video metadata & upload
        ├── cropper_4x5.js      # Interactive 4:5 pan/zoom modal baking 1080x1350 WebP/JPEG -> direct PUT upload
        ├── qr_code.js          # Zero-dependency pure-JS <canvas> QR code encoder for desktop blocker
        ├── recipient_gate.js   # Local browser countdown, timezone offset capture & early OTP verification
        ├── ambient_audio.js    # Continuous looping audio, video pause/resume, tab-exit pause & mute sync
        ├── story_viewer.js     # Shared tap/swipe deck, gesture isolation, T8 intro & PNG Share/Download
        └── ui_helpers.js       # Shared safeJson, setStatus & cooldown timer helpers
```

---

## How the Application Works

1. **Creator Auth & Wrapped Builder (`/admin/login`, `/admin`):**
   - Only `<your-admin-email>` (`ADMIN_EMAIL`) can sign in via a 6-digit Gmail OTP (`10-min` expiry, max `5` attempts, `30s` resend cooldown, max `3` requests per `15 min`), persisted in an `itsdangerous` signed `HttpOnly` cookie (`hw_admin_session`).
   - In the builder, the creator adds **2–5 unique Act 1 cards** (`Templates 1–7`), crops `4:5` photos in-browser (`1080×1350` WebP/JPEG uploaded directly to your `<your-supabase-bucket>` Supabase Storage bucket via signed `PUT` URLs), optionally attaches a `30s–120s` (`<= 48 MB`) vertical video (`Template 8`), and writes a `<= 2,000`-character closing letter (`Template 9`).
   - `/admin/preview/<slug>` lets the creator QA every slide inside a `390×844` frame before sharing `/w/<slug>`.
   - Once unlocked by a recipient, `PUT`/`DELETE` edits are blocked (`403`) to preserve keepsake immutability.

2. **Privacy-Preserving Countdown, Early OTP & Scheduled Unlock (`/w/<slug>`):**
   - Desktop non-touch screens (`> 1024px`) are shown a client-side QR code (`qr_code.js`) to open the link on mobile/tablet; mobile landscape views show a portrait-rotation overlay (`viewport_guards.html`).
   - Plain-text recipient emails are never stored permanently. Verification hashes the email (`SHA-256`) and binds `claimed_email_hash` on first claim (blocking different emails with `403`, while allowing same-user re-entry across browsers).
   - **Before unlock time:** Recipients can verify their OTP early. The server computes `unlock_utc_at = unlock_local_dt - utc_offset_minutes`, encrypts their email temporarily in `pending_email_enc` using Fernet (`SESSION_SECRET`-derived key), keeps `status = 'locked'`, and displays **"Transmission Armed"**.
   - **At unlock time:** Either the scheduled dispatcher (`/api/cron/dispatch-unlocks` in production, or the 15s local `lifespan` loop in `uvicorn`) or an auto-reload sends a Gold & Black HTML email containing a signed `?unlock_token=...` magic link and immediately clears `pending_email_enc`. Clicking the magic link sets `hw_recipient_session`, marks `status = 'unlocked'`, and triggers a one-time Admin Unlock Alert email.

## Optimization & Architecture Highlights

- **Recursive BFS Bucket Wipe (`storage.py`):** `wipe_all_storage_objects()` traverses nested folder trees via an iterative breadth-first queue and deletes files in batches of `100`, preventing orphaned objects inside multi-level prefixes.
- **Pooled Batch SMTP (`emailer.py`, `main.py`):** `smtp_batch_session()` uses a `ContextVar`-scoped `SMTP_SSL` session during multi-recipient `/api/cron/dispatch-unlocks` runs so due magic-link emails reuse a single authenticated TLS connection.
- **Shared Frontend Helpers (`static/js/ui_helpers.js`, `static/js/story_viewer.js`):** `UIHelpers` (`safeJson`, `setStatus`, `startCooldown`) centralizes fetch/error/cooldown handling across `admin_login.html`, `teaser.html` (`recipient_gate.js`), and `reply.html`, while `window.initStoryDeck()` powers both `viewer.html` and `preview.html`.
- **Lean Route Guards (`main.py`):** Consolidated `_require_live_wrapped()` and `_require_valid_email()` helpers enforce slug availability, draft exclusions, and email format checks without duplicating boilerplate across recipient endpoints.

3. **3-Act Story Viewer, Exports & Reply Letter (`/w/<slug>`, `/w/<slug>/reply`):**
   - Recipients navigate manually via taps or horizontal swipes (isolated from video scrubbing and letter scrolling).
   - `moment.mp3` loops continuously across slides and `/w/<slug>/reply`, pauses automatically whenever the Act 2 video plays, and pauses when switching tabs or leaving the browser.
   - Act 1 **SAVE** buttons use `html-to-image` (`pixelRatio: 2`, WebKit warm-up pass) + Web Share API (`<a download>` fallback). Act 2 includes a direct `?download=human-wrapped-2026.mp4` save link.
   - Act 3 concludes with **WRITE A LETTER BACK**, allowing one unlimited-length Reply Letter per Wrapped and firing an immediate Reply Alert email to `ADMIN_EMAIL`.

---

## Setup & Local Development

### 1. Environment Variables (`.env`)
Create a `.env` file at the project root:
```env
SUPABASE_URL=<your-supabase-url>
SUPABASE_SERVICE_ROLE_KEY=<your-service-role-key>
SUPABASE_BUCKET=<your-supabase-bucket>

GMAIL_USER=<your-gmail-address>
GMAIL_APP_PASSWORD=<your-16-char-google-app-password>

ADMIN_EMAIL=<your-admin-email>
SENDER_NAME=<your-sender-name>
SESSION_SECRET=<your-64-char-session-secret>
CRON_SECRET=<your-cron-secret>
PUBLIC_BASE_URL=<your-public-base-url>
```

### 2. Supabase Database & Storage Setup
1. Open the **Supabase SQL Editor** for your project and run [schema.sql](schema.sql) (creates `wrappeds`, `otp_challenges`, `reply_letters`, RLS + `service_role` grants, and your `<your-supabase-bucket>` storage bucket).
2. Configure Storage CORS in Supabase to allow `GET`, `PUT`, `HEAD`, `OPTIONS` from your local and production origins (see [supabase_cors.json](supabase_cors.json)).

### 3. Install Dependencies & Run Locally
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# Recompile Tailwind CSS (download Tailwind Standalone CLI v3.4.17 to bin/tailwindcss.exe if editing styles)
.\bin\tailwindcss.exe -i .\static\css\input.css -o .\static\css\output.css --minify

# Start local dev server
.\.venv\Scripts\uvicorn.exe main:app --reload
```
Open `http://127.0.0.1:8000/admin` (or `/admin/preview/demo` after signing in).

---

## Production Deployment (Vercel)

1. Push the repository to GitHub (`.env`, `.venv/`, and `bin/` are excluded via [.gitignore](.gitignore)).
2. Import the repository in **Vercel** (Python 3.12 is pinned via [.python-version](.python-version), and `app = FastAPI()` in `main.py` is auto-detected).
3. Add all `.env` variables in Vercel Project Settings, setting `PUBLIC_BASE_URL=<your-vercel-app-url>`.
4. Configure a scheduled cron (e.g., an external cron service hitting `GET` or `POST <your-vercel-app-url>/api/cron/dispatch-unlocks` every 1–5 minutes with header `X-Cron-Secret: <your-cron-secret>` or `Authorization: Bearer <your-cron-secret>`) to deliver timed magic-link emails.
5. Before launch, restore production unlock cutoff enforcement in `db.py` (`is_after_hard_cutoff`) and `main.py` (`_normalize_unlock_dt`).

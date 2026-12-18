# Changelog — Human Wrapped (2026 Edition)

Chronological log of all files, configurations, templates, backend modules, visual updates, and fixes implemented from initial repository specifications (`PRD.md`, `AGENTS.md`, `TEMPLATES.md`, `CROPPER.md`).

---

## [Phase 1] Initial Project Scaffold, Tailwind CLI, Supabase Schema & Story Preview

### 1. Environment, Dependencies & Git Configuration
- **Created `requirements.txt`:** Added Python dependencies (`fastapi>=0.115.0`, `uvicorn[standard]>=0.30.0`, `jinja2>=3.1.4`, `python-multipart>=0.0.12`, `supabase>=2.9.0`, `itsdangerous>=2.2.0`).
- **Created `.venv/`:** Initialized Python 3.14 virtual environment and installed all `requirements.txt` packages.
- **Created `.env.example`:** Documented required environment variables (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_BUCKET`, `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `ADMIN_EMAIL`, `SENDER_NAME`, `SESSION_SECRET`).
- **Created `.gitignore`:** Excluded `.venv/`, `__pycache__/`, `*.pyc`, `.env`, `bin/`, and `.DS_Store`.

### 2. Tailwind Standalone CLI Setup & Styles
- **Downloaded Tailwind Standalone CLI:** Placed `tailwindcss-windows-x64.exe` (v3.4.17) at `bin/tailwindcss.exe`.
- **Created `tailwind.config.js`:** Configured content scanning (`./templates/**/*.html`, `./static/js/**/*.js`), brand color tokens (`obsidian`, `hull`, `terminal`, `solar-gold`, `champagne`, `eridian-bronze`, `ivory`, `paper`, `tau-emerald`, `xenonite-blue`, `astrophage`, `orrery`), custom font families (`Unbounded`, `JetBrains Mono`, `Inter`), and shadow utilities (`gold-glow`, `crimson-glow`).
- **Created `static/css/input.css` & compiled `static/css/output.css`:**
  - Base `#07080B` / `#F4EFE4` theme and `--sat` / `--sab` safe-area variables.
  - `.safe-story-shell` safe-area padding (`env(safe-area-inset-top)`, `env(safe-area-inset-bottom)`).
  - Template-specific CSS helpers: `.orbital-rings-bg`, `.serrated-paper` (sawtooth receipt edges), `.star-twinkle` / `.star-twinkle-slow`, `.sunburst-bg`, `.tau-scroll`, and `.is-exporting [data-export-hide="true"]`.

### 3. Supabase PostgreSQL Schema & Storage Configuration
- **Created `schema.sql`:**
  - Enabled `pgcrypto`.
  - Created `public.wrappeds` with unique `slug`, case-insensitive unique index `wrappeds_recipient_label_lower_idx` on `lower(recipient_label)`, `unlock_local_dt <= '2027-01-15T23:59:59'` check, `status IN ('draft', 'locked', 'unlocked')`, `slides_json`, `video_url`, `closing_letter` (`<= 2000` chars check), `music_track`, and `unlocked_at`.
  - Created `public.otp_challenges` with `scope`, `email_hash`, `code_hash`, `attempts` (`0..5` check), `expires_at` (`now() + 10 minutes`), and `otp_challenges_scope_created_idx` index for 15-minute rate-limit checks.
  - Created `public.reply_letters` with unique `wrapped_id` FK (`ON DELETE CASCADE`) enforcing max 1 reply per Wrapped.
  - Enabled Row-Level Security (RLS) on all three tables.
  - Configured `storage.buckets` insert/update (`48 MB` file size limit, allowed MIME types `image/webp`, `image/jpeg`, `video/mp4`, `video/quicktime`) and public-read `SELECT` policy on `storage.objects`.
- **Created `supabase_cors.json`:** Documented CORS rules (`GET`, `PUT`, `HEAD`, `OPTIONS`, `AllowedHeaders: ["*"]`) for browser direct-to-Supabase Signed Upload URLs and `html-to-image` `crossorigin="anonymous"` exports.

### 4. Backend Modules (`db.py`, `storage.py`, `emailer.py`, `main.py`)
- **Created `db.py`:**
  - `.env` auto-loading via `python-dotenv`.
  - `HARD_CUTOFF_LOCAL_DT = "2027-01-15T23:59:59"` and `MUSIC_TRACKS` registry (`none`, `tau-ceti-drift`, `petrova-glow`, `eridian-chords`, `solar-orbit`).
  - `sha256_hex()`, `get_sender_default()`, `is_supabase_configured()`, `get_supabase()`, `get_wrapped_by_slug()`, and `get_demo_wrapped()` (supporting `?cards=` filtering for local preview verification).
- **Created `storage.py`:**
  - `get_bucket_name()`, `create_signed_upload_url()` (for browser direct `PUT` uploads), and `wipe_all_storage_objects()`.
- **Created `emailer.py`:**
  - Gmail SMTP SSL (`smtp.gmail.com:465`) helpers: `_smtp_send()`, `send_otp_email()`, `send_unlock_alert()`, and `send_reply_alert()`.
- **Created `main.py`:**
  - Mounted `/static` and initialized Jinja2 templates (`templates/`).
  - Implemented `GET /health`, `GET /` (redirects to `/admin/preview/demo`), and `GET /admin/preview/{slug}` (renders all slides + Act 2/Act 3 in `templates/preview.html`, bypassing countdown/OTP/desktop-blocker for QA).

### 5. Base, Preview & All 9 Card/Terminal Templates + Demo Assets
- **Created `templates/base.html`:** Loaded Google Fonts (`Unbounded`, `JetBrains Mono`, `Inter`) and `/static/css/output.css`.
- **Created `templates/cards/_chrome.html`:** Shared `story_top_bar` macro (segmented Solar Gold progress bars, `HUMAN WRAPPED // 2026`, `Save PNG` button with `data-export-hide="true"`, slide counter) and `slide_one_cue` macro (`Tap or swipe →` on Slide 1).
- **Created Act 1 Templates (`templates/cards/card_1.html` .. `card_7.html`):**
  - `card_1.html`: **This Year Defines** (`THIS YEAR DEFINES`, `LOG 01 // TAU CETI TELEMETRY`, `#FFE299` display answer, `PETROVA LINE • 25.984 μm`, concentric gold/emerald rings + radial degree ticks + corner crosshairs).
  - `card_2.html`: **Our Core Memory** (Hull Carbon vinyl sleeve, peeking gold vinyl disc, unobstructed `4:5` photo frame with `crossorigin="anonymous"`, `OUR CORE MEMORY` + caption).
  - `card_3.html`: **Hail Mary Log 2026** (serrated `#F5EFE2` paper printout over Astrophage crimson/gold bokeh, `LOG 01`..`LOG 07` entries, barcode & timestamp footer).
  - `card_4.html`: **Peak Chaos** (double-bordered brushed gold trading card, `SPECIMEN // 2026`, fixed `PEAK CHAOS` badge, `4:5` photo window, caption plaque).
  - `card_5.html`: **Something You Did That Mattered** (top/bottom Solar Gold & Glacier Blue Eridian harmonic waves, `ERIDIAN ACOUSTIC LOG // WHAT MATTERED`, oversized gold quotes).
  - `card_6.html`: **Our Unmatched Vibe** (twinkling 4-point starfield, `-2deg` tilted `4:5` postcard frame, `TAU CETI • 11.9 LY` orbital postmark stamp, `OUR UNMATCHED VIBE` + caption).
  - `card_7.html`: **Your 2026 Superlative** (radial Solar Gold & Obsidian sunburst, `2026 OFFICIAL COMMENDATION`, award title, `CERTIFIED BY {{ wrapped.sender_name | upper }}`).
- **Created Act 2 & Act 3 Templates:**
  - `card_8.html`: **Personal Video Transmission** (Airlock Cinema Viewport with gold corner brackets, `● TRANSMISSION` badge, `9:16` `<video controls playsinline preload="metadata">` with `data-swipe-ignore="true"`, `↓ SAVE VIDEO` link with `?download=human-wrapped-2026.mp4`, and `OPEN FINAL BRIEFING →` button).
  - `closing_letter.html`: **Tau Ceti Deep-Space Crew Briefing Terminal** (double `1px` Solar Gold border, `PRIORITY DISPATCH // TAU CETI ORBIT`, audio track label + `🔊 / 🔇` toggle, isolated scrollable letter body `tau-scroll`, dynamic `— {{ wrapped.sender_name }}` signature, pinned `WRITE A LETTER BACK` button).
- **Created `templates/preview.html`:** Implemented `390×844` desktop preview frame (full-screen on mobile), Prev/Next controls, quick `01·T1` slide jump buttons, tap/swipe/keyboard navigation with gesture isolation (`data-swipe-ignore="true"`), and gesture-triggered Act 3 `<audio>` playback + mute toggle.
- **Generated static placeholder assets & audio directory:** Created `static/images/demo-photo.png` (`540×675`, `4:5`), `static/images/og-preview.png` (`600×315`), and `static/audio/` directory.

---

## [Phase 2] Viewport Fit & Non-Scrollable Frame Fix
- **Updated `static/css/input.css` (and recompiled `static/css/output.css`):**
  - Changed `.safe-story-shell` from `height: 100dvh` to `height: 100%` so slides never force overflow beyond their parent frame.
  - Added `.story-slide-container` (`container-type: size`), `.photo-frame-4x5` (`width: min(100%, 280px, 35cqh)`), and `.photo-frame-4x5-wide` (`width: min(100%, 296px, 36cqh)`).
- **Updated `templates/base.html`:** Added `{% block body_class %}` so story/preview pages can lock body height and overflow.
- **Updated `templates/preview.html`:**
  - Locked page body and outer layout to `h-[100dvh] overflow-hidden` so nothing outside the closing letter scrolls.
  - Wrapped `#story-viewport` in `#desktop-frame-slot` with `fitDesktopFrame()` scaling (`Math.min(1, availW / 390, availH / 844)`) on `load` and `resize` so the `390×844` frame fits any desktop/laptop viewport without page scrollbars.
  - Added `story-slide-container` and `overflow-hidden` to each `[data-slide-wrapper]`, plus an `OPEN FINAL BRIEFING →` button overlay on the penultimate slide when Template 8 is omitted.
- **Updated `card_2.html`, `card_3.html`, `card_4.html`, `card_6.html`, `card_8.html`:**
  - Applied `.photo-frame-4x5` / `.photo-frame-4x5-wide` to `4:5` photo cards, tightened `LOG 01..07` spacing in `card_3.html`, and fixed `card_8.html` video box sizing (`flex-1 min-h-0 overflow-hidden`, `w-full h-full object-contain`) so every card fits 100% inside the frame without scrolling.

---

## [Phase 3] Template 5, Template 7 & Template 8 Visual Enhancements
- **Updated `templates/cards/card_5.html`:** Added `- ASTRO-NOT` attribution line below the closing quote.
- **Updated `templates/cards/card_7.html`:**
  - Added 5 Solar Gold / Champagne / Eridian Bronze stars arranged in a curved tiara arc above the central award box.
  - Added a row of 5 Eridian musical-language note SVGs (`Xenonite Blue`, `Solar Gold`, `Champagne`) underneath the award box.
- **Updated `templates/cards/card_8.html`, `static/css/input.css`, `static/css/output.css`, and `templates/preview.html`:**
  - Removed the clipped `INCOMING TRANSMISSION //` prefix from the header (kept `FROM {{ wrapped.sender_name | upper }}`).
  - Added a black intro screen (`[data-transmission-intro="true"]`) inside the video viewport displaying `Transmission incoming ...` blinking 3 times via `blinkThreeTimes` keyframes (`2.4s`) before hiding/revealing and starting video playback (also supports tap-to-skip and resets cleanly when revisiting Slide 8).

---

## [Phase 4] Supabase Project & Bucket Alignment
- **Updated `.env.example`, `schema.sql`, `storage.py`, and `supabase_cors.json`:**
  - Renamed all bucket references from `human-wrapped-media` to **`wrapped2026`** and documented Supabase project name **`humanWrapped`** (including `storage.buckets` insert, `Public read wrapped2026` policy, `storage.get_bucket_name()` fallback, and CORS config).

---

## [Phase 5] Workspace Terminal `.env` Auto-Loading
- **Created `.vscode/settings.json`:** Enabled `"python.terminal.useEnvFile": true` so integrated Python terminals automatically load `.env` variables.

---

## [Phase 6] Slice 2 — Admin OTP Auth, Wrapped Builder & Direct `wrapped2026` Uploads
- **Extended `db.py`:**
  - Added OTP challenge helpers (`create_otp_challenge`, `verify_otp_challenge`, `OTPError`) backed by `public.otp_challenges`, generating 6-digit numeric codes, hashing both code and email via `sha256_hex()`, enforcing `10-minute` expiry, max `5` failed attempts, `30-second` resend cooldown, and max `3` requests per scope per `15 minutes`.
  - Added Supabase CRUD helpers (`list_wrappeds_with_replies`, `get_wrapped_by_id`, `is_recipient_label_taken`, `create_wrapped`, `update_wrapped`, `delete_wrapped`, `wipe_all_db_rows`) plus `HARD_CUTOFF_UTC` and `is_after_hard_cutoff()`.
- **Updated `storage.py`:** Updated `create_signed_upload_url()` to handle `signedUrl` from `storage3` while targeting bucket `wrapped2026`.
- **Extended `main.py`:**
  - Implemented `itsdangerous` signed `HttpOnly`, `SameSite=Lax` admin cookie (`hw_admin_session`, `Secure` set dynamically for HTTPS and `False` on local HTTP).
  - Protected `/admin`, `/admin/preview/{slug}`, and `/api/admin/*` behind admin session dependencies (`require_admin_page`, `require_admin_api`), redirecting unauthenticated page requests to `/admin/login` and updating `GET /` to redirect to `/admin`.
  - Added `GET /admin/login`, `POST /api/admin/otp/request`, `POST /api/admin/otp/verify`, `POST /admin/logout`.
  - Added `GET /admin`, `GET /api/admin/wrappeds`, `POST /api/admin/wrappeds`, `PUT /api/admin/wrappeds/{wrapped_id}`, `DELETE /api/admin/wrappeds/{wrapped_id}`, `POST /api/admin/uploads/sign`, and `POST /api/admin/wipe-all`.
  - Enforced server-side invariants: `lower(recipient_label)` uniqueness, `403` immutability guard when `status == 'unlocked'`, `unlock_local_dt <= '2027-01-15T23:59:59'` & post-cutoff block, `2 <= len(slides) <= 5`, unique `template_id` (`1..7`), per-template word/line/char/photo limits, static `PEAK CHAOS` badge on T4, `closing_letter <= 2,000` chars, `MUSIC_TRACKS` validation, and upload MIME/size validation (`<= 10 MB` photos, `<= 48 MB` videos).
- **Created `templates/admin_login.html` & `templates/admin.html`:** Built the Space Black / Hull Carbon / Solar Gold Admin OTP login page, Roster Dashboard (with Reply viewer modal, Preview link, 1-click Copy Link, Edit/Delete immutability states, and `WIPE 2026` confirmation modal), and 3-act Wrapped Builder.
- **Created `static/js/cropper_4x5.js` & `static/js/admin_builder.js`:** Implemented the interactive `300×375` `4:5` crop/pan/zoom modal (`1.0x–3.0x` slider + scroll wheel, clamped drag pan, `1080×1350` WebP `0.88` offscreen canvas bake with JPEG fallback, in-session `Re-adjust Crop` vs. saved-draft `Replace & Re-crop Photo`, direct signed-URL `PUT` upload), client-side Act 2 video validator (`30s–120s`, `<= 48 MB`, `MP4`/`MOV`, direct `PUT` upload with progress bar), and live builder counters.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`532ms`).

---

## [Phase 7] Supabase `service_role` Grants & API JSON Error Surfacing
- **Updated `schema.sql`:** Added `REVOKE ALL ON TABLE public.wrappeds, public.otp_challenges, public.reply_letters FROM anon, authenticated;`, `GRANT USAGE ON SCHEMA public TO service_role;`, and `GRANT ALL PRIVILEGES ON TABLE public.wrappeds, public.otp_challenges, public.reply_letters TO service_role;` to resolve PostgREST `42501 permission denied for table otp_challenges`.
- **Updated `main.py`:** Added `_unhandled_exception_handler` so unexpected exceptions on `/api/*` routes return JSON `{"detail": "Server error: ..."}` instead of plain-text `Internal Server Error`.
- **Updated `templates/admin_login.html`:** Added `safeJson(res)` parsing so non-JSON `500` responses show the server `detail` message instead of misreporting a `"Network error"`.

---

## [Phase 8] Slice 3 — Recipient Route `/w/{slug}`, Viewport Guards, Teaser & Server-Validated OTP Gate
- **Extended `db.py`:** Added atomic `claim_or_verify_wrapped_recipient(wrapped_id, email_hash)` using conditional update (`claimed_email_hash IS NULL`) so the first verified email binds `claimed_email_hash`, sets `status = 'unlocked'`, and records `unlocked_at` (`first_unlock=True`); same-user re-entry returns `first_unlock=False` without modifying `unlocked_at`; different email hashes raise `OTPError(403)`.
- **Extended `main.py`:**
  - Added `_validate_recipient_local_unlock()` enforcing `-720 <= utc_offset_minutes <= 840` (`UTC-12` to `UTC+14`) and validating `recipient_local_now >= unlock_local_dt`.
  - Added `itsdangerous` signed `HttpOnly`, `SameSite=Lax` recipient session cookie (`hw_recipient_session`, dynamic `Secure` on HTTPS).
  - Added `GET /w/{slug}` (404 `not_found.html` on missing/draft, full Open Graph metadata with absolute `/static/images/og-preview.png`, authenticated placeholder `unlocked_stub.html` when verified, otherwise `teaser.html`), `POST /w/{slug}/logout`, `POST /api/w/{slug}/otp/request`, and `POST /api/w/{slug}/otp/verify` (with single-fire `send_unlock_alert` on `first_unlock=True` wrapped in non-blocking error handling).
- **Created `templates/partials/viewport_guards.html` & `static/js/qr_code.js`:**
  - Included only on `/w/{slug}` routes (excluded from `/admin` and `/admin/preview/{slug}`).
  - Desktop QR blocker (`navigator.maxTouchPoints === 0 && window.innerWidth > 1024`) with pure-JS client-side `<canvas>` QR generator encoding `window.location.href` (no external API).
  - Landscape rotation lock overlay (`"Rotate back to portrait"`) for mobile/tablet landscape viewports.
  - Dismissible top banner for WhatsApp/Instagram/Facebook/Line in-app webviews (`"Open in Safari or Chrome for best audio & downloads."`), respecting `env(safe-area-inset-top)`.
- **Created `templates/teaser.html`, `templates/not_found.html`, `templates/unlocked_stub.html`, & `static/js/recipient_gate.js`:**
  - Implemented Space Black / Solar Gold teaser with `"{{ wrapped.sender_name }} made a 2026 Human Wrapped for you"`, live `DD : HH : MM : SS` local countdown timer, seamless transition to the Email OTP Gate (`"Use your primary personal email—this Wrapped will permanently lock to it."`), 30s resend cooldown, safe JSON error parsing, and automatic redirect to `/w/{slug}` upon verification.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`515ms`).

---

## [Phase 9] Testing Unlock Window Flexibility & Lean Engineering Rule
- **Updated `AGENTS.md`:** Added the rule to write 50x optimized and tested code with 50% less code (avoiding bloat, sharing compact helpers, and verifying every change with tests).
- **Updated `db.py`, `main.py`, `schema.sql`, `templates/admin.html`, & `static/js/admin_builder.js`:**
  - Removed the `2027-01-15` hard cutoff limit from unlock timestamp validation and creation checks (and added `ALTER TABLE public.wrappeds DROP CONSTRAINT IF EXISTS wrappeds_unlock_local_dt_check;` in `schema.sql`).
  - Replaced the hardcoded `2027-01-01T00:00` default with `local now + 5 minutes` in `openNewBuilder()` and added a **`+5m`** quick-set button next to the unlock datetime picker for fast countdown/OTP testing.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`720ms`).

---

## [Phase 10] Secrets & Sensitive Files `.gitignore` Hardening
- **Updated `.gitignore`:** Added rules for `.env`, `.env.*` (preserving `.env.example`), key/certificate formats (`*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.crt`, `*.secret`), `secrets/`, `*credentials*.json`, `*service-account*.json`, `.venv/`, `__pycache__/`, `*.py[cod]`, `bin/`, `*.exe`, `*.log`, `.vercel/`, and OS files.

---

## [Phase 11] Instant Unlock Testing Mode
- **Updated `db.py` & `main.py`:** Added `INSTANT_UNLOCK_TESTING = True` (marked to set `False` before final hosting) so `_validate_recipient_local_unlock()` and `GET /w/{slug}` (`instant_unlock: true`) allow immediate OTP unlock without waiting until midnight.
- **Updated `static/js/recipient_gate.js`:** Bypassed countdown wait and revealed `#otp-gate-panel` immediately when `gate.instant_unlock` is `true`.
- **Updated `templates/admin.html` & `static/js/admin_builder.js`:** Changed `openNewBuilder()` default unlock timestamp to `Now` (`localDatetimePlusMinutes(0)`) and added a **`Now`** quick-set button alongside **`+5m`**.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS.

---

## [Phase 12] Responsive Mobile Portrait Admin Layout (`375px–430px`)
- **Updated `templates/admin_login.html`:** Added `overflow-x-hidden` on `body`, `max-w-[95vw] sm:max-w-md`, and `flex-wrap` header padding for mobile portrait viewports.
- **Updated `templates/admin.html` & `static/js/admin_builder.js`:**
  - Added `overflow-x-hidden` on `body` and wrapped header actions cleanly for small screens.
  - Made the Roster table responsive with `overflow-x-auto`, stacked `< md` mobile cards (`block md:table-row`) with tap-friendly `px-3 py-2` buttons, and preserved desktop table columns on `md+`.
  - Collapsed the builder metadata grid to `grid-cols-1 md:grid-cols-2` (`md:col-span-2` for unlock timestamp) and ensured slide cards & `LOG 01..07` inputs shrink/wrap cleanly (`min-w-0`, `flex-wrap`).
  - Capped all three admin modals (`#cropper-modal`, `#reply-modal`, `#wipe-modal`) at `max-w-[95vw] max-h-[90dvh] overflow-y-auto`.
- **Updated `templates/admin.html` & `static/js/cropper_4x5.js`:** Added `touch-action: none` (`style="touch-action: none;"` + `viewport.style.touchAction = "none"`) and non-passive `touchmove` `preventDefault()` on the `4:5` cropper viewport to prevent page scrolling or pull-to-refresh during touch panning.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS.

---

## [Phase 13] Full Mobile Portrait Responsiveness (`360px` / `393px`) for Admin & Login
- **Updated `templates/base.html`:** Added `{% block html_class %}dark{% endblock %}` while keeping the `viewport-fit=cover` viewport meta tag intact.
- **Updated `templates/admin_login.html`:** Locked `html`, `body`, and root `<main>` to `w-full max-w-full overflow-x-hidden`, scaled the `Unbounded` heading (`text-xl sm:text-2xl md:text-3xl`), added `min-w-0` / `break-words`, and used `min-h-[44px]` buttons.
- **Updated `templates/admin.html` & `static/js/admin_builder.js`:**
  - Locked `html`, `body`, and root wrapper to `w-full max-w-full overflow-x-hidden` with `min-w-0` across flex/grid containers and `break-words`/`break-all` on slugs and URLs.
  - Replaced the `< md` HTML table layout with dedicated stacked vertical cards (`#wrappeds-mobile-cards`, `block md:hidden`) and kept the table strictly for `md:` and up (`hidden md:block`), sharing one `handleRosterClick` delegation handler.
  - Collapsed multi-column builder metadata, slide selector, Act 2, Act 3, and save controls to `grid-cols-1 md:grid-cols-2` with `w-full` inputs and `min-h-[44px]` tap targets.
  - Capped all modals (`#cropper-modal`, `#reply-modal`, `#wipe-modal`) at `w-[calc(100vw-1.5rem)] max-w-lg max-h-[90dvh] overflow-y-auto`.
- **Updated `templates/admin.html` & `static/js/cropper_4x5.js`:** Sized the `4:5` cropper viewport to `w-[min(300px,calc(100vw-4.5rem))] aspect-[4/5]` with `touch-action: none` and scaled pointer drag deltas by `VIEW_W / viewport.clientWidth` for accurate touch panning on `360px` screens.
- **Recompiled `static/css/output.css`:** Compiled and verified all new responsive classes in `output.css`.

---

## [Phase 14] Static Asset Cache-Busting & Layout Polish
- **Updated `main.py`:** Added `asset_url()` Jinja global appending `?v=<mtime>` to `/static/css/*` and `/static/js/*` URLs so browsers never serve stale cached stylesheets or scripts across updates.
- **Updated `templates/base.html`, `templates/admin.html`, `templates/teaser.html`, & `templates/partials/viewport_guards.html`:** Switched CSS and JS references to `asset_url(...)` and removed conflicting `max-w-full` overrides on `max-w-7xl` containers in `admin.html`.

---

## [Phase 15] Slice 4 — Full Recipient Viewer, PNG/Video Exports, Audio, Reply Letter & Vercel Config
- **Extended `db.py`:** Added `get_reply_by_wrapped_id(wrapped_id)` and `create_reply_letter(wrapped_id, author_name, body)` backed by `public.reply_letters` with clean `409` conflict handling on duplicate replies.
- **Extended `main.py` & deleted `templates/unlocked_stub.html`:**
  - Updated `GET /w/{slug}` to render `templates/viewer.html` for verified recipients with `wrapped`, `existing_reply`, `music_track_info`, and `is_after_cutoff`.
  - Added `GET /w/{slug}/reply` (authenticated via `hw_recipient_session`, read-only view for existing replies or post-cutoff, otherwise Reply Letter composer) and `POST /api/w/{slug}/reply` (cutoff check, validation, unique constraint `409`, non-blocking `emailer.send_reply_alert`).
- **Created `templates/viewer.html` & `static/js/story_viewer.js`:**
  - Built full-bleed `100dvh` 3-act story viewer including `templates/partials/viewport_guards.html`, all Act 1 cards (`card_1..7`), optional Act 2 (`card_8.html` with 3-blink `Transmission incoming ...` intro and safe `?`/`&download=human-wrapped-2026.mp4` link), and Act 3 (`closing_letter.html`).
  - Implemented manual tap & horizontal swipe navigation strictly isolated from `[data-swipe-ignore="true"]`, `.tau-scroll`, `<video>`, `<audio>`, `<button>`, and `<a>`.
  - Wired synchronous gesture-unlocked `<audio loop>` playback on `OPEN FINAL BRIEFING →`, header `🔊 / 🔇` toggle, dynamic Act 3 reply CTA (`WRITE A LETTER BACK` / `LETTER TRANSMITTED — VIEW REPLY` / cutoff state), and `html-to-image@1.11.3` PNG export (`.is-exporting` toggle in `finally`, WebKit warm-up pass, Web Share API with `<a download>` fallback).
- **Created `templates/reply.html`:** Implemented the Tau Ceti Deep-Space Crew Briefing Terminal Reply Letter composer (unlimited body with live word counter), confirmation view, and cutoff notice.
- **Created `.python-version` & `vercel.json`:** Pinned Python `3.12` and added minimal Vercel function config (`maxDuration: 30` on `main.py`) without deprecated `builds`/`routes` syntax.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`503ms`).

---

## [Phase 16] Single Looping Ambient Track (`moment.mp3`)
- **Updated `db.py` & `main.py`:** Replaced the multi-track `MUSIC_TRACKS` options with `DEFAULT_MUSIC_TRACK = "moment"` (`label: "Moment"`, `file: "/static/audio/moment.mp3"`), always resolving and looping `/static/audio/moment.mp3` in `_validate_wrapped_payload()` and `_enrich_wrapped()`.
- **Updated `templates/admin.html` & `static/js/admin_builder.js`:** Removed the track dropdown selector (`#b-music-track`), displaying a fixed `Moment — Looping MP3` readout and submitting `music_track: "moment"`.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS.

---

## [Phase 17] Continuous Looping Audio Across All Slides & Video/Exit Pause
- **Created `static/js/ambient_audio.js`:** Unified audio controller that loops `/static/audio/moment.mp3` continuously across all slides (`1..N`) and `/w/{slug}/reply`, unlocks automatically on the first user interaction if initial autoplay is blocked, pauses automatically while any Act 2 `<video>` plays (`play`/`playing`) and resumes when `<video>` pauses/ends or slides change, pauses on `visibilitychange` (`hidden`) / `pagehide` when leaving the browser/site, and syncs position & mute state via `sessionStorage` (`hw_audio_time`, `hw_audio_muted`).
- **Updated `templates/cards/_chrome.html`, `templates/viewer.html`, `static/js/story_viewer.js`, `templates/preview.html`, & `templates/reply.html`:** Wired `AmbientAudio.init()` and added a compact top-bar `🔊 / 🔇` mute toggle (`data-export-hide="true"`) across Slides 1–8 and `/w/{slug}/reply` while keeping Act 3's header toggle synced and removing duplicated audio logic.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`w-6 h-6` etc.) and verified `static/audio/moment.mp3` (`2,772,108` bytes) serves `200 OK`.

---

## [Phase 18] Early OTP Pre-Registration, Magic-Link Entry & Scheduled Unlock Email Dispatcher
- **Updated `requirements.txt`:** Added `cryptography>=43.0.0`.
- **Updated `schema.sql`:** Added nullable `pending_email_enc TEXT`, `unlock_utc_at TIMESTAMPTZ`, and `unlock_email_sent_at TIMESTAMPTZ` columns to `public.wrappeds` plus idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` migration SQL and `wrappeds_pending_unlock_idx` index.
- **Updated `db.py`:**
  - Added deterministic Fernet encryption helpers (`encrypt_email`, `decrypt_email`) derived from `SESSION_SECRET` (`SHA-256` + base64url).
  - Added `pre_register_or_unlock_wrapped()`, `finalize_magic_link_unlock()`, `get_pending_unlock_dispatches()`, `mark_unlock_email_sent()`, and `parse_iso_utc()`.
- **Updated `emailer.py`:** Added HTML support to `_smtp_send()` and implemented `send_unlocked_link_email(to_email, sender_name, magic_url)` with Gold & Black HTML styling and plain-text fallback.
- **Updated `main.py`:**
  - Enabled early OTP verification before `unlock_local_dt` (`POST /api/w/{slug}/otp/request` and `POST /api/w/{slug}/otp/verify`), computing `unlock_utc_at = parse(unlock_local_dt) - timedelta(minutes=utc_offset_minutes)`.
  - Pre-registered users before `unlock_utc_at` keep `status = 'locked'`, store `pending_email_enc` + `unlock_utc_at`, and receive `hw_recipient_session`; users past `unlock_utc_at` unlock immediately, trigger the one-time Admin Unlock Alert, and receive a confirmation email with their direct magic link.
  - Added `?unlock_token=<signed>` magic-link verification on `GET /w/{slug}` (setting `hw_recipient_session`, transitioning to `unlocked` + firing one-time Admin Unlock Alert, and redirecting `302` without the token) and prevented rendering `viewer.html` before `unlock_utc_at` (unless `INSTANT_UNLOCK_TESTING = True`).
  - Added `GET`/`POST /api/cron/dispatch-unlocks` authenticated via `X-Cron-Secret` or `Authorization: Bearer <CRON_SECRET>`, decrypting `pending_email_enc`, minting signed `unlock_token` links (`PUBLIC_BASE_URL` or request origin), sending via Gmail SMTP, clearing `pending_email_enc`, setting `unlock_email_sent_at`, and returning `{"dispatched": N, "failed": M}`.
- **Updated `templates/teaser.html` & `static/js/recipient_gate.js`:** Added the **"Transmission Armed"** panel (`"We'll email your unlocked link as soon as your timer hits zero."`) and early OTP pre-registration UI alongside the ticking countdown.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS (`499ms`).

---

## [Phase 19] Default `+5m` Testing Unlock Window
- **Updated `static/js/admin_builder.js` & `templates/admin.html`:** Changed `openNewBuilder()` default unlock timestamp from `Now` (`0` min) back to **5 minutes from now** (`localDatetimePlusMinutes(5)`) and updated the field hint (`Defaults to +5m from now • Click Now for immediate unlock`).
- **Updated `db.py`:** Set `INSTANT_UNLOCK_TESTING = False` so `+5m` Wrappeds run the live 5-minute countdown & early OTP pre-registration flow, while clicking **Now** still creates an immediately unlockable Wrapped.
- **Recompiled `static/css/output.css`:** Compiled updated Tailwind CSS.

---

## [Phase 20] Guaranteed Unlock Email Delivery on Auto-Reload & Local Polling
- **Updated `main.py`:**
  - Fixed `GET /w/{slug}` auto-unlock (when a pre-registered tab reloads right as the timer hits zero) to decrypt `pending_email_enc`, send `send_unlocked_link_email()`, and call `mark_unlock_email_sent()` before `finalize_magic_link_unlock()` clears `pending_email_enc`.
  - Extracted shared `_send_and_mark_unlock_email()` and `_dispatch_due_unlocks()` helpers used by `/api/cron/dispatch-unlocks` and a local-only `lifespan` background poller (`15s` interval when `VERCEL` env var is unset) so scheduled unlock emails deliver automatically during local `uvicorn` testing even if the browser tab is closed.

---

## [Phase 21] GitHub `README.md` & Full Codebase Audit
- **Created `README.md`:** Documented project overview, tech stack, complete folder structure, end-to-end architecture (Admin OTP, early pre-registration, scheduled magic-link dispatch, 3-act viewer, PNG/video exports, Reply Letter), Supabase setup, local development, and Vercel deployment instructions.

---

## [Phase 22] Storage Wipe Fix, Batch SMTP & Code Deduplication
- **Fixed `storage.py` (`wipe_all_storage_objects`):** Replaced 2-level folder listing with a recursive BFS queue so 3-level media paths (`{prefix}/{kind}/{uuid}.{ext}`) at any depth are collected and deleted in batches of 100.
- **Optimized `emailer.py` & `main.py`:** Added `smtp_batch_session()` (`ContextVar`) so multi-recipient `_dispatch_due_unlocks()` runs reuse one `SMTP_SSL` connection without changing `send_unlocked_link_email()`'s signature.
- **Deduplicated JS (`static/js/ui_helpers.js`, `story_viewer.js`, `preview.html`, `admin_login.html`, `recipient_gate.js`, `reply.html`):**
  - Extracted `UIHelpers` (`safeJson`, `setStatus`, `startCooldown`) into `static/js/ui_helpers.js` across login, teaser gate, and reply composer.
  - Exported `window.initStoryDeck()` from `static/js/story_viewer.js` and reused it in `templates/preview.html`, removing ~140 lines of duplicated slide/intro/swipe/keyboard JS.
- **Cleaned `db.py` & `main.py`:** Removed unused `claim_or_verify_wrapped_recipient()` and `_is_valid_email_format()`, and consolidated `_require_live_wrapped()` and `_require_valid_email()`.
- **Updated `README.md` & recompiled `static/css/output.css`:** Added `ui_helpers.js` to the folder tree and verified full end-to-end regression suite.

---

## [Phase 23] `README.md` Sanitization & Optimization Docs
- **Updated `README.md`:**
  - Replaced environment-specific bucket names, sample URLs, emails, and local `file:///` paths with `<placeholders>` (`<your-supabase-bucket>`, `<your-supabase-url>`, `<your-service-role-key>`, `<your-gmail-address>`, `<your-google-app-password>`, `<your-admin-email>`, `<your-sender-name>`, `<your-64-char-session-secret>`, `<your-cron-secret>`, `<your-public-base-url>`, `<your-vercel-app-url>`) and relative GitHub links (`schema.sql`, `supabase_cors.json`, `.gitignore`, `.python-version`).
  - Added an **Optimization & Architecture Highlights** section documenting the recursive BFS bucket wipe (`storage.py`), pooled `smtp_batch_session()` connection reuse (`emailer.py`), shared `UIHelpers` & `initStoryDeck()` frontend modules (`static/js/ui_helpers.js`, `static/js/story_viewer.js`), and consolidated `_require_live_wrapped()` / `_require_valid_email()` route guards (`main.py`).
  - Verified with `Select-String` that zero sensitive bucket/project/email/local-path literals remain in `README.md`.

---

## [Phase 24] `.gitignore` Cleanup & Untracking Internal/Misc Files
- **Updated `.gitignore`:**
  - Changed `.vscode/*` + `!.vscode/settings.json` to `.vscode/` (plus `*.swp`, `*.swo`, `*~`).
  - Added `PRD.md`, `AGENTS.md`, `CROPPER.md`, `TEMPLATES.md`, and `change.md` to `.gitignore`.
- **Untracked from Git index (`git rm --cached`):** Removed `.vscode/settings.json`, `PRD.md`, `AGENTS.md`, `CROPPER.md`, `TEMPLATES.md`, and `change.md` from version control while keeping them on disk locally.

---

## [Phase 25] GitHub Actions Scheduled Unlock Dispatcher
- **Created `.github/workflows/dispatch-unlocks.yml`:**
  - Runs every `5` minutes (`*/5 * * * *`) and supports manual `workflow_dispatch` triggers.
  - Sends `POST /api/cron/dispatch-unlocks` to `vars.PUBLIC_BASE_URL` (defaulting to `https://human-wrapped.vercel.app`) with `X-Cron-Secret: ${{ secrets.CRON_SECRET }}`, `concurrency` guard, and `2`-minute job timeout.

---

## [Phase 26] 5-Minute Unlock Window Gate & Cron-Only OTP Dispatch
- **Created `.env.example`:** Included all required environment variables including `CRON_SECRET` and `PUBLIC_BASE_URL` placeholders.
- **Updated `schema.sql` & `db.py`:**
  - Added `pending_otp_hash TEXT` and `pending_otp_expires_at TIMESTAMPTZ` columns + idempotent `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` migration SQL to `public.wrappeds`.
  - Replaced legacy magic-link dispatch helpers with atomic `claim_due_pending_unlock_dispatches(window_minutes=5)`, `finalize_cron_otp_dispatch()`, `verify_recipient_code()`, and `finalize_unlocked_wrapped()`. Kept `INSTANT_UNLOCK_TESTING = False`.
- **Removed "wrapped is ready" emails (`emailer.py`, `main.py`):**
  - Removed `send_unlocked_link_email()` and `?unlock_token=` auto-email paths; cron dispatches ONLY a fresh 6-digit OTP (`send_otp_email()`) within `unlock_utc_at <= now(UTC) + 5 minutes` and clears `pending_email_enc` immediately.
- **Enforced 5-minute window (`templates/teaser.html`, `static/js/recipient_gate.js`, `main.py`):**
  - Client hides OTP gate whenever `remaining_ms > 5 * 60 * 1000` and reveals it when `remaining_ms <= 5 * 60 * 1000` or `Date.now() >= unlock_target_ms`.
  - Server enforces `recipient_local_now >= unlock_local_dt - timedelta(minutes=5)` via `_enforce_recipient_otp_window()` on `/api/w/{slug}/otp/request` and `/verify`.
  - Armed state shows `"Armed — OTP will be dispatched within 5 minutes of unlock."` with option to enter an already-dispatched 6-digit code.
- **Recompiled `static/css/output.css`** via `bin/tailwindcss.exe` (`Done in 951ms`) and verified end-to-end mocked `TestClient` suite.

---

## [Phase 27] Simplified Global Unlock Flow & Sub-Second OTP Verify
- **Updated `schema.sql` & `db.py`:** Added `otp_challenges_scope_email_created_idx` and `verify_and_consume_otp()` PostgreSQL RPC (1-round-trip OTP verification), `save_pre_countdown_email()`, `claim_single_pending_dispatch()`, `claim_and_unlock_wrapped()`, and `make_pre_registered_otp_hash()`.
- **Updated `emailer.py` & `main.py`:**
  - Added `send_pre_registered_unlock_email()` (6-digit OTP + 1-click `?unlock_token=` link at `00:00`), `POST /api/w/{slug}/register`, and `POST /api/w/{slug}/dispatch-ready`.
  - Kept post-countdown `/otp/request` strictly OTP-only (no link).
  - Moved `send_unlock_alert` and `dispatch-ready` email sending to FastAPI `BackgroundTasks` and cut `SMTP_SSL` timeout to `8s` to eliminate `15–20s` verify latency.
- **Updated `templates/teaser.html`, `static/js/recipient_gate.js` & recompiled `static/css/output.css` (`Done in 377ms`).**
- **Verified:** Mocked `TestClient` suite passed (`ALL_VERIFICATION_CHECKS_PASSED`).

---

## [Phase 28] Reliable Ambient Audio Startup & Autoplay Fallback Fix
- **Updated `static/js/ambient_audio.js`:**
  - Replaced `touchstart`/`pointerdown` with valid iOS/Android user-activation gestures (`click`, `touchend`, `pointerup`, `keydown`), plus `canplay` and `pageshow` retries so buffered MP3 playback starts reliably without switching tabs or refreshing.
  - Tracked `NotAllowedError` browser autoplay blocks accurately: shows `🔇` and a non-blocking `♪ Tap for sound` pill (`#hw-sound-prompt`, ignored by PNG export & swipe handlers) until playback starts (`playing` event), and fixed first-click on `[data-audio-toggle]` to unmute/play instead of inverting into mute.
  - Applied saved `currentTime` cleanly before playback (`applySavedTimeIfReady`) so seeking on `loadedmetadata` doesn't stall cold audio loads.
- **Recompiled `static/css/output.css`** (`Done in 383ms`).

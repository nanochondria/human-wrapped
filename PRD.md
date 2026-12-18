# PRD.md — Human Wrapped (2026 Edition)

## 1. Product Overview
**Human Wrapped (2026 Edition)** is a mobile-first, 3-act interactive New Year's story experience combining **Spotify Wrapped 2026** card mechanics with a **Gold & Black *Project Hail Mary* deep-space cinema aesthetic**. A single creator builds personalized Wrappeds through a desktop Admin Portal and shares private links (`/w/<slug>`). Each link displays a live countdown until the recipient's local clock reaches the target unlock time, unlocks via a privacy-preserving one-time Email OTP (storing zero plain-text emails), and concludes with a Tau Ceti Deep-Space Crew Briefing closing letter and an optional reply letter.

---

## 2. Tech Stack & Hosting
* **Backend Framework:** Python 3.12+ with FastAPI
* **Frontend & Styling:** Server-rendered Jinja2 HTML templates, Tailwind CSS (compiled via Tailwind Standalone CLI to `static/css/output.css`—no Node.js or React build pipeline), and lightweight Vanilla JS
* **Database & Media Storage:** Supabase (Free Tier — PostgreSQL database + Storage buckets for `4:5` cropped photos, `30s–120s` vertical videos, and 3–4 built-in MP3 audio tracks)
* **Direct Media Uploads:** Browser uploads photos and videos directly to Supabase Storage using short-lived **Supabase Signed Upload URLs** minted by FastAPI (bypassing Vercel's 4.5 MB serverless request payload limit)
* **Transactional Email:** Python `smtplib` via **Gmail SMTP** (`smtp.gmail.com`, port `465` SSL or `587` STARTTLS) authenticated with `GMAIL_USER` and a Google **App Password** (`GMAIL_APP_PASSWORD`, requires 2-Step Verification; no custom domain DNS setup required)
* **Hosting & Deployment:** Vercel (Free Tier — Python serverless runtime + static assets)

---

## 3. Platform, Viewport & Mobile Compatibility Rules
1. **Desktop Admin Portal (`/admin`):**
   * Desktop-optimized dashboard for creating, editing/deleting (while locked), previewing, and tracking Wrappeds and Reply Letters.
   * Dashboard tracks each friend's display label, status (`Draft`, `Locked / Countdown Active`, `Unlocked`), target unlock time, Reply Letter status (`None` / `View Reply`), a **Preview** link, and a 1-click **Copy Link** button.
   * **Admin QA Preview (`/admin/preview/<slug>`):** Authenticated route bypassing the countdown timer, OTP gate, and desktop blocker (rendered inside a `390×844` frame on desktop or full-screen on the creator's own phone) so every Wrapped can be verified end-to-end before sharing links.
2. **Mobile & Tablet Portrait-Only Viewer (`/w/<slug>`):**
   * **Desktop Blocker:** Non-touch devices (`navigator.maxTouchPoints === 0`) with viewport width `> 1024px` are blocked from viewing slides and instead see a *"Scan QR code on your phone or tablet"* screen with an auto-generated QR code for `/w/<slug>`.
   * **Portrait Orientation Lock:** On phones and tablets, rotating into landscape displays a full-screen *"Rotate back to portrait"* overlay until returned to portrait.
   * **iOS & Android Safe Areas:** Root viewer applies `env(safe-area-inset-top)` and `env(safe-area-inset-bottom)` padding so notches, Dynamic Islands, and home indicator bars never overlap headers or footer buttons.
   * **WhatsApp Link Preview & In-App Browser Hint:** `/w/<slug>` includes Open Graph metadata (`og:title`, `og:description`, and a static gold-and-black `og:image`) for rich WhatsApp previews. If an in-app webview (e.g., WhatsApp/Instagram) is detected, a subtle dismissible banner recommends *"Open in Safari/Chrome for best audio & downloads."*

---

## 4. Access Control, Zero-Email Privacy & Timing Rules

### 4.1 Admin Authentication & Dynamic Sender Identity
* `/admin` and `/admin/preview/<slug>` are restricted strictly to the single creator email set in `ADMIN_EMAIL`.
* Protected by a 6-digit numeric Email OTP (`10-minute` expiry, maximum `5` failed attempts, `30-second` resend cooldown) persisted via an `HttpOnly`, `Secure`, `SameSite=Lax` signed session cookie.
* **Dynamic Sender Identity:** Sender name defaults to the `SENDER_NAME` environment variable (editable per Wrapped in the Admin Builder) and renders dynamically across all templates via `{{ wrapped.sender_name }}`—never hardcoded.

### 4.2 Zero-Email Privacy, Duplicate Prevention & Recipient OTP Lock
* **No Stored Plain-Text Emails:** Recipient email addresses are never stored in the database or written to server logs.
* **Duplicate Prevention:**
  * At creation time, the Admin Portal enforces case-insensitive uniqueness on `recipient_label` (`lower(recipient_label)`) to prevent accidental duplicate Wrappeds for the same friend.
  * At unlock time, each Wrapped slug binds permanently to a single `claimed_email_hash`.
* **Manual Link Sharing:** Publishing a Wrapped generates `/w/<slug>` without sending an initial invite email; the sender copies the URL and shares it manually (e.g., via WhatsApp).
* **Public Teaser & Countdown Stage:** Before unlock, anyone opening `/w/<slug>` on a mobile or tablet device sees:
  * Edition headline: *"{{ sender_name }} made a 2026 Human Wrapped for you"*
  * Live ticking countdown timer counting down to `unlock_local_dt`
* **OTP Gate, Rate Limiting & First-Claim SHA-256 Lock:**
  * Once the recipient's local clock reaches `unlock_local_dt` (validated server-side per §4.3), the screen prompts for their email address with the warning: *"Use your primary personal email—this Wrapped will permanently lock to it."*
  * `POST /api/otp/request` is rate-limited to **3 OTP emails per `slug` per 15 minutes** to protect Gmail sending quotas.
  * Submitting an email sends a **6-digit numeric OTP** (`10-minute` expiry, max `5` wrong attempts, `30-second` resend cooldown) via Gmail SMTP and discards the plain-text email immediately afterward.
  * Upon verification, the server computes `email_hash = sha256(email.strip().lower())`.
    * If `claimed_email_hash` is `NULL`: binds `claimed_email_hash`, sets `status = 'unlocked'`, records `unlocked_at = now()`, sets a signed recipient session cookie, and fires the one-time Admin Unlock Alert email.
    * **Same-User Re-Entry:** If `claimed_email_hash` already matches `email_hash` (e.g., friend switches from WhatsApp's browser to Safari/Chrome), issues a fresh recipient session cookie and grants replay access **without** re-firing the Admin Unlock Alert.
    * **Different-Email Rejection:** If `claimed_email_hash` is set and does not match `email_hash`, rejects the request with a clear locked-recipient message.

### 4.3 Smart Local Timezone Unlock & Immutability
* **Smart Local Midnight with Server Validation:** The sender selects a target local date and time via a custom date/time picker (default: `2027-01-01 00:00`, hard cap: `2027-01-15 23:59`). The countdown uses the recipient's browser local clock. When requesting an OTP, the client sends its IANA timezone / UTC offset (`tz_offset_minutes`), and FastAPI verifies against current **UTC time** that `unlock_local_dt` has elapsed within valid global timezone bounds (`UTC-12` to `UTC+14`, matching the submitted offset)—allowing friends in Australia to unlock at Australian midnight and friends in the US at US midnight while preventing trivial early clock spoofing.
* **Pre-Unlock Editability:** While `status` is `'draft'` or `'locked'`, the sender can edit any slide, photo, video, closing letter, music track, or unlock timestamp—or delete the Wrapped from `/admin`.
* **Post-Unlock Immutability:** Once `status == 'unlocked'`, the Wrapped becomes permanently immutable (all edits and deletions rejected).

### 4.4 January 15, 2027 Cutoff & Data Wipe
* After **January 15, 2027 (`2027-01-15T23:59:59` UTC-12)**, FastAPI middleware disables creating new Wrappeds and submitting Reply Letters across the app.
* Rather than running a fragile scheduled cron job for a one-time event, the Admin Portal provides a confirmation-gated **"Wipe All 2026 Data"** action (plus an equivalent CLI script) that deletes all Supabase PostgreSQL rows and Storage objects when triggered by the creator after January 15, 2027. Recipients save their keepsakes locally via the in-app download buttons beforehand.

---

## 5. The 3-Act Story Experience (`/w/<slug>`)
Navigation across slides uses **manual tap/swipe controls only** (no auto-advancing timer), accompanied by segmented Solar Gold progress bars at the top and a subtle `Tap or swipe →` cue on Slide 1.
* **Gesture Isolation:** Horizontal swipe navigation must ignore vertical scroll gestures inside Act 3's closing letter and ignore touch drags inside Act 2's `<video>` timeline scrubber.

### Act 1 — Memory Story Cards (Slides `1` to `N`, where `2 <= N <= 5`)
* **Selection & Ordering:** Sender chooses **2 to 5 distinct cards** from **Templates 1–7** (`TEMPLATES.md`). Duplicate templates are prohibited in the same Wrapped. Cards can be reordered freely prior to unlock.
* **Card-Specific Content & Media Constraints:**
  * **Templates 1, 2, 4, 6, 7:** Custom answer text strictly **`<= 10 words`**.
  * **Template 3 (`Hail Mary Log 2026`):** Dynamic list of **`2` to `7` log entries**, each strictly **`<= 45 characters`** (rejects `< 2` lines, `> 7` lines, or lines exceeding 45 chars).
  * **Template 4 (`Peak Chaos`):** Fixed `PEAK CHAOS` badge (not editable) + `<= 10 words` caption.
  * **Template 5 (`Something You Did That Mattered`):** Tribute text strictly **`<= 20 words`**.
  * **Photo-Mandatory Templates (`Templates 2, 4, 6`):** Cannot be selected without a photo (`JPG`, `PNG`, `WebP`, `<= 10 MB` raw input). Every photo passes through the interactive **`4:5` Crop, Pan & Zoom Modal** (`CROPPER.md`) and is exported as a baked `1080 × 1350 px` WebP/JPEG image before direct upload to Supabase Storage.
* **Individual Card Export (iOS & Android):** Every Act 1 slide displays a **Save Card** button rendered via `html-to-image` (with `crossorigin="anonymous"` and Supabase bucket CORS enabled). On mobile browsers supporting file sharing, invokes the native **Web Share API** (`navigator.share({ files: [pngFile] })`) for smooth *Save Image* / *Stories* export, falling back to `<a download>` where unsupported.

### Act 2 — Personal Video Transmission (Template 8, Penultimate Slide, Optional)
* Always positioned immediately after Act 1 and directly before Act 3 whenever a video is attached.
* **Upload Constraints:**
  * Uploader UI explicitly recommends **720p vertical/portrait `MP4` (H.264/AAC)** (`MP4` and `MOV` accepted; `WebM` excluded for iOS Safari compatibility).
  * Duration strictly **`30 seconds` to `120 seconds`** (`< 30s` or `> 120s` rejected client-side before requesting a signed upload URL).
  * File size strictly **`<= 48 MB`** (staying safely within Supabase Free Tier's typical 50 MB per-file limit).
* **Playback & Export (iOS & Android):** Video element uses `controls`, `playsinline`, and `preload="metadata"` so iOS Safari plays smoothly inside the Airlock frame without forced fullscreen hijacking. Includes a prominent **Save Video** (`↓ SAVE VIDEO`) link appending Supabase Storage's `?download=human-wrapped-2026.mp4` parameter to trigger native file download headers on mobile browsers.

### Act 3 — Tau Ceti Deep-Space Closing Letter & Ambient Audio (Final Slide / Slide 9)
* **Visual Aesthetic:** Unified **Tau Ceti Deep-Space Crew Briefing Terminal** (`#0B0D12` dark terminal frame, double `1px` Solar Gold border, `PRIORITY DISPATCH // TAU CETI ORBIT` header, Eridian harmonic wave dividers, and champagne-ivory `#F4EFE4` typography).
* **Closing Letter:** Long-form personal letter from the sender (**`<= 2,000 characters`**), scrollable inside the terminal viewport with a dynamic sender sign-off (`— {{ wrapped.sender_name }}`).
* **iOS/Android-Safe Ambient Audio:** Sender selects 1 of **3–4 built-in gentle MP3 tracks** (or *No Music*). Entering Act 3 uses a direct tap action (e.g., tapping *"Open Final Briefing →"* from the preceding slide) so `<audio>.play()` executes synchronously inside a user gesture and works reliably on iOS Safari and Android Chrome. A minimal, unobtrusive gold speaker icon (`🔊 / 🔇`) sits in the Act 3 header so recipients in public can mute/unmute without leaving the letter.

---

## 6. Reply Letter (`B -> A`) & Automated Admin Alerts
* **Reply Letter Composer:** Pinned at the bottom of Act 3 is a **`WRITE A LETTER BACK`** CTA button that opens a matching **Tau Ceti Crew Briefing** composer with **no character limit** (`1` reply maximum per Wrapped; recipient enters their sign-off name and message).
* **Automated Email Alerts (via Gmail SMTP to `ADMIN_EMAIL`):**
  1. **First Unlock Alert:** Fires **once** when a recipient verifies their OTP for the first time (`unlocked_at` transitions from `NULL` to a timestamp).
  2. **Reply Letter Alert:** Fires immediately when a recipient submits their Reply Letter.

---

## 7. Database Schema (Supabase PostgreSQL)

### Table: `wrappeds`
* `id` (`UUID`, Primary Key)
* `slug` (`TEXT`, Unique unguessable URL token for `/w/<slug>`)
* `recipient_label` (`TEXT`, Friend's display name on Admin Dashboard; unique index on `lower(recipient_label)`)
* `sender_name` (`TEXT`, Default from `SENDER_NAME` env var)
* `unlock_local_dt` (`TEXT`, Naive target local timestamp `YYYY-MM-DDTHH:MM:SS`, max `2027-01-15T23:59:59`)
* `status` (`TEXT`, Enum: `'draft'`, `'locked'`, `'unlocked'`)
* `claimed_email_hash` (`TEXT`, Nullable; `SHA-256` hash bound upon first OTP verification)
* `slides_json` (`JSONB`, Ordered array of 2–5 card objects storing `template_id`, `answer_text`, `log_lines`, and `photo_url`)
* `video_url` (`TEXT`, Nullable; Supabase Storage public/signed URL for Act 2 video)
* `closing_letter` (`TEXT`, Long-form closing letter, max `2,000` characters)
* `music_track` (`TEXT`, Nullable; identifier for 1 of 3–4 built-in MP3 tracks)
* `unlocked_at` (`TIMESTAMPTZ`, Nullable; UTC timestamp of first unlock)
* `created_at` (`TIMESTAMPTZ`, Default `now()`)

### Table: `otp_challenges`
* `id` (`UUID`, Primary Key)
* `scope` (`TEXT`, `'admin'` or `'wrapped:<slug>'`)
* `email_hash` (`TEXT`, `SHA-256` hash of target email)
* `code_hash` (`TEXT`, `SHA-256` hash of 6-digit OTP)
* `attempts` (`INTEGER`, Default `0`, max `5`)
* `created_at` (`TIMESTAMPTZ`, Default `now()`, used for 15-minute rate-limit checks)
* `expires_at` (`TIMESTAMPTZ`, `now() + 10 minutes`)

### Table: `reply_letters`
* `id` (`UUID`, Primary Key)
* `wrapped_id` (`UUID`, Unique Foreign Key referencing `wrappeds(id)`, enforcing 1 reply max)
* `author_name` (`TEXT`, Friend's sign-off name)
* `body` (`TEXT`, Unlimited plain-text reply letter)
* `created_at` (`TIMESTAMPTZ`, Default `now()`)
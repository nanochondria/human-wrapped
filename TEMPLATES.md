# TEMPLATES.md — Human Wrapped 2026 Visual & Template Specifications

## 1. Unified Aesthetic: Spotify Wrapped 2026 × *Project Hail Mary*
* **Primary Brand Palette:**
  * Deep Space Obsidian (`#07080B`) & Hull Carbon (`#111318`)
  * Solar Gold (`#F2B84B`), Champagne Highlight (`#FFE299`), & Eridian Bronze (`#B88228`)
  * Champagne Ivory Text (`#F4EFE4`)
* **Atmospheric Card Accents:**
  * Tau Ceti Emerald (`#38C448`) — solar nebula contour rings
  * Xenonite Glacier Blue (`#9CC3DF`) — acoustic waves & telemetry ticks
  * Astrophage Crimson (`#B8252A`) — deep-space bokeh backdrops
  * Orrery Copper (`#C97828`) — orbital postmark stamps
* **Typography (Google Fonts):**
  * Display Headlines: `Unbounded` (heavy geometric uppercase)
  * Telemetry, Timestamps & Logs: `JetBrains Mono`
  * Body & Letters: `Inter`
* **Global Card Chrome & Safe Areas:**
  * Full-bleed mobile portrait viewport (`100dvh`), respecting `env(safe-area-inset-top)` and `env(safe-area-inset-bottom)` with `24px` horizontal padding.
  * Segmented Solar Gold story progress bars across the top edge.
  * Top telemetry bar: `HUMAN WRAPPED // 2026` on the left, slide counter (`01 / 06`) on the right, and a subtle **Save PNG** icon button on Act 1 cards (hidden during PNG snapshot capture so the saved image is clean).
  * Slide 1 displays a subtle `Tap or swipe →` navigation cue along the bottom edge.
  * All photo `<img>` elements on Templates 2, 4, and 6 use `aspect-[4/5] object-cover` and `crossorigin="anonymous"` to support clean client-side PNG export.

---

## 2. Act 1 Memory Story Card Templates (`Templates 1–7`)

### Template 1 — `This Year Defines`
* **Photo Required:** `false` | **Text Limit:** `<= 10 words`
* **Visual Design:** Pitch-black `#07080B` canvas layered with concentric Solar Gold (`#F2B84B`) and Tau Ceti Emerald (`#38C448`) orbital contour rings, radial degree tick marks, and gold corner crosshairs.
* **Layout & Copy (Exact Vertical Order):**
  1. Bold primary heading (top): **`THIS YEAR DEFINES`**
  2. Monospace mission sub-tag directly underneath: `LOG 01 // TAU CETI TELEMETRY`
  3. Centerpiece: Oversized `#FFE299` `Unbounded` display answer (`<= 10 words`)
  4. Footer telemetry readout: `PETROVA LINE • 25.984 μm`

### Template 2 — `Our Core Memory`
* **Photo Required:** `true` (`4:5` cropped `1080×1350`) | **Text Limit:** `<= 10 words`
* **Visual Design:** Sleek dark Hull Carbon (`#111318`) vinyl archive sleeve bordered in Solar Gold with a golden vinyl record disc peeking out from the top edge.
* **Layout & Copy:**
  * **Completely unobstructed `4:5` photo frame** (`object-cover`)—zero overlay badges, text labels, watermarks, or wireframe lines on top of the photograph.
  * Below the frame: Gold prompt heading `OUR CORE MEMORY` paired with the sender's `<= 10 words` caption.

### Template 3 — `Hail Mary Log 2026`
* **Photo Required:** `false` | **Entries Limit:** `2` to `7` log lines, strictly **`<= 45 characters` per line** (rejects `< 2`, `> 7`, or overflowing lines)
* **Visual Design:** Serrated-edge champagne telemetry printout (`#F5EFE2` paper, `#07080B` monospace ink) floating over a glowing Astrophage crimson-and-gold bokeh backdrop.
* **Layout & Copy:**
  * Header: `HAIL MARY LOG 2026`
  * Body: Dynamic vertical list of **2 to 7** itemized `LOG 01` .. `LOG 07` entries formatted tightly to fit within `100dvh` without vertical overflow.
  * Footer: Mission telemetry barcode and timestamp strip.

### Template 4 — `Peak Chaos`
* **Photo Required:** `true` (`4:5` cropped `1080×1350`) | **Text Limit:** `<= 10 words`
* **Visual Design:** Double-bordered brushed Solar Gold collector trading card set over a deep crimson-black starlight bokeh backdrop.
* **Layout & Copy:**
  * Top bar: `SPECIMEN // 2026` on the left + fixed gold badge pill **`PEAK CHAOS`** on the right (static, not editable).
  * Center: Clean `4:5` photo window framed in gold foil.
  * Bottom: Dark-gold stat plaque displaying the sender's `<= 10 words` caption.

### Template 5 — `Something You Did That Mattered`
* **Photo Required:** `false` | **Text Limit:** `<= 20 words`
* **Visual Design:** Pitch-black `#07080B` acoustic chamber framed at the top and bottom by stacked Solar Gold (`#F2B84B`) and Glacier Blue (`#9CC3DF`) Eridian harmonic sine waves.
* **Layout & Copy:**
  * Prompt tag: `ERIDIAN ACOUSTIC LOG // WHAT MATTERED`
  * Centerpiece: Oversized Solar Gold quotation marks (`“ ”`) framing the sender's **`<= 20 words`** tribute in crisp `#F4EFE4` typography.

### Template 6 — `Our Unmatched Vibe`
* **Photo Required:** `true` (`4:5` cropped `1080×1350`) | **Text Limit:** `<= 10 words`
* **Visual Design:** Deep-space obsidian backdrop populated with **twinkling and sparkling 4-point stars** in gold and ice-white.
* **Layout & Copy:**
  * Center: Slightly tilted (`-2deg`) gold-trimmed `4:5` postcard frame with an overlapping circular orbital postmark stamp (`TAU CETI • 11.9 LY`) on the top-right corner.
  * Bottom: Bold Solar Gold heading `OUR UNMATCHED VIBE` + sender's `<= 10 words` caption.

### Template 7 — `Your 2026 Superlative`
* **Photo Required:** `false` | **Text Limit:** `<= 10 words`
* **Visual Design:** Alternating Solar Gold (`#F2B84B`) and Space Black (`#07080B`) radial sunburst beams.
* **Layout & Copy:**
  * Top gold ribbon: `2026 OFFICIAL COMMENDATION`
  * Centerpiece: Oversized high-contrast award title (`<= 10 words`)
  * Bottom mission seal: `CERTIFIED BY {{ wrapped.sender_name | upper }}`

---

## 3. Act 2 & Act 3 Templates (`Templates 8 & 9`)

### Template 8 — `Personal Video Transmission` (Act 2 Penultimate Slide)
* **Video Required:** `true` (`30s–120s`, `<= 48 MB`, 720p vertical `MP4` H.264/AAC recommended; `MOV` accepted)
* **Visual Design:** Hail Mary Airlock Cinema Viewport (`#07080B`) with `1px` Solar Gold corner viewfinder brackets and a pulsing gold `● TRANSMISSION` status badge.
* **Layout & Controls:**
  * Header: `INCOMING TRANSMISSION // FROM {{ wrapped.sender_name | upper }}`
  * Center `9:16` portrait video container (`object-contain`) rendered with `controls`, `playsinline`, and `preload="metadata"` so iOS Safari stays inside the frame. Swipe navigation ignores touch drags inside the video player bounds.
  * Footer: Gold-bordered **Save Video** (`↓ SAVE VIDEO`, using Supabase `?download=human-wrapped-2026.mp4`) button on the left, and an explicit **`OPEN FINAL BRIEFING →`** tap button on the right (which serves as the direct user gesture unlocking Act 3 audio on iOS/Android).

### Template 9 — `Tau Ceti Deep-Space Crew Briefing Terminal` (Act 3 Final Slide)
* **Letter Limit:** `<= 2,000 characters` | **Audio:** 1 of 3–4 built-in gentle looping MP3 tracks (or *No Music*)
* **Visual Design:** Unified `#0B0D12` obsidian terminal screen enclosed in a double `1px` Solar Gold border with corner telemetry coordinates and Eridian harmonic wave dividers.
* **Layout & Controls:**
  * Header: `PRIORITY DISPATCH // TAU CETI ORBIT` on the left; active ambient audio track label + minimal gold speaker toggle (`🔊 / 🔇`) on the right.
  * Scrollable Body: Warm champagne-ivory (`#F4EFE4`) long-form closing letter (`<= 2,000 characters`, vertical scrolling isolated from horizontal swipe navigation) concluding with dynamic signature `— {{ wrapped.sender_name }}`.
  * Pinned Footer CTA: Full-width Solar Gold button **`WRITE A LETTER BACK`** opening the unlimited-length Reply Letter composer styled in the exact same Tau Ceti terminal aesthetic.
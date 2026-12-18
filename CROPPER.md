# CROPPER.md — Interactive 4:5 Portrait Image Framing Specification

## 1. Purpose & Where It Applies
Photo-enabled Act 1 story templates (**Template 2: `Our Core Memory`**, **Template 4: `Peak Chaos`**, and **Template 6: `Our Unmatched Vibe`**) render photography inside a strict **`4:5` portrait aspect ratio**. Because uploaded photos arrive in varied aspect ratios (`16:9`, `4:3`, `1:1`, `9:16`), the Desktop Admin Builder includes an interactive **`4:5` Crop, Pan & Zoom Modal** so the sender can frame and scale the exact visible subject prior to direct Supabase upload.

---

## 2. Input Validation Rules
* **Accepted File Types:** `image/jpeg`, `image/png`, `image/webp`
* **Maximum Raw File Size:** `10 MB` (invalid MIME types or files exceeding `10 MB` are rejected immediately with an inline error before opening the modal).

---

## 3. Interactive Modal UX & Controls
1. **Viewport Frame:** Displays a locked **`4:5` portrait preview window** (`300 × 375 px` on screen) framed with a subtle Solar Gold (`#F2B84B`) rule-of-thirds grid overlay and dark masked edges.
2. **Initial Cover Fit (`1.0x`):** On load, the photo automatically scales to completely fill the `4:5` viewport with zero empty gaps (`baseScale = max(boxWidth / naturalWidth, boxHeight / naturalHeight)`), centered horizontally and vertically.
3. **Zoom Controls (`1.0x` to `3.0x`):**
   * Range slider (`1.00` to `3.00`, step `0.05`) with a live multiplier readout (e.g., `1.45x`).
   * Mouse scroll-wheel zoom directly over the `4:5` viewport.
4. **Pan / Drag Positioning:**
   * Click-and-drag (mouse) and single-finger drag (touch) to position the subject inside the `4:5` window.
   * **Boundary Clamping:** Pan offsets clamp dynamically at every zoom level so image edges never pull inside the `4:5` viewport (preventing accidental black bars).
5. **Re-Crop vs. Saved Draft Behavior:**
   * **Active Session ("Re-adjust Crop"):** While the original uncropped `File` object remains in browser memory during the current editing session, clicking **"Re-adjust Crop"** re-opens the modal with the full uncropped photo.
   * **Saved Drafts ("Replace & Re-crop Photo"):** Because only the baked `1080 × 1350 px` image is uploaded to Supabase Storage, reloading a saved draft displays a **"Replace & Re-crop Photo"** action to select a fresh image file.
6. **Modal Action Buttons:**
   * **Reset Fit:** Restores zoom to `1.0x` and centers offsets to `(0, 0)`.
   * **Cancel:** Closes the modal without overwriting the current photo.
   * **Confirm & Apply Crop:** Bakes the framed crop onto an offscreen canvas, previews the thumbnail immediately, and uploads the resulting Blob via a FastAPI-minted Supabase Signed Upload URL.

---

## 4. Client-Side Canvas Baking & Storage Output
* **Output Resolution:** `1080 × 1350 px` (exact `4:5` portrait ratio).
* **Output Format & Quality:** Exported from an offscreen HTML5 canvas with high-quality smoothing as `image/webp` (fallback `image/jpeg`) at `0.88` quality—typically producing a crisp `150–400 KB` file that loads rapidly on cellular data and exports cleanly via `html-to-image`.
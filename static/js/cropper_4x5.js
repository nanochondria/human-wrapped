(() => {
  const MAX_RAW_PHOTO_BYTES = 10 * 1024 * 1024;
  const ALLOWED_INPUT_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
  const VIEW_W = 300;
  const VIEW_H = 375;
  const OUT_W = 1080;
  const OUT_H = 1350;
  const SCALE_OUT = OUT_W / VIEW_W; // 3.6

  const modal = document.getElementById("cropper-modal");
  const viewport = document.getElementById("cropper-viewport");
  const canvas = document.getElementById("cropper-preview-canvas");
  const ctx = canvas ? canvas.getContext("2d") : null;
  const zoomSlider = document.getElementById("cropper-zoom-slider");
  const zoomReadout = document.getElementById("cropper-zoom-readout");
  const resetBtn = document.getElementById("cropper-reset-btn");
  const cancelBtn = document.getElementById("cropper-cancel-btn");
  const closeXBtn = document.getElementById("cropper-close-x");
  const confirmBtn = document.getElementById("cropper-confirm-btn");
  const statusEl = document.getElementById("cropper-upload-status");

  let state = null;

  function clamp(val, min, max) {
    return Math.min(max, Math.max(min, val));
  }

  function validateRawImageFile(file) {
    if (!file) return "Please choose an image file.";
    if (!ALLOWED_INPUT_TYPES.has(file.type)) {
      return "Unsupported image format. Please choose JPG, PNG, or WebP.";
    }
    if (file.size > MAX_RAW_PHOTO_BYTES) {
      const mb = (file.size / (1024 * 1024)).toFixed(1);
      return `Image is ${mb} MB. Maximum allowed raw file size is 10 MB.`;
    }
    return null;
  }

  function getDrawGeometry() {
    if (!state) return null;
    const { img, zoom, offsetX, offsetY } = state;
    const baseScale = Math.max(VIEW_W / img.naturalWidth, VIEW_H / img.naturalHeight);
    const effectiveScale = baseScale * zoom;
    const drawW = img.naturalWidth * effectiveScale;
    const drawH = img.naturalHeight * effectiveScale;
    const maxPanX = Math.max(0, (drawW - VIEW_W) / 2);
    const maxPanY = Math.max(0, (drawH - VIEW_H) / 2);
    const clampedX = clamp(offsetX, -maxPanX, maxPanX);
    const clampedY = clamp(offsetY, -maxPanY, maxPanY);
    state.offsetX = clampedX;
    state.offsetY = clampedY;
    const imgLeft = (VIEW_W - drawW) / 2 + clampedX;
    const imgTop = (VIEW_H - drawH) / 2 + clampedY;
    return { imgLeft, imgTop, drawW, drawH };
  }

  function renderPreview() {
    if (!ctx || !state) return;
    const geom = getDrawGeometry();
    if (!geom) return;
    ctx.clearRect(0, 0, VIEW_W, VIEW_H);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(state.img, geom.imgLeft, geom.imgTop, geom.drawW, geom.drawH);
    if (zoomSlider) zoomSlider.value = state.zoom.toFixed(2);
    if (zoomReadout) zoomReadout.textContent = `${state.zoom.toFixed(2)}x`;
  }

  function setStatus(msg, isError = false) {
    if (!statusEl) return;
    if (!msg) {
      statusEl.classList.add("hidden");
      statusEl.textContent = "";
      return;
    }
    statusEl.textContent = msg;
    statusEl.classList.remove("hidden", "text-astrophage", "text-champagne");
    statusEl.classList.add(isError ? "text-astrophage" : "text-champagne");
  }

  function closeModal() {
    if (modal) modal.classList.add("hidden");
    state = null;
    setStatus("");
    if (confirmBtn) confirmBtn.disabled = false;
  }

  function bakeCanvasBlob() {
    return new Promise((resolve, reject) => {
      const geom = getDrawGeometry();
      if (!geom || !state) {
        reject(new Error("Missing crop state."));
        return;
      }
      const offscreen = document.createElement("canvas");
      offscreen.width = OUT_W;
      offscreen.height = OUT_H;
      const octx = offscreen.getContext("2d");
      if (!octx) {
        reject(new Error("Unable to initialize offscreen canvas."));
        return;
      }
      octx.imageSmoothingEnabled = true;
      octx.imageSmoothingQuality = "high";
      octx.drawImage(
        state.img,
        geom.imgLeft * SCALE_OUT,
        geom.imgTop * SCALE_OUT,
        geom.drawW * SCALE_OUT,
        geom.drawH * SCALE_OUT
      );

      offscreen.toBlob(
        (webpBlob) => {
          if (webpBlob && webpBlob.type === "image/webp") {
            resolve({ blob: webpBlob, contentType: "image/webp", ext: "webp" });
            return;
          }
          offscreen.toBlob(
            (jpegBlob) => {
              if (!jpegBlob) {
                reject(new Error("Failed to encode cropped image."));
                return;
              }
              resolve({ blob: jpegBlob, contentType: "image/jpeg", ext: "jpg" });
            },
            "image/jpeg",
            0.88
          );
        },
        "image/webp",
        0.88
      );
    });
  }

  async function uploadCroppedBlob(blob, contentType, ext, slugHint) {
    const signRes = await fetch("/api/admin/uploads/sign", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        filename: `crop-4x5.${ext}`,
        content_type: contentType,
        size_bytes: blob.size,
        kind: "photo",
        slug: slugHint || "draft",
      }),
    });
    if (signRes.status === 401) {
      window.location.href = "/admin/login";
      throw new Error("Admin session expired.");
    }
    const signData = await signRes.json();
    if (!signRes.ok) {
      throw new Error(signData.detail || "Failed to request signed upload URL.");
    }

    const putRes = await fetch(signData.signed_url, {
      method: "PUT",
      headers: { "Content-Type": contentType },
      body: blob,
    });
    if (!putRes.ok) {
      throw new Error(`Direct Supabase upload failed (HTTP ${putRes.status}).`);
    }
    return signData.public_url;
  }

  function openModalWithFile(file, { slugHint, onSuccess, onError }) {
    const err = validateRawImageFile(file);
    if (err) {
      if (onError) onError(err);
      return;
    }

    const objectUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(objectUrl);
      state = {
        file,
        img,
        zoom: 1.0,
        offsetX: 0,
        offsetY: 0,
        dragging: false,
        lastX: 0,
        lastY: 0,
        slugHint,
        onSuccess,
        onError,
      };
      setStatus("");
      if (confirmBtn) confirmBtn.disabled = false;
      if (modal) modal.classList.remove("hidden");
      renderPreview();
    };
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      if (onError) onError("Unable to decode image file.");
    };
    img.src = objectUrl;
  }

  // Interactive Zoom Slider
  zoomSlider?.addEventListener("input", () => {
    if (!state) return;
    state.zoom = clamp(parseFloat(zoomSlider.value) || 1.0, 1.0, 3.0);
    renderPreview();
  });

  // Mouse Scroll-Wheel Zoom directly over 4:5 viewport
  viewport?.addEventListener(
    "wheel",
    (e) => {
      if (!state) return;
      e.preventDefault();
      const delta = e.deltaY < 0 ? 0.05 : -0.05;
      state.zoom = clamp(Math.round((state.zoom + delta) * 100) / 100, 1.0, 3.0);
      renderPreview();
    },
    { passive: false }
  );

  // Enforce touch-action: none and block touchmove scroll/pull-to-refresh while panning
  if (viewport) viewport.style.touchAction = "none";
  if (canvas) canvas.style.touchAction = "none";
  viewport?.addEventListener("touchmove", (e) => e.preventDefault(), { passive: false });

  // Mouse & Touch Drag Pan (Pointer Events)
  viewport?.addEventListener("pointerdown", (e) => {
    if (!state) return;
    e.preventDefault();
    state.dragging = true;
    state.lastX = e.clientX;
    state.lastY = e.clientY;
    viewport.setPointerCapture(e.pointerId);
  });

  viewport?.addEventListener("pointermove", (e) => {
    if (!state || !state.dragging) return;
    const scaleFactor = viewport.clientWidth > 0 ? VIEW_W / viewport.clientWidth : 1;
    const dx = (e.clientX - state.lastX) * scaleFactor;
    const dy = (e.clientY - state.lastY) * scaleFactor;
    state.lastX = e.clientX;
    state.lastY = e.clientY;
    state.offsetX += dx;
    state.offsetY += dy;
    renderPreview();
  });

  function stopDragging(e) {
    if (!state) return;
    state.dragging = false;
    try {
      if (viewport?.hasPointerCapture(e.pointerId)) {
        viewport.releasePointerCapture(e.pointerId);
      }
    } catch (_) {}
  }

  viewport?.addEventListener("pointerup", stopDragging);
  viewport?.addEventListener("pointercancel", stopDragging);

  resetBtn?.addEventListener("click", () => {
    if (!state) return;
    state.zoom = 1.0;
    state.offsetX = 0;
    state.offsetY = 0;
    renderPreview();
  });

  cancelBtn?.addEventListener("click", closeModal);
  closeXBtn?.addEventListener("click", closeModal);

  confirmBtn?.addEventListener("click", async () => {
    if (!state) return;
    confirmBtn.disabled = true;
    setStatus("Baking 1080×1350 WebP and uploading directly to Supabase...");
    try {
      const { blob, contentType, ext } = await bakeCanvasBlob();
      const localPreviewUrl = URL.createObjectURL(blob);
      const publicUrl = await uploadCroppedBlob(blob, contentType, ext, state.slugHint);
      const cb = state.onSuccess;
      const rawFile = state.file;
      closeModal();
      if (cb) cb({ publicUrl, localPreviewUrl, rawFile });
    } catch (err) {
      confirmBtn.disabled = false;
      setStatus(err.message || "Failed to upload cropped photo.", true);
    }
  });

  window.Cropper4x5 = {
    validateRawImageFile,
    openModalWithFile,
  };
})();

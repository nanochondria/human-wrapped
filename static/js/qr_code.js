(() => {
  // Compact pure-JS QR Code generator (Byte mode, ECC Level L, Versions 1-10)
  // Zero external dependencies or remote QR image APIs.
  const EXP = new Uint8Array(512);
  const LOG = new Uint8Array(256);
  (() => {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      EXP[i] = x;
      LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
  })();

  const gfMul = (a, b) => (a === 0 || b === 0 ? 0 : EXP[LOG[a] + LOG[b]]);

  function rsGenerator(degree) {
    let poly = [1];
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const factor = EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsRemainder(data, ecLen) {
    const gen = rsGenerator(ecLen);
    const res = new Array(ecLen).fill(0);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ res.shift();
      res.push(0);
      if (factor !== 0) {
        for (let j = 0; j < ecLen; j++) {
          res[j] ^= gfMul(gen[j + 1], factor);
        }
      }
    }
    return res;
  }

  // [version, totalCodewords, ecPerBlock, numBlocksGroup1, dataPerBlockG1, numBlocksGroup2, dataPerBlockG2]
  const VERSIONS_L = [
    null,
    [1, 26, 7, 1, 19, 0, 0],
    [2, 44, 10, 1, 34, 0, 0],
    [3, 70, 15, 1, 55, 0, 0],
    [4, 100, 20, 1, 80, 0, 0],
    [5, 134, 26, 1, 108, 0, 0],
    [6, 172, 18, 2, 68, 0, 0],
    [7, 196, 20, 2, 78, 0, 0],
    [8, 242, 24, 2, 97, 0, 0],
    [9, 292, 30, 2, 116, 0, 0],
    [10, 346, 18, 2, 68, 2, 69],
  ];

  const ALIGN_POS = [
    null,
    [],
    [6, 18],
    [6, 22],
    [6, 26],
    [6, 30],
    [6, 34],
    [6, 22, 38],
    [6, 24, 42],
    [6, 26, 46],
    [6, 28, 50],
  ];

  function encodeQR(text) {
    const bytes = new TextEncoder().encode(text);
    let verCfg = null;
    for (let v = 1; v < VERSIONS_L.length; v++) {
      const cfg = VERSIONS_L[v];
      const cap = cfg[3] * cfg[4] + cfg[5] * cfg[6];
      const headerBits = v < 10 ? 12 : 20;
      if (bytes.length * 8 + headerBits <= cap * 8) {
        verCfg = cfg;
        break;
      }
    }
    if (!verCfg) {
      throw new Error("URL too long for QR encoder.");
    }
    const [ver, , ecLen, g1Blocks, g1Data, g2Blocks, g2Data] = verCfg;
    const totalData = g1Blocks * g1Data + g2Blocks * g2Data;

    const bits = [];
    const pushBits = (val, len) => {
      for (let i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1);
    };

    pushBits(0b0100, 4); // Byte mode
    pushBits(bytes.length, ver < 10 ? 8 : 16);
    for (const b of bytes) pushBits(b, 8);

    const maxBits = totalData * 8;
    const term = Math.min(4, maxBits - bits.length);
    pushBits(0, term);
    while (bits.length % 8 !== 0) bits.push(0);
    const padBytes = [0xec, 0x11];
    let pIdx = 0;
    while (bits.length < maxBits) {
      pushBits(padBytes[pIdx % 2], 8);
      pIdx++;
    }

    const dataCw = [];
    for (let i = 0; i < bits.length; i += 8) {
      let byte = 0;
      for (let j = 0; j < 8; j++) byte = (byte << 1) | bits[i + j];
      dataCw.push(byte);
    }

    const blocks = [];
    const ecs = [];
    let offset = 0;
    for (let b = 0; b < g1Blocks; b++) {
      const slice = dataCw.slice(offset, offset + g1Data);
      offset += g1Data;
      blocks.push(slice);
      ecs.push(rsRemainder(slice, ecLen));
    }
    for (let b = 0; b < g2Blocks; b++) {
      const slice = dataCw.slice(offset, offset + g2Data);
      offset += g2Data;
      blocks.push(slice);
      ecs.push(rsRemainder(slice, ecLen));
    }

    const finalCw = [];
    const maxDataBlock = Math.max(g1Data, g2Data);
    for (let i = 0; i < maxDataBlock; i++) {
      for (const blk of blocks) {
        if (i < blk.length) finalCw.push(blk[i]);
      }
    }
    for (let i = 0; i < ecLen; i++) {
      for (const ec of ecs) finalCw.push(ec[i]);
    }

    const size = ver * 4 + 17;
    const grid = Array.from({ length: size }, () => new Int8Array(size).fill(-1));
    const isFunc = Array.from({ length: size }, () => new Uint8Array(size));

    const setMod = (r, c, val, func = true) => {
      if (r < 0 || r >= size || c < 0 || c >= size) return;
      grid[r][c] = val ? 1 : 0;
      if (func) isFunc[r][c] = 1;
    };

    const drawFinder = (r0, c0) => {
      for (let dr = -1; dr <= 7; dr++) {
        for (let dc = -1; dc <= 7; dc++) {
          const r = r0 + dr;
          const c = c0 + dc;
          if (r < 0 || r >= size || c < 0 || c >= size) continue;
          const inBox = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
          const dark =
            inBox &&
            (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
          setMod(r, c, dark, true);
        }
      }
    };

    drawFinder(0, 0);
    drawFinder(0, size - 7);
    drawFinder(size - 7, 0);

    // Alignment patterns
    const pos = ALIGN_POS[ver];
    for (const r of pos) {
      for (const c of pos) {
        if (isFunc[r][c]) continue;
        for (let dr = -2; dr <= 2; dr++) {
          for (let dc = -2; dc <= 2; dc++) {
            const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
            setMod(r + dr, c + dc, dark, true);
          }
        }
      }
    }

    // Timing patterns
    for (let i = 8; i < size - 8; i++) {
      if (!isFunc[6][i]) setMod(6, i, i % 2 === 0, true);
      if (!isFunc[i][6]) setMod(i, 6, i % 2 === 0, true);
    }

    // Dark module + reserve format areas
    setMod(size - 8, 8, true, true);
    for (let i = 0; i < 9; i++) {
      if (!isFunc[8][i]) isFunc[8][i] = 1;
      if (!isFunc[i][8]) isFunc[i][8] = 1;
    }
    for (let i = 0; i < 8; i++) {
      if (!isFunc[8][size - 1 - i]) isFunc[8][size - 1 - i] = 1;
      if (!isFunc[size - 1 - i][8]) isFunc[size - 1 - i][8] = 1;
    }

    // Version info for >= 7
    if (ver >= 7) {
      let rem = ver;
      for (let i = 0; i < 12; i++) rem = (rem << 1) ^ ((rem >>> 11) * 0x1f25);
      const vBits = (ver << 12) | rem;
      for (let i = 0; i < 18; i++) {
        const bit = (vBits >>> i) & 1;
        const a = size - 11 + (i % 3);
        const b = Math.floor(i / 3);
        setMod(a, b, bit, true);
        setMod(b, a, bit, true);
      }
    }

    // Place data bits in zig-zag
    const dataBits = [];
    for (const cw of finalCw) {
      for (let i = 7; i >= 0; i--) dataBits.push((cw >>> i) & 1);
    }
    let bitIdx = 0;
    let upward = true;
    for (let right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let i = 0; i < size; i++) {
        const r = upward ? size - 1 - i : i;
        for (let lr = 0; lr < 2; lr++) {
          const c = right - lr;
          if (!isFunc[r][c]) {
            const bit = bitIdx < dataBits.length ? dataBits[bitIdx++] : 0;
            grid[r][c] = bit;
          }
        }
      }
      upward = !upward;
    }

    // Use mask 0 (r + c) % 2 === 0 with proper BCH format info for ECC-L (01) + mask 0 (000)
    const applyMaskAndFormat = (maskId) => {
      const m = grid.map((row) => Int8Array.from(row));
      for (let r = 0; r < size; r++) {
        for (let c = 0; c < size; c++) {
          if (isFunc[r][c]) continue;
          let inv = false;
          if (maskId === 0) inv = (r + c) % 2 === 0;
          else if (maskId === 1) inv = r % 2 === 0;
          else if (maskId === 2) inv = c % 3 === 0;
          else if (maskId === 3) inv = (r + c) % 3 === 0;
          if (inv) m[r][c] ^= 1;
        }
      }
      const fmtRaw = (0b01 << 3) | maskId;
      let rem = fmtRaw;
      for (let i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
      const fmtBits = ((fmtRaw << 10) | rem) ^ 0x5412;
      for (let i = 0; i <= 5; i++) m[8][i] = (fmtBits >>> (14 - i)) & 1;
      m[8][7] = (fmtBits >>> 8) & 1;
      m[8][8] = (fmtBits >>> 7) & 1;
      m[7][8] = (fmtBits >>> 6) & 1;
      for (let i = 9; i < 15; i++) m[14 - i][8] = (fmtBits >>> (14 - i)) & 1;
      for (let i = 0; i < 8; i++) m[8][size - 1 - i] = (fmtBits >>> i) & 1;
      for (let i = 0; i < 7; i++) m[size - 1 - i][8] = (fmtBits >>> (14 - i)) & 1;
      return m;
    };

    const penalty = (m) => {
      let score = 0;
      for (let r = 0; r < size; r++) {
        let run = 1;
        for (let c = 1; c < size; c++) {
          if (m[r][c] === m[r][c - 1]) run++;
          else {
            if (run >= 5) score += run - 2;
            run = 1;
          }
        }
        if (run >= 5) score += run - 2;
      }
      for (let c = 0; c < size; c++) {
        let run = 1;
        for (let r = 1; r < size; r++) {
          if (m[r][c] === m[r - 1][c]) run++;
          else {
            if (run >= 5) score += run - 2;
            run = 1;
          }
        }
        if (run >= 5) score += run - 2;
      }
      return score;
    };

    let bestMatrix = null;
    let bestScore = Infinity;
    for (let maskId = 0; maskId <= 3; maskId++) {
      const candidate = applyMaskAndFormat(maskId);
      const s = penalty(candidate);
      if (s < bestScore) {
        bestScore = s;
        bestMatrix = candidate;
      }
    }
    return bestMatrix;
  }

  function renderQRToCanvas(canvas, text, opts = {}) {
    if (!canvas) return;
    const matrix = encodeQR(text);
    const n = matrix.length;
    const quiet = 3;
    const total = n + quiet * 2;
    const targetPx = opts.size || 220;
    const scale = Math.max(2, Math.floor(targetPx / total));
    const dim = total * scale;
    canvas.width = dim;
    canvas.height = dim;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.fillStyle = opts.bg || "#F4EFE4";
    ctx.fillRect(0, 0, dim, dim);
    ctx.fillStyle = opts.fg || "#07080B";
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        if (matrix[r][c] === 1) {
          ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale);
        }
      }
    }
  }

  window.HumanWrappedQR = { renderToCanvas: renderQRToCanvas };
})();

/* Readers Mix — Topic-driven neon line-art motif library (original code).
 * 36 motifs drawn as SVG strokes in brand neon green (#7FE35A) on the dark brand
 * background, with draw-on stroke animation, plus animated infographic pieces
 * (counter, progress ring, bar chart, timeline). Consistent 3.2px line weight,
 * round caps, 100x100 viewBox. */
(function (global) {
  "use strict";

  const GREEN = "#7FE35A";
  const GREEN_MID = "#5EC93B";
  const CHALK = "#EAF3E6";
  const GREY = "#AEB9AE";

  // Each motif: array of SVG element strings (stroke-based line art).
  const M = {
    brain: [
      '<path d="M50 20 C44 10 28 12 27 23 C16 22 12 36 20 42 C13 50 20 62 30 60 C32 70 46 72 50 64 Z"/>',
      '<path d="M50 20 C56 10 72 12 73 23 C84 22 88 36 80 42 C87 50 80 62 70 60 C68 70 54 72 50 64 Z"/>',
      '<path d="M50 20 L50 64"/>',
      '<path d="M34 32 C40 34 40 40 34 44"/>',
      '<path d="M66 32 C60 34 60 40 66 44"/>',
      '<path d="M30 52 C36 50 40 54 42 58"/>',
      '<path d="M70 52 C64 50 60 54 58 58"/>',
    ],
    memory: [
      '<rect x="26" y="26" width="48" height="48" rx="8"/>',
      '<rect x="40" y="40" width="20" height="20" rx="3"/>',
      '<path d="M36 26 L36 16 M50 26 L50 16 M64 26 L64 16"/>',
      '<path d="M36 74 L36 84 M50 74 L50 84 M64 74 L64 84"/>',
      '<path d="M26 36 L16 36 M26 50 L16 50 M26 64 L16 64"/>',
      '<path d="M74 36 L84 36 M74 50 L84 50 M74 64 L84 64"/>',
    ],
    book: [
      '<path d="M50 28 C42 20 28 18 14 22 L14 74 C28 70 42 72 50 80 C58 72 72 70 86 74 L86 22 C72 18 58 20 50 28 Z"/>',
      '<path d="M50 28 L50 80"/>',
      '<path d="M22 34 C30 32 38 34 43 38 M22 46 C30 44 38 46 43 50 M22 58 C30 56 38 58 43 62"/>',
      '<path d="M78 34 C70 32 62 34 57 38 M78 46 C70 44 62 46 57 50 M78 58 C70 56 62 58 57 62"/>',
    ],
    clock: [
      '<circle cx="50" cy="52" r="34"/>',
      '<path d="M50 52 L50 32 M50 52 L64 60"/>',
      '<path d="M50 18 L50 12 M84 52 L90 52 M50 86 L50 92 M16 52 L10 52"/>',
      '<path d="M42 10 L58 10"/>',
    ],
    money: [
      '<circle cx="50" cy="50" r="34"/>',
      '<circle cx="50" cy="50" r="26"/>',
      '<path d="M50 32 L50 68"/>',
      '<path d="M60 40 C58 34 42 34 42 42 C42 50 58 48 58 57 C58 66 42 66 40 60"/>',
    ],
    heart: [
      '<path d="M50 82 C20 62 12 44 22 30 C30 19 44 22 50 34 C56 22 70 19 78 30 C88 44 80 62 50 82 Z"/>',
      '<path d="M28 44 L38 44 L43 36 L50 54 L56 44 L66 44"/>',
    ],
    chip: [
      '<rect x="28" y="28" width="44" height="44" rx="6"/>',
      '<rect x="40" y="40" width="20" height="20" rx="3"/>',
      '<path d="M38 28 L38 16 M50 28 L50 16 M62 28 L62 16"/>',
      '<path d="M38 72 L38 84 M50 72 L50 84 M62 72 L62 84"/>',
      '<path d="M28 38 L16 38 M28 50 L16 50 M28 62 L16 62"/>',
      '<path d="M72 38 L84 38 M72 50 L84 50 M72 62 L84 62"/>',
      '<circle cx="16" cy="38" r="2.5"/><circle cx="84" cy="62" r="2.5"/>',
    ],
    chart: [
      '<path d="M18 16 L18 82 L86 82"/>',
      '<rect x="28" y="56" width="11" height="26" rx="2"/>',
      '<rect x="46" y="42" width="11" height="40" rx="2"/>',
      '<rect x="64" y="28" width="11" height="54" rx="2"/>',
      '<path d="M28 46 L48 34 L60 38 L80 18"/>',
      '<path d="M72 18 L80 18 L80 26"/>',
    ],
    target: [
      '<circle cx="50" cy="50" r="36"/>',
      '<circle cx="50" cy="50" r="23"/>',
      '<circle cx="50" cy="50" r="10"/>',
      '<path d="M50 50 L82 18"/>',
      '<path d="M74 16 L84 16 L84 26"/>',
    ],
    lightbulb: [
      '<path d="M34 58 C24 50 22 34 32 24 C42 14 60 14 69 25 C78 35 75 50 66 58 C62 62 61 66 61 70 L39 70 C39 66 38 62 34 58 Z"/>',
      '<path d="M40 78 L60 78 M43 86 L57 86"/>',
      '<path d="M44 56 L46 44 L50 50 L54 44 L56 56"/>',
      '<path d="M50 6 L50 10 M18 30 L22 32 M82 30 L78 32"/>',
    ],
    eye: [
      '<path d="M10 50 C24 28 76 28 90 50 C76 72 24 72 10 50 Z"/>',
      '<circle cx="50" cy="50" r="14"/>',
      '<circle cx="50" cy="50" r="5"/>',
      '<path d="M50 18 L50 12 M30 22 L27 16 M70 22 L73 16"/>',
    ],
    moon: [
      '<path d="M62 14 C40 18 28 38 34 58 C40 78 62 86 80 76 C62 76 50 64 50 48 C50 32 56 20 62 14 Z"/>',
      '<path d="M74 26 L76 32 L82 34 L76 36 L74 42 L72 36 L66 34 L72 32 Z"/>',
      '<circle cx="24" cy="26" r="2.5"/>',
    ],
    sun: [
      '<circle cx="50" cy="50" r="18"/>',
      '<path d="M50 12 L50 22 M50 78 L50 88 M12 50 L22 50 M78 50 L88 50"/>',
      '<path d="M23 23 L30 30 M70 70 L77 77 M77 23 L70 30 M30 70 L23 77"/>',
    ],
    key: [
      '<circle cx="32" cy="50" r="16"/>',
      '<circle cx="32" cy="50" r="6"/>',
      '<path d="M48 50 L86 50"/>',
      '<path d="M74 50 L74 62 M84 50 L84 60"/>',
    ],
    lock: [
      '<rect x="24" y="44" width="52" height="40" rx="7"/>',
      '<path d="M34 44 L34 32 C34 20 66 20 66 32 L66 44"/>',
      '<circle cx="50" cy="62" r="5"/>',
      '<path d="M50 67 L50 75"/>',
    ],
    ladder: [
      '<path d="M32 12 L26 88 M70 12 L64 88"/>',
      '<path d="M31 28 L69 28 M30 46 L68 46 M28 64 L66 64 M27 80 L65 80"/>',
    ],
    mountain: [
      '<path d="M8 82 L38 30 L54 56 L66 40 L92 82 Z"/>',
      '<path d="M30 44 L38 50 L46 42"/>',
      '<path d="M66 40 L66 16 L82 22 L66 28"/>',
    ],
    path: [
      '<path d="M30 88 C30 70 70 70 70 52 C70 36 40 38 40 24"/>',
      '<circle cx="40" cy="18" r="6"/>',
      '<path d="M40 24 L40 30"/>',
      '<path d="M22 80 L38 80 M62 60 L78 60"/>',
    ],
    hourglass: [
      '<path d="M28 14 L72 14 M28 86 L72 86"/>',
      '<path d="M32 14 C32 36 46 44 50 50 C54 44 68 36 68 14"/>',
      '<path d="M32 86 C32 64 46 56 50 50 C54 56 68 64 68 86"/>',
      '<path d="M40 80 L60 80 L50 66 Z"/>',
    ],
    calendar: [
      '<rect x="16" y="22" width="68" height="62" rx="8"/>',
      '<path d="M16 40 L84 40"/>',
      '<path d="M32 14 L32 30 M68 14 L68 30"/>',
      '<circle cx="34" cy="54" r="3"/><circle cx="50" cy="54" r="3"/><circle cx="66" cy="54" r="3"/>',
      '<circle cx="34" cy="70" r="3"/><circle cx="50" cy="70" r="3"/>',
    ],
    pen: [
      '<path d="M20 80 L26 62 L66 22 C70 18 78 26 74 30 L34 70 Z"/>',
      '<path d="M60 28 L68 36"/>',
      '<path d="M20 80 L30 76"/>',
      '<path d="M44 84 L84 84"/>',
    ],
    speech: [
      '<path d="M18 24 L82 24 C86 24 88 26 88 30 L88 62 C88 66 86 68 82 68 L44 68 L28 82 L30 68 L18 68 C14 68 12 66 12 62 L12 30 C12 26 14 24 18 24 Z"/>',
      '<circle cx="34" cy="46" r="3.5"/><circle cx="50" cy="46" r="3.5"/><circle cx="66" cy="46" r="3.5"/>',
    ],
    people: [
      '<circle cx="36" cy="34" r="12"/>',
      '<path d="M14 80 C14 60 24 52 36 52 C48 52 58 60 58 80"/>',
      '<circle cx="68" cy="38" r="10"/>',
      '<path d="M60 60 C64 56 72 54 78 58 C84 62 88 70 88 80"/>',
    ],
    scale: [
      '<path d="M50 16 L50 84 M32 84 L68 84"/>',
      '<path d="M18 30 L82 30"/>',
      '<path d="M18 30 L8 54 L28 54 Z M82 30 L72 54 L92 54 Z"/>',
      '<circle cx="50" cy="24" r="4"/>',
    ],
    flame: [
      '<path d="M50 10 C54 26 72 32 72 54 C72 72 62 84 50 84 C38 84 28 72 28 56 C28 44 36 40 38 30 C42 38 46 40 48 36 C50 28 48 18 50 10 Z"/>',
      '<path d="M50 52 C56 58 56 68 50 74 C44 68 44 58 50 52 Z"/>',
    ],
    leaf: [
      '<path d="M20 80 C20 40 44 16 84 16 C84 56 60 80 20 80 Z"/>',
      '<path d="M20 80 C36 62 54 46 74 30"/>',
      '<path d="M42 58 L40 44 M54 46 L56 34"/>',
    ],
    globe: [
      '<circle cx="50" cy="50" r="36"/>',
      '<ellipse cx="50" cy="50" rx="16" ry="36"/>',
      '<path d="M14 50 L86 50"/>',
      '<path d="M20 32 L80 32 M20 68 L80 68"/>',
    ],
    rocket: [
      '<path d="M50 10 C64 22 68 42 64 64 L36 64 C32 42 36 22 50 10 Z"/>',
      '<circle cx="50" cy="38" r="7"/>',
      '<path d="M36 50 L22 66 L36 64 M64 50 L78 66 L64 64"/>',
      '<path d="M42 64 C42 76 50 86 50 86 C50 86 58 76 58 64"/>',
    ],
    shield: [
      '<path d="M50 12 L82 24 C82 52 70 74 50 88 C30 74 18 52 18 24 Z"/>',
      '<path d="M36 50 L46 60 L66 38"/>',
    ],
    puzzle: [
      '<path d="M18 30 L38 30 C38 20 54 20 54 30 L74 30 L74 48 C84 48 84 64 74 64 L74 82 L18 82 Z"/>',
      '<path d="M18 48 C28 48 28 64 18 64"/>',
    ],
    headphones: [
      '<path d="M20 58 L20 48 C20 28 34 16 50 16 C66 16 80 28 80 48 L80 58"/>',
      '<rect x="14" y="54" width="16" height="28" rx="6"/>',
      '<rect x="70" y="54" width="16" height="28" rx="6"/>',
    ],
    microphone: [
      '<rect x="38" y="12" width="24" height="44" rx="12"/>',
      '<path d="M28 46 C28 62 38 70 50 70 C62 70 72 62 72 46"/>',
      '<path d="M50 70 L50 86 M38 86 L62 86"/>',
      '<path d="M44 26 L56 26 M44 36 L56 36"/>',
    ],
    star: [
      '<path d="M50 12 L61 38 L89 40 L67 58 L74 86 L50 70 L26 86 L33 58 L11 40 L39 38 Z"/>',
    ],
    compass: [
      '<circle cx="50" cy="50" r="36"/>',
      '<path d="M64 36 L56 56 L36 64 L44 44 Z"/>',
      '<path d="M50 10 L50 16 M50 84 L50 90 M10 50 L16 50 M84 50 L90 50"/>',
    ],
    battery: [
      '<rect x="14" y="32" width="64" height="36" rx="7"/>',
      '<path d="M78 42 L86 42 L86 58 L78 58"/>',
      '<path d="M24 42 L24 58 M36 42 L36 58 M48 42 L48 58"/>',
    ],
    checklist: [
      '<rect x="22" y="16" width="56" height="70" rx="7"/>',
      '<rect x="38" y="10" width="24" height="12" rx="4"/>',
      '<path d="M32 40 L36 44 L44 34 M50 40 L68 40"/>',
      '<path d="M32 56 L36 60 L44 50 M50 56 L68 56"/>',
      '<path d="M32 72 L36 76 L44 66 M50 72 L68 72"/>',
    ],
  };

  const IDS = Object.keys(M);

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function easeOutCubic(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }

  function svgFor(id, size) {
    const parts = M[id] || M.lightbulb;
    const s = size || 180;
    return '<svg class="motif-svg" viewBox="0 0 100 100" width="' + s + '" height="' + s + '" fill="none" ' +
      'stroke="' + GREEN + '" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round">' +
      parts.map(function (p) { return p.replace(/^<(path|circle|rect|ellipse)/, '<$1 pathLength="1"'); }).join("") +
      "</svg>";
  }

  /** HTML block for a motif medallion (draw-on animated). */
  function motifHTML(id, size) {
    return '<div class="motif-medal" data-motif="' + id + '">' +
      '<span class="motif-ring"></span>' + svgFor(id, size || 150) + "</div>";
  }

  /** Drive draw-on + gentle pulse. Call every frame with scene-local time. */
  function animateMotifs(root, localT) {
    const medals = root.querySelectorAll(".motif-medal");
    medals.forEach(function (medal, mi) {
      const shapes = medal.querySelectorAll("[pathLength]");
      const n = Math.max(1, shapes.length);
      shapes.forEach(function (el, i) {
        const st = 0.05 + (i / n) * 0.55;
        const p = easeOutCubic((localT - st) / 0.42);
        el.style.strokeDasharray = "1";
        el.style.strokeDashoffset = (1 - p).toFixed(3);
      });
      const pulse = 1 + 0.025 * Math.sin(localT * 3.0 + mi);
      const svg = medal.querySelector(".motif-svg");
      if (svg) svg.style.transform = "scale(" + pulse.toFixed(3) + ")";
      const ring = medal.querySelector(".motif-ring");
      if (ring) ring.style.transform = "rotate(" + (localT * 24).toFixed(1) + "deg)";
    });
  }

  // ---------------------------------------------------------------- infographics
  function infographicHTML(kind, data) {
    data = data || {};
    if (kind === "counter") {
      const val = Number(data.value != null ? data.value : 0);
      const suffix = String(data.suffix || "");
      return '<div class="info-counter" data-info="counter" data-val="' + val + '" data-suffix="' + suffix.replace(/"/g, "") + '">' +
        '<span class="info-num">0</span>' + (suffix ? '<span class="info-suffix">' + suffix + "</span>" : "") + "</div>";
    }
    if (kind === "ring") {
      const pct = Math.max(0.05, Math.min(1, Number(data.pct != null ? data.pct : 0.75)));
      return '<div class="info-ring" data-info="ring" data-pct="' + pct + '">' +
        '<svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="84" fill="none" stroke="rgba(174,185,174,0.22)" stroke-width="14"/>' +
        '<circle class="info-ring-arc" cx="100" cy="100" r="84" fill="none" stroke="' + GREEN + '" stroke-width="14" stroke-linecap="round" ' +
        'stroke-dasharray="' + (2 * Math.PI * 84).toFixed(1) + '" stroke-dashoffset="' + (2 * Math.PI * 84).toFixed(1) + '"/></svg>' +
        '<span class="info-ring-num">0%</span></div>';
    }
    if (kind === "bars") {
      const vals = Array.isArray(data.values) && data.values.length ? data.values.slice(0, 5) : [0.35, 0.55, 0.72, 0.9];
      const labels = Array.isArray(data.labels) ? data.labels : [];
      return '<div class="info-bars" data-info="bars">' + vals.map(function (v, i) {
        const h = Math.max(0.08, Math.min(1, Number(v)));
        return '<div class="info-bar-col"><div class="info-bar" data-h="' + h + '"></div>' +
          (labels[i] ? '<div class="info-bar-lbl">' + String(labels[i]) + "</div>" : "") + "</div>";
      }).join("") + "</div>";
    }
    if (kind === "timeline") {
      const steps = Array.isArray(data.steps) && data.steps.length ? data.steps.slice(0, 4) : ["البداية", "التقدّم", "النتيجة"];
      return '<div class="info-timeline" data-info="timeline"><span class="info-tl-line"><span class="info-tl-fill"></span></span>' +
        steps.map(function (s, i) {
          return '<div class="info-tl-step" data-tl="' + i + '"><span class="info-tl-dot">' + (i + 1) + '</span><span class="info-tl-txt">' + String(s) + "</span></div>";
        }).join("") + "</div>";
    }
    return "";
  }

  function animateInfographics(root, localT, speakP) {
    const p = easeOutCubic(localT / 0.9);
    root.querySelectorAll('[data-info="counter"]').forEach(function (el) {
      const v = Number(el.getAttribute("data-val") || 0);
      const cur = v * p;
      el.querySelector(".info-num").textContent = Number.isInteger(v) ? String(Math.round(cur)) : cur.toFixed(1);
    });
    root.querySelectorAll('[data-info="ring"]').forEach(function (el) {
      const pct = Number(el.getAttribute("data-pct") || 0.75);
      const c = 2 * Math.PI * 84;
      el.querySelector(".info-ring-arc").style.strokeDashoffset = (c * (1 - pct * p)).toFixed(1);
      el.querySelector(".info-ring-num").textContent = Math.round(pct * p * 100) + "%";
    });
    root.querySelectorAll('[data-info="bars"]').forEach(function (el) {
      el.querySelectorAll(".info-bar").forEach(function (b, i) {
        const h = Number(b.getAttribute("data-h") || 0.5);
        const bp = easeOutCubic((localT - 0.1 - i * 0.12) / 0.6);
        b.style.height = (h * 220 * bp).toFixed(1) + "px";
      });
    });
    root.querySelectorAll('[data-info="timeline"]').forEach(function (el) {
      const steps = el.querySelectorAll(".info-tl-step");
      const tp = clamp01(localT / 1.4);
      const fill = el.querySelector(".info-tl-fill");
      if (fill) fill.style.height = (tp * 100).toFixed(1) + "%";
      steps.forEach(function (s, i) {
        const on = tp >= i / Math.max(1, steps.length - 0.001) - 0.02;
        s.classList.toggle("on", on);
      });
    });
  }

  // Canvas renderer for the animated-characters stage: draws the same line art
  // with a draw-on reveal (progress 0..1). Coordinates are the 100x100 viewBox.
  function attr(el, name) {
    const mm = el.match(new RegExp(name + '="([^"]*)"'));
    return mm ? mm[1] : null;
  }
  function num(el, name, d) { const v = attr(el, name); return v == null ? (d || 0) : Number(v); }
  function drawMotif(ctx, id, cx, cy, size, progress) {
    const parts = M[id] || M.lightbulb;
    const p = clamp01(progress == null ? 1 : progress);
    ctx.save();
    ctx.translate(cx - size / 2, cy - size / 2);
    ctx.scale(size / 100, size / 100);
    ctx.strokeStyle = GREEN;
    ctx.lineWidth = 3.6;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.shadowColor = GREEN;
    ctx.shadowBlur = 8;
    const n = parts.length;
    parts.forEach(function (el, i) {
      const st = (i / n) * 0.6;
      const q = easeOutCubic((p - st) / 0.4);
      if (q <= 0) return;
      ctx.save();
      ctx.globalAlpha = ctx.globalAlpha * Math.min(1, 0.25 + q);
      ctx.beginPath();
      if (el.indexOf("<path") === 0) {
        const path = new Path2D(attr(el, "d") || "");
        if (q < 1) { ctx.setLineDash([q * 400, 1000]); }
        ctx.stroke(path);
      } else if (el.indexOf("<circle") === 0) {
        const r = num(el, "r");
        ctx.arc(num(el, "cx"), num(el, "cy"), r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * q);
        ctx.stroke();
      } else if (el.indexOf("<ellipse") === 0) {
        ctx.ellipse(num(el, "cx"), num(el, "cy"), num(el, "rx"), num(el, "ry"), 0, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * q);
        ctx.stroke();
      } else if (el.indexOf("<rect") === 0) {
        const x = num(el, "x"), y = num(el, "y"), w = num(el, "width"), h = num(el, "height");
        const rr = Math.min(num(el, "rx"), w / 2, h / 2);
        ctx.moveTo(x + rr, y);
        ctx.arcTo(x + w, y, x + w, y + h, rr);
        ctx.arcTo(x + w, y + h, x, y + h, rr);
        ctx.arcTo(x, y + h, x, y, rr);
        ctx.arcTo(x, y, x + w, y, rr);
        ctx.closePath();
        if (q < 1) { ctx.setLineDash([q * 2 * (w + h), 4 * (w + h)]); }
        ctx.stroke();
      }
      ctx.restore();
    });
    ctx.restore();
  }

  global.RMMotifs = {
    IDS: IDS,
    has: function (id) { return Object.prototype.hasOwnProperty.call(M, id); },
    svgFor: svgFor,
    drawMotif: drawMotif,
    motifHTML: motifHTML,
    animateMotifs: animateMotifs,
    infographicHTML: infographicHTML,
    animateInfographics: animateInfographics,
    colors: { green: GREEN, greenMid: GREEN_MID, chalk: CHALK, grey: GREY },
  };
})(window);

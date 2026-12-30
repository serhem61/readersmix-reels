/* Readers Mix — Original Brand Signature Layer (Mascot, Signal Intro, Voice Waves).
 * 100% original procedural Canvas 2D code. Brand-locked palette:
 *   Green: #7FE35A / #5EC93B / #4BB42A
 *   Black: #050805 / #0B1A0E / #15311B
 *   Ink:   #07140A   Chalk: #EAF3E6   Dim: #C9D6C9   Grey: #AEB9AE
 */
(function (global) {
  "use strict";

  const GREEN = "#7FE35A";
  const GREEN_MID = "#5EC93B";
  const GREEN_DARK = "#4BB42A";
  const BG_DEEP = "#050805";
  const BG_MID = "#0B1A0E";
  const BG_TOP = "#15311B";
  const CHALK = "#EAF3E6";
  const DIM = "#C9D6C9";
  const GREY = "#AEB9AE";
  const INK = "#07140A";

  const EXPRESSIONS = ["happy", "shocked", "thinking", "sad", "talking"];
  const GESTURES = ["wave", "point", "think", "celebrate", "shrug", "react"];

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function easeOutCubic(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
  function easeOutBack(t) {
    t = clamp01(t);
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  }

  function roundRect(ctx, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  /** Draw the exact Readers Mix concentric-arcs broadcast mark centered at (cx, cy). */
  function drawLogoArcs(ctx, cx, cy, R, alpha, pulseScale) {
    ctx.save();
    ctx.translate(cx, cy);
    if (pulseScale) ctx.scale(pulseScale, pulseScale);
    ctx.globalAlpha *= (alpha == null ? 1 : alpha);

    // Core dot
    ctx.fillStyle = GREEN;
    ctx.beginPath();
    ctx.arc(0, 0, R * 0.20, 0, Math.PI * 2);
    ctx.fill();

    // Inner & outer concentric arcs (open at bottom 60 deg, matching readersmix-logo.svg)
    const startA = Math.PI * 0.67;
    const endA = Math.PI * 2.33;
    ctx.lineCap = "round";

    ctx.strokeStyle = GREEN;
    ctx.lineWidth = Math.max(2, R * 0.16);
    ctx.beginPath();
    ctx.arc(0, 0, R * 0.52, startA, endA);
    ctx.stroke();

    ctx.strokeStyle = GREEN_MID;
    ctx.lineWidth = Math.max(2, R * 0.14);
    ctx.beginPath();
    ctx.arc(0, 0, R * 0.88, startA, endA);
    ctx.stroke();

    ctx.restore();
  }

  /**
   * 1. SIGNAL INTRO (0.0s .. 0.82s)
   * Concentric logo arcs pulse like a broadcast signal and burst into the hook text.
   * Translucent so hook text remains visible at t=0 and reaches 100% crispness by ~0.75s.
   */
  function drawSignalIntro(ctx, t, styleId) {
    const dur = 0.82;
    if (t < 0 || t > dur) return;
    const W = 1080, H = 1920;
    const cx = W * 0.5, cy = H * 0.44;
    const p = clamp01(t / dur);

    // Smooth fade-out starting at 0.48s so hook is 100% clear by 0.80s
    const masterAlpha = p < 0.55 ? 1.0 : (1 - easeOutCubic((p - 0.55) / 0.45));
    if (masterAlpha <= 0.005) return;

    ctx.save();

    // Subtle dark radial vignette behind pulse (never fully opaque so t=0 hook QC passes)
    const bgA = (p < 0.45 ? 0.52 : 0.52 * (1 - easeOutCubic((p - 0.45) / 0.55)));
    const rad = ctx.createRadialGradient(cx, cy, 20, cx, cy, 520);
    rad.addColorStop(0, "rgba(5, 8, 5, " + bgA.toFixed(3) + ")");
    rad.addColorStop(0.65, "rgba(11, 26, 14, " + (bgA * 0.45).toFixed(3) + ")");
    rad.addColorStop(1, "rgba(5, 8, 5, 0)");
    ctx.fillStyle = rad;
    ctx.fillRect(0, 0, W, H);

    // Style-tailored intro accents
    ctx.save();
    ctx.globalAlpha = masterAlpha;
    if (styleId === "cinematic_dark") {
      // Anamorphic green horizontal lens streak
      const streakW = 140 + 760 * easeOutCubic(p * 1.4);
      const lg = ctx.createLinearGradient(cx - streakW / 2, cy, cx + streakW / 2, cy);
      lg.addColorStop(0, "rgba(127,227,90,0)");
      lg.addColorStop(0.5, "rgba(127,227,90,0.42)");
      lg.addColorStop(1, "rgba(127,227,90,0)");
      ctx.fillStyle = lg;
      ctx.fillRect(cx - streakW / 2, cy - 3, streakW, 6);
    } else if (styleId === "news_tech") {
      // Radar reticle ticks
      ctx.strokeStyle = "rgba(127,227,90,0.42)";
      ctx.lineWidth = 2.5;
      const rr = 145 + 90 * easeOutCubic(p);
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2 + p * 0.6;
        ctx.beginPath();
        ctx.moveTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr);
        ctx.lineTo(cx + Math.cos(a) * (rr + 16), cy + Math.sin(a) * (rr + 16));
        ctx.stroke();
      }
    } else if (styleId === "split_story") {
      // Twin flanking accent bars expanding outward
      const dx = 90 + 260 * easeOutCubic(p);
      ctx.strokeStyle = GREEN;
      ctx.lineWidth = 5;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(cx - dx, cy); ctx.lineTo(cx - dx - 54, cy);
      ctx.moveTo(cx + dx, cy); ctx.lineTo(cx + dx + 54, cy);
      ctx.stroke();
    }
    ctx.restore();

    // 3 expanding broadcast pulse rings
    const ringCount = 3;
    for (let i = 0; i < ringCount; i++) {
      const rp = clamp01((t - i * 0.11) / 0.62);
      if (rp <= 0) continue;
      const r = 42 + easeOutCubic(rp) * (310 + i * 55);
      const a = (1 - rp) * 0.68 * masterAlpha;
      ctx.save();
      ctx.strokeStyle = i === 0 ? GREEN : GREEN_MID;
      ctx.lineWidth = styleId === "minimal_editorial" ? 2.2 : (styleId === "bold_kinetic" ? 7.5 : 4.5);
      if (styleId === "notebook_card") ctx.setLineDash([12, 10]);
      ctx.globalAlpha = a;
      ctx.shadowColor = GREEN;
      ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.arc(cx, cy, r, Math.PI * 0.67, Math.PI * 2.33);
      ctx.stroke();
      ctx.restore();
    }

    // Center Readers Mix logo arcs popping in and bursting into hook
    const pop = p < 0.35
      ? easeOutBack(p / 0.35)
      : (1.0 + easeOutCubic((p - 0.35) / 0.65) * 0.55);
    ctx.save();
    ctx.shadowColor = GREEN;
    ctx.shadowBlur = 28;
    drawLogoArcs(ctx, cx, cy, 88, masterAlpha * 0.95, pop);
    ctx.restore();

    ctx.restore();
  }

  /**
   * 2. VOICE-REACTIVE SIGNAL WAVES
   * Subtle concentric logo arcs near the top-left handle/logo reacting to voice amplitude.
   */
  function drawVoiceWaves(ctx, cx, cy, amp, t, styleId) {
    const a = clamp01(amp || 0);
    ctx.save();
    ctx.translate(cx, cy);

    // Subtle concentric signal ripples expanding from the logo icon
    for (let i = 0; i < 3; i++) {
      const phase = ((t * 1.35 + i * 0.33) % 1);
      const r = 24 + phase * (16 + a * 26);
      const al = (1 - phase) * (0.14 + a * 0.62);
      ctx.strokeStyle = i === 0 ? GREEN : GREEN_MID;
      ctx.lineWidth = styleId === "minimal_editorial" ? 1.6 : 2.4;
      ctx.globalAlpha = al;
      ctx.beginPath();
      ctx.arc(0, 0, r, Math.PI * 0.67, Math.PI * 2.33);
      ctx.stroke();
    }

    // Compact 4-bar voice-reactive signal meter right beside @readersmix handle
    const mx = 228, my = 0;
    const heights = [0.55, 1.0, 0.78, 0.45];
    for (let b = 0; b < 4; b++) {
      const osc = 0.5 + 0.5 * Math.sin(t * (9 + b * 2.3) + b * 1.4);
      const h = 5 + (a * 20 + 2) * heights[b] * (0.45 + 0.55 * osc);
      ctx.fillStyle = b % 2 === 0 ? GREEN : GREEN_MID;
      ctx.globalAlpha = 0.38 + a * 0.60;
      roundRect(ctx, mx + b * 8, my - h / 2, 4.5, h, 2.2);
      ctx.fill();
    }

    ctx.restore();
  }

  /**
   * 3. BRAND MASCOT — "Mixie", the Readers Mix studio host.
   * Friendly neon-green & chalk reader with oversized headphones echoing the logo arcs.
   * Options:
   *   x, y        : center anchor
   *   scale       : 1.0 = ~210px tall bust (or ~340px fullBody)
   *   expr        : "happy" | "shocked" | "thinking" | "sad" | "talking"
   *   gesture     : "wave" | "point" | "think" | "celebrate" | "shrug" | "react"
   *   t           : time in seconds
   *   amp         : 0..1 voice amplitude (drives lip-sync + background signal rings)
   *   speaking    : boolean
   *   facing      : 1 (right, default) | -1 (left)
   *   fullBody    : boolean (true for animated_characters stage)
   *   showBadge   : boolean (dark studio ring + voice-reactive waves behind bust)
   *   pop         : 0..1 entrance scale/slide progress
   */
  function drawMascot(ctx, opts) {
    const o = opts || {};
    const x = o.x != null ? o.x : 140;
    const y = o.y != null ? o.y : 1260;
    const sc = o.scale != null ? o.scale : 1.0;
    const expr = EXPRESSIONS.includes(o.expr) ? o.expr : "happy";
    const gesture = GESTURES.includes(o.gesture) ? o.gesture : "wave";
    const t = o.t || 0;
    const amp = clamp01(o.amp || 0);
    const speaking = !!o.speaking || expr === "talking";
    const facing = o.facing === -1 ? -1 : 1;
    const fullBody = !!o.fullBody;
    const showBadge = o.showBadge !== false && !fullBody;
    const pop = o.pop == null ? 1.0 : clamp01(o.pop);
    if (pop <= 0.01) return;

    const bob = Math.sin(t * 3.1) * 3.2;
    const headTilt =
      gesture === "think" ? -0.10 :
      gesture === "shrug" ? 0.08 :
      gesture === "react" ? 0.06 * Math.sin(t * 9) :
      gesture === "wave" ? Math.sin(t * 4.5) * 0.05 :
      Math.sin(t * 2.1) * 0.025;

    // Natural blink every ~3.4 seconds
    const blinkCycle = t % 3.4;
    const isBlinking = expr !== "shocked" && expr !== "happy" && blinkCycle > 3.26;

    ctx.save();
    ctx.translate(x, y);
    ctx.scale(sc * pop, sc * pop);

    // Optional studio medallion + voice-reactive concentric signal waves behind the bust
    if (showBadge) {
      // Expanding voice-reactive signal rings
      for (let i = 0; i < 2; i++) {
        const rp = ((t * 0.9 + i * 0.5) % 1);
        const rr = 96 + rp * (22 + amp * 30);
        ctx.save();
        ctx.strokeStyle = i === 0 ? GREEN : GREEN_MID;
        ctx.lineWidth = 2.6;
        ctx.globalAlpha = (1 - rp) * (0.20 + amp * 0.55);
        ctx.beginPath();
        ctx.arc(0, 6, rr, Math.PI * 0.67, Math.PI * 2.33);
        ctx.stroke();
        ctx.restore();
      }
      // Dark studio circle backing so mascot is always crisp over any background
      ctx.save();
      const bgGrad = ctx.createRadialGradient(0, -8, 12, 0, 2, 94);
      bgGrad.addColorStop(0, BG_TOP);
      bgGrad.addColorStop(0.7, BG_MID);
      bgGrad.addColorStop(1, BG_DEEP);
      ctx.fillStyle = bgGrad;
      ctx.strokeStyle = GREEN;
      ctx.lineWidth = 3.2;
      ctx.shadowColor = GREEN;
      ctx.shadowBlur = 14 + amp * 14;
      ctx.beginPath();
      ctx.arc(0, 2, 92, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    }

    ctx.save();
    ctx.translate(0, bob + 10);
    ctx.scale(facing, 1);

    // ---- FULL BODY LEGS (when used on animated_characters stage) ----
    if (fullBody) {
      const walkPhase = o.walkPhase || 0;
      const stride = o.stride || 0;
      const lFootX = -16 + Math.sin(walkPhase) * stride;
      const rFootX = 16 - Math.sin(walkPhase) * stride;
      const lFootY = 128 - Math.max(0, Math.cos(walkPhase)) * stride * 0.35;
      const rFootY = 128 - Math.max(0, -Math.cos(walkPhase)) * stride * 0.35;

      ctx.strokeStyle = INK;
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(-14, 78); ctx.lineTo(lFootX, lFootY); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(14, 78); ctx.lineTo(rFootX, rFootY); ctx.stroke();

      ctx.strokeStyle = DIM;
      ctx.lineWidth = 5.5;
      ctx.beginPath(); ctx.moveTo(-14, 78); ctx.lineTo(lFootX, lFootY); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(14, 78); ctx.lineTo(rFootX, rFootY); ctx.stroke();

      // Cute neon-trimmed studio sneakers
      for (const [fx, fy] of [[lFootX, lFootY], [rFootX, rFootY]]) {
        ctx.fillStyle = BG_MID;
        ctx.strokeStyle = INK;
        ctx.lineWidth = 3.5;
        roundRect(ctx, fx - 12, fy - 6, 28, 14, 7);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = GREEN;
        roundRect(ctx, fx - 9, fy + 4, 22, 3.5, 2);
        ctx.fill();
      }
    }

    // ---- TORSO / STUDIO HOODIE ----
    const shoulderLift = gesture === "shrug" ? -6 : (gesture === "celebrate" ? -4 : 0);
    ctx.save();
    ctx.translate(0, shoulderLift);
    ctx.fillStyle = BG_MID;
    ctx.strokeStyle = INK;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(-36, 36);
    ctx.quadraticCurveTo(-40, 66, -32, 80);
    ctx.lineTo(32, 80);
    ctx.quadraticCurveTo(40, 66, 36, 36);
    ctx.quadraticCurveTo(0, 26, -36, 36);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    // Neon green hoodie collar trim
    ctx.strokeStyle = GREEN;
    ctx.lineWidth = 4.2;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(0, 34, 22, 0.25, Math.PI - 0.25);
    ctx.stroke();

    // Tiny chest Readers Mix emblem
    drawLogoArcs(ctx, 0, 59, 11, 0.95, 1.0);
    ctx.restore();

    // ---- ARMS & GESTURES ----
    function drawArm(sx, sy, ex, ey, hx, hy) {
      ctx.save();
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      // Sleeve outline
      ctx.strokeStyle = INK;
      ctx.lineWidth = 15;
      ctx.beginPath(); ctx.moveTo(sx, sy); ctx.quadraticCurveTo(ex, ey, hx, hy); ctx.stroke();
      // Sleeve fill
      ctx.strokeStyle = BG_TOP;
      ctx.lineWidth = 9;
      ctx.beginPath(); ctx.moveTo(sx, sy); ctx.quadraticCurveTo(ex, ey, hx, hy); ctx.stroke();
      // Neon cuff band
      ctx.fillStyle = GREEN;
      ctx.beginPath(); ctx.arc(hx, hy, 9.5, 0, Math.PI * 2); ctx.fill();
      // Chalk hand mitten
      ctx.fillStyle = CHALK;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3.2;
      ctx.beginPath(); ctx.arc(hx, hy, 10.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.restore();
    }

    const waveAng = Math.sin(t * 10.5) * 14;
    const bounceY = Math.sin(t * 7.5) * 5;
    if (gesture === "wave") {
      drawArm(-32, 46, -46, 62, -38, 72);
      drawArm(32, 44, 58, 22, 64 + waveAng * 0.45, -14 + Math.abs(waveAng) * 0.2);
      // Cute wave motion arcs
      ctx.save();
      ctx.strokeStyle = GREEN;
      ctx.lineWidth = 2.6;
      ctx.lineCap = "round";
      ctx.globalAlpha = 0.78;
      ctx.beginPath(); ctx.arc(64, -14, 21, -1.1, -0.2); ctx.stroke();
      ctx.beginPath(); ctx.arc(64, -14, 29, -1.0, -0.3); ctx.stroke();
      ctx.restore();
    } else if (gesture === "point") {
      drawArm(-32, 46, -44, 62, -34, 72);
      const px = 70 + Math.sin(t * 5) * 3;
      const py = -16 + Math.cos(t * 5) * 3;
      drawArm(32, 42, 54, 18, px, py);
      // Glowing neon pointer spark
      ctx.save();
      ctx.strokeStyle = GREEN;
      ctx.lineWidth = 3;
      ctx.lineCap = "round";
      ctx.shadowColor = GREEN; ctx.shadowBlur = 10;
      for (let i = 0; i < 4; i++) {
        const a = -0.7 + i * 0.45;
        ctx.beginPath();
        ctx.moveTo(px + Math.cos(a) * 15, py + Math.sin(a) * 15);
        ctx.lineTo(px + Math.cos(a) * 24, py + Math.sin(a) * 24);
        ctx.stroke();
      }
      ctx.restore();
    } else if (gesture === "think") {
      drawArm(-32, 46, -44, 64, -30, 74);
      // Floating neon thought dots
      ctx.save();
      ctx.fillStyle = GREEN;
      ctx.shadowColor = GREEN; ctx.shadowBlur = 8;
      for (let i = 0; i < 3; i++) {
        const dy = Math.sin(t * 3.5 + i * 1.1) * 3;
        ctx.globalAlpha = 0.55 + 0.45 * ((i + 1) / 3);
        ctx.beginPath();
        ctx.arc(54 + i * 12, -32 - i * 12 + dy, 3.5 + i * 1.4, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    } else if (gesture === "celebrate") {
      drawArm(-32, 42, -56, 12, -54, -26 + bounceY);
      drawArm(32, 42, 56, 12, 54, -26 - bounceY);
      // Twinkling neon stars
      ctx.save();
      ctx.strokeStyle = GREEN;
      ctx.lineWidth = 2.6;
      ctx.lineCap = "round";
      ctx.shadowColor = GREEN; ctx.shadowBlur = 10;
      for (const [sx, sy] of [[-66, -48], [66, -46], [0, -78]]) {
        const s = 5 + 2.5 * Math.sin(t * 7 + sx);
        ctx.beginPath();
        ctx.moveTo(sx - s, sy); ctx.lineTo(sx + s, sy);
        ctx.moveTo(sx, sy - s); ctx.lineTo(sx, sy + s);
        ctx.stroke();
      }
      ctx.restore();
    } else if (gesture === "shrug") {
      drawArm(-32, 40, -56, 42, -62, 18);
      drawArm(32, 40, 56, 42, 62, 18);
    } else {
      // "react": energetic leaning-in emphasis
      drawArm(-32, 44, -54, 34, -48, 12 + bounceY * 0.5);
      drawArm(32, 44, 54, 34, 48, 12 - bounceY * 0.5);
      ctx.save();
      ctx.strokeStyle = GREEN;
      ctx.lineWidth = 2.8;
      ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(58, -36); ctx.lineTo(72, -46); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(64, -20); ctx.lineTo(78, -24); ctx.stroke();
      ctx.restore();
    }

    // ---- HEAD + SIGNATURE HEADPHONES WITH LOGO ARCS ----
    ctx.save();
    ctx.translate(0, -10);
    ctx.rotate(headTilt);

    // 2 glowing concentric signal arcs above the headband (logo echo!)
    const arcPulse = 1 + amp * 0.14 + Math.sin(t * 4) * 0.03;
    ctx.save();
    ctx.translate(0, -45);
    ctx.scale(arcPulse, arcPulse);
    ctx.strokeStyle = GREEN;
    ctx.lineCap = "round";
    ctx.shadowColor = GREEN;
    ctx.shadowBlur = 12 + amp * 12;
    ctx.lineWidth = 4.2;
    ctx.beginPath(); ctx.arc(0, 14, 20, Math.PI * 1.20, Math.PI * 1.80); ctx.stroke();
    ctx.strokeStyle = GREEN_MID;
    ctx.lineWidth = 3.4;
    ctx.globalAlpha = 0.72 + amp * 0.28;
    ctx.beginPath(); ctx.arc(0, 14, 31, Math.PI * 1.22, Math.PI * 1.78); ctx.stroke();
    ctx.restore();

    // Headphone headband arch
    ctx.strokeStyle = INK;
    ctx.lineWidth = 14;
    ctx.lineCap = "round";
    ctx.beginPath(); ctx.arc(0, -2, 46, Math.PI * 1.03, Math.PI * 1.97); ctx.stroke();
    ctx.strokeStyle = GREEN;
    ctx.lineWidth = 7.5;
    ctx.beginPath(); ctx.arc(0, -2, 46, Math.PI * 1.05, Math.PI * 1.95); ctx.stroke();

    // Rounded studio head (chalk-white with crisp dark ink outline)
    ctx.fillStyle = CHALK;
    ctx.strokeStyle = INK;
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.arc(0, 0, 41, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Subtle soft shading on lower cheek
    ctx.save();
    ctx.beginPath(); ctx.arc(0, 0, 39, 0, Math.PI * 2); ctx.clip();
    ctx.fillStyle = "rgba(11, 26, 14, 0.08)";
    ctx.beginPath(); ctx.arc(-4, 22, 38, 0, Math.PI * 2); ctx.fill();
    ctx.restore();

    // Chunky studio headphone earcups (left & right)
    for (const side of [-1, 1]) {
      ctx.save();
      ctx.translate(side * 42, 0);
      ctx.fillStyle = BG_MID;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3.8;
      roundRect(ctx, -11, -20, 22, 40, 10);
      ctx.fill(); ctx.stroke();
      // Glowing neon green ring accent on earcup
      ctx.fillStyle = GREEN;
      ctx.shadowColor = GREEN;
      ctx.shadowBlur = 8 + amp * 10;
      roundRect(ctx, side > 0 ? 1 : -7, -11, 6, 22, 3);
      ctx.fill();
      ctx.restore();
    }

    // ---- FACE: EYES, BROWS, CHEEKS, LIP-SYNC MOUTH ----
    const eyeY = -4;
    const eyeX = 14;

    // Subtle neon cheek glow when happy or celebrating
    if (expr === "happy" || gesture === "celebrate") {
      ctx.fillStyle = "rgba(127, 227, 90, 0.34)";
      ctx.beginPath(); ctx.ellipse(-22, 8, 7, 4.2, 0, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(22, 8, 7, 4.2, 0, 0, Math.PI * 2); ctx.fill();
    }

    // Eyes
    ctx.strokeStyle = INK;
    ctx.fillStyle = INK;
    ctx.lineCap = "round";
    if (isBlinking) {
      ctx.lineWidth = 3.6;
      ctx.beginPath(); ctx.moveTo(-eyeX - 6, eyeY); ctx.lineTo(-eyeX + 6, eyeY); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(eyeX - 6, eyeY); ctx.lineTo(eyeX + 6, eyeY); ctx.stroke();
    } else if (expr === "happy" && gesture === "celebrate") {
      // Joyful crescent eyes ^ ^
      ctx.lineWidth = 4.0;
      ctx.beginPath(); ctx.arc(-eyeX, eyeY + 3, 7.5, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
      ctx.beginPath(); ctx.arc(eyeX, eyeY + 3, 7.5, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
    } else if (expr === "shocked") {
      // Wide expressive eyes
      for (const sx of [-eyeX, eyeX]) {
        ctx.fillStyle = "#FFFFFF";
        ctx.strokeStyle = INK;
        ctx.lineWidth = 3.4;
        ctx.beginPath(); ctx.arc(sx, eyeY, 9.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = INK;
        ctx.beginPath(); ctx.arc(sx + 1, eyeY, 4.2, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = GREEN;
        ctx.beginPath(); ctx.arc(sx + 2.5, eyeY - 2, 1.8, 0, Math.PI * 2); ctx.fill();
      }
      // Raised surprised brows
      ctx.lineWidth = 3.2;
      ctx.beginPath(); ctx.arc(-eyeX, eyeY - 12, 8, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
      ctx.beginPath(); ctx.arc(eyeX, eyeY - 12, 8, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
    } else {
      // Friendly crisp studio eyes with white & green catchlights
      const gazeX = expr === "thinking" ? 3.2 : 1.0;
      const gazeY = expr === "thinking" ? -2.0 : (expr === "sad" ? 1.8 : 0);
      for (const sx of [-eyeX, eyeX]) {
        ctx.fillStyle = INK;
        ctx.beginPath(); ctx.ellipse(sx, eyeY, 6.2, 7.4, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath(); ctx.arc(sx + gazeX + 1.5, eyeY + gazeY - 2.4, 2.3, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = GREEN;
        ctx.beginPath(); ctx.arc(sx + gazeX - 1.5, eyeY + gazeY + 2.2, 1.3, 0, Math.PI * 2); ctx.fill();
      }
      // Brows
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3.2;
      if (expr === "thinking") {
        ctx.beginPath(); ctx.moveTo(-eyeX - 7, eyeY - 12); ctx.lineTo(-eyeX + 6, eyeY - 11); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(eyeX - 6, eyeY - 14); ctx.quadraticCurveTo(eyeX, eyeY - 19, eyeX + 7, eyeY - 13); ctx.stroke();
      } else if (expr === "sad") {
        ctx.beginPath(); ctx.moveTo(-eyeX - 7, eyeY - 9); ctx.lineTo(-eyeX + 6, eyeY - 14); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(eyeX - 6, eyeY - 14); ctx.lineTo(eyeX + 7, eyeY - 9); ctx.stroke();
      } else {
        ctx.beginPath(); ctx.arc(-eyeX, eyeY - 10, 7, Math.PI * 1.18, Math.PI * 1.82); ctx.stroke();
        ctx.beginPath(); ctx.arc(eyeX, eyeY - 10, 7, Math.PI * 1.18, Math.PI * 1.82); ctx.stroke();
      }
    }

    // Mouth (voice-reactive lip-sync when speaking!)
    const mouthY = 14;
    ctx.strokeStyle = INK;
    ctx.fillStyle = INK;
    ctx.lineWidth = 3.4;
    if (expr === "shocked") {
      ctx.beginPath();
      ctx.ellipse(0, mouthY + 2, 7.5, 9.5 + amp * 3, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = GREEN;
      ctx.beginPath(); ctx.ellipse(0, mouthY + 6, 4.2, 2.5, 0, 0, Math.PI * 2); ctx.fill();
    } else if (speaking && (expr === "talking" || amp > 0.12)) {
      const openH = 3.5 + (amp > 0.08 ? amp * 9.5 : (0.5 + 0.5 * Math.sin(t * 19)) * 7.5);
      ctx.beginPath();
      ctx.ellipse(0, mouthY + 1, 9.5, openH, 0, 0, Math.PI * 2);
      ctx.fill();
      if (openH > 5.5) {
        ctx.fillStyle = GREEN_MID;
        ctx.beginPath(); ctx.ellipse(0, mouthY + openH * 0.45, 5.2, 2.6, 0, 0, Math.PI * 2); ctx.fill();
      }
    } else if (expr === "sad") {
      ctx.beginPath();
      ctx.arc(0, mouthY + 9, 9, Math.PI * 1.18, Math.PI * 1.82);
      ctx.stroke();
    } else if (expr === "thinking") {
      ctx.beginPath();
      ctx.moveTo(-7, mouthY + 2);
      ctx.quadraticCurveTo(0, mouthY - 1, 8, mouthY + 3);
      ctx.stroke();
    } else {
      // Warm friendly smile (big cheerful grin when celebrating or waving)
      if (gesture === "celebrate") {
        ctx.fillStyle = INK;
        ctx.beginPath();
        ctx.arc(0, mouthY - 2, 11.5, 0.08 * Math.PI, 0.92 * Math.PI);
        ctx.closePath();
        ctx.fill();
        ctx.fillStyle = GREEN;
        ctx.beginPath();
        ctx.ellipse(0, mouthY + 5.5, 5.5, 2.8, 0, 0, Math.PI * 2);
        ctx.fill();
      } else {
        ctx.lineWidth = 3.8;
        ctx.beginPath();
        ctx.arc(0, mouthY - 4, 12, 0.16 * Math.PI, 0.84 * Math.PI);
        ctx.stroke();
      }
    }

    ctx.restore(); // head
    if (gesture === "think") {
      drawArm(30, 48, 40, 32, 16, 20);
    }
    ctx.restore(); // facing + bob
    ctx.restore(); // root
  }

  global.RMMascot = {
    EXPRESSIONS: EXPRESSIONS,
    GESTURES: GESTURES,
    drawLogoArcs: drawLogoArcs,
    drawSignalIntro: drawSignalIntro,
    drawVoiceWaves: drawVoiceWaves,
    drawMascot: drawMascot,
  };
})(window);

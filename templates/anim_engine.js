/* Readers Mix — Original 2D Flat-Vector Character Animation Engine (Canvas 2D)
 * Hierarchical forward-kinematics rigs, eased keyframe action library,
 * painterly coded backgrounds, camera punch-in & shake, and RTL Arabic labels.
 */
(function (global) {
  "use strict";

  const W = 1080;
  const H = 1920;
  const GROUND_Y = 1245;
  const INK = "#181B22";

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function lerp(a, b, t) { return a + (b - a) * t; }
  function easeOutCubic(t) { t = clamp01(t); return 1 - Math.pow(1 - t, 3); }
  function easeInOutCubic(t) { t = clamp01(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; }
  function easeOutBack(t) {
    t = clamp01(t);
    const c1 = 1.65, c3 = c1 + 1;
    return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
  }

  function roundRectPath(ctx, x, y, w, h, r) {
    const rr = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.arcTo(x + w, y, x + w, y + h, rr);
    ctx.arcTo(x + w, y + h, x, y + h, rr);
    ctx.arcTo(x, y + h, x, y, rr);
    ctx.arcTo(x, y, x + w, y, rr);
    ctx.closePath();
  }

  // =========================================================================
  // 1. PAINTERLY / FLAT CODED BACKGROUNDS (with subtle parallax)
  // =========================================================================
  function drawBackground(ctx, bgName, localT, sceneDur, camP) {
    const px = (camP - 0.5) * 44;
    const name = String(bgName || "forest").toLowerCase();
    const GREEN = "#7FE35A";

    // Shared dark brand studio sky: deep black with a soft emerald glow behind the stage
    const sky = ctx.createLinearGradient(0, 0, 0, GROUND_Y);
    sky.addColorStop(0, "#050805");
    sky.addColorStop(0.55, "#0B1A0E");
    sky.addColorStop(1, "#15311B");
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, GROUND_Y);

    const glow = ctx.createRadialGradient(540 - px * 0.2, 900, 40, 540 - px * 0.2, 900, 720);
    glow.addColorStop(0, "rgba(127, 227, 90, 0.16)");
    glow.addColorStop(1, "rgba(127, 227, 90, 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, W, GROUND_Y + 40);

    const ground = (top, bottom) => {
      const g = ctx.createLinearGradient(0, GROUND_Y - 30, 0, H);
      g.addColorStop(0, top);
      g.addColorStop(1, bottom);
      ctx.fillStyle = g;
      ctx.fillRect(0, GROUND_Y - 18, W, H - GROUND_Y + 18);
      // neon green horizon rim light
      ctx.strokeStyle = "rgba(127, 227, 90, 0.55)";
      ctx.lineWidth = 3;
      ctx.shadowColor = GREEN;
      ctx.shadowBlur = 18;
      ctx.beginPath(); ctx.moveTo(0, GROUND_Y - 18); ctx.lineTo(W, GROUND_Y - 18); ctx.stroke();
      ctx.shadowBlur = 0;
    };

    if (name === "studio") {
      ground("#0B1A0E", "#050805");
      return;
    }
    if (name === "room") {
      // Architectural depth behind the existing window and frame. Low
      // contrast preserves the silhouette and avoids competing with captions.
      ctx.save();
      ctx.strokeStyle = "rgba(174,185,174,0.10)";
      ctx.lineWidth = 2;
      for (let i=0;i<5;i++) {
        const x=55+i*244-px*0.18;
        ctx.beginPath();ctx.moveTo(x,480);ctx.lineTo(x,GROUND_Y-25);ctx.stroke();
      }
      const shelfX=700-px*0.25;
      ctx.fillStyle="#0B1A0E";
      roundRectPath(ctx,shelfX,800,270,340,12);ctx.fill();
      ctx.strokeStyle="rgba(127,227,90,0.18)";ctx.lineWidth=3;
      roundRectPath(ctx,shelfX,800,270,340,12);ctx.stroke();
      for(let row=0;row<3;row++){
        const y=900+row*105;
        ctx.fillStyle="#15311B";ctx.fillRect(shelfX+12,y,246,8);
        for(let book=0;book<6;book++){
          const h=38+((row*17+book*13)%43);
          ctx.fillStyle=book%3===0?"#345039":"#213527";
          ctx.fillRect(shelfX+20+book*38,y-h,24,h);
        }
      }
      ctx.restore();
      // Dark room: window with green night glow, framed line-art, baseboard
      const wx = 120 - px * 0.35, wy = 560, ww = 290, wh = 340;
      ctx.fillStyle = "#07140A";
      roundRectPath(ctx, wx, wy, ww, wh, 14); ctx.fill();
      ctx.strokeStyle = "rgba(127,227,90,0.75)"; ctx.lineWidth = 8;
      ctx.shadowColor = GREEN; ctx.shadowBlur = 16;
      roundRectPath(ctx, wx, wy, ww, wh, 14); ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(wx + ww / 2, wy); ctx.lineTo(wx + ww / 2, wy + wh);
      ctx.moveTo(wx, wy + wh / 2); ctx.lineTo(wx + ww, wy + wh / 2);
      ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.fillStyle = "rgba(127,227,90,0.10)";
      ctx.beginPath(); ctx.arc(wx + 200, wy + 110, 46, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "rgba(127,227,90,0.55)"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(wx + 200, wy + 110, 40, 0, Math.PI * 2); ctx.stroke();

      const ax = 690 - px * 0.35, ay = 600;
      ctx.strokeStyle = "rgba(201,214,201,0.45)"; ctx.lineWidth = 6;
      roundRectPath(ctx, ax, ay, 210, 170, 8); ctx.stroke();
      ctx.strokeStyle = "rgba(127,227,90,0.7)"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(ax + 30, ay + 130); ctx.lineTo(ax + 90, ay + 60); ctx.lineTo(ax + 130, ay + 105); ctx.lineTo(ax + 180, ay + 45); ctx.stroke();

      ctx.fillStyle = "#0B1A0E";
      ctx.fillRect(0, GROUND_Y - 52, W, 34);
      ground("#0B1A0E", "#050805");
      ctx.strokeStyle = "rgba(174,185,174,0.12)"; ctx.lineWidth = 3;
      for (let fy = GROUND_Y + 55; fy < H; fy += 68) { ctx.beginPath(); ctx.moveTo(0, fy); ctx.lineTo(W, fy); ctx.stroke(); }
      return;
    }

    if (name === "office") {
      const wx = 110 - px * 0.3, wy = 540, ww = 340, wh = 420;
      ctx.fillStyle = "#07140A";
      roundRectPath(ctx, wx, wy, ww, wh, 12); ctx.fill();
      ctx.strokeStyle = "rgba(127,227,90,0.6)"; ctx.lineWidth = 7; ctx.stroke();
      // night city lights in green/grey
      for (let i = 0; i < 18; i++) {
        const lx = wx + 24 + ((i * 53) % (ww - 50));
        const ly = wy + 180 + ((i * 71) % (wh - 210));
        ctx.fillStyle = i % 3 === 0 ? "rgba(127,227,90,0.55)" : "rgba(174,185,174,0.30)";
        ctx.fillRect(lx, ly, 16, 22);
      }
      const bx = 670 - px * 0.35, by0 = 600, bw = 270, bh = 460;
      ctx.fillStyle = "#0B1A0E";
      ctx.strokeStyle = "rgba(174,185,174,0.35)"; ctx.lineWidth = 5;
      roundRectPath(ctx, bx, by0, bw, bh, 10); ctx.fill(); ctx.stroke();
      for (let row = 0; row < 3; row++) {
        const sy = by0 + 26 + row * 140;
        let cx = bx + 24;
        for (let k = 0; k < 6; k++) {
          const bwk = 26 + ((row * 7 + k * 5) % 14);
          const bhk = 72 + ((row * 3 + k * 11) % 28);
          ctx.fillStyle = (row + k) % 3 === 0 ? "rgba(127,227,90,0.55)" : "rgba(174,185,174,0.28)";
          roundRectPath(ctx, cx, sy + 112 - bhk, bwk, bhk, 4); ctx.fill();
          cx += bwk + 6;
        }
        ctx.strokeStyle = "rgba(127,227,90,0.35)"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(bx + 14, sy + 116); ctx.lineTo(bx + bw - 14, sy + 116); ctx.stroke();
      }
      ground("#0B1A0E", "#050805");
      return;
    }

    if (name === "street") {
      // Dark city skyline with green-lit windows and a neon streetlamp
      ctx.fillStyle = "#07140A";
      const bldgs = [[40, 260, 140], [170, 340, 130], [290, 220, 160], [440, 380, 150], [580, 290, 140], [710, 360, 170], [870, 250, 180]];
      for (const [bx, bh, bw] of bldgs) {
        ctx.fillStyle = "#07140A";
        ctx.fillRect(bx - px * 0.25, GROUND_Y - bh - 40, bw, bh + 40);
        ctx.strokeStyle = "rgba(127,227,90,0.22)"; ctx.lineWidth = 2;
        ctx.strokeRect(bx - px * 0.25, GROUND_Y - bh - 40, bw, bh + 40);
        for (let wy = GROUND_Y - bh - 10; wy < GROUND_Y - 70; wy += 44) {
          for (let wx = bx + 20; wx < bx + bw - 25; wx += 36) {
            const on = ((wx * 7 + wy * 3) % 5) !== 0;
            ctx.fillStyle = on ? "rgba(127,227,90,0.38)" : "rgba(174,185,174,0.10)";
            ctx.fillRect(wx - px * 0.25, wy, 18, 24);
          }
        }
      }
      const lx = 870 - px * 0.5;
      ctx.strokeStyle = "#AEB9AE"; ctx.lineWidth = 12;
      ctx.beginPath(); ctx.moveTo(lx, GROUND_Y); ctx.lineTo(lx, 640); ctx.lineTo(lx - 70, 640); ctx.stroke();
      const lg = ctx.createRadialGradient(lx - 70, 655, 6, lx - 70, 655, 130);
      lg.addColorStop(0, "rgba(127, 227, 90, 0.75)");
      lg.addColorStop(1, "rgba(127, 227, 90, 0)");
      ctx.fillStyle = lg;
      ctx.beginPath(); ctx.arc(lx - 70, 655, 130, 0, Math.PI * 2); ctx.fill();
      ground("#0B1A0E", "#050805");
      ctx.fillStyle = "rgba(127,227,90,0.35)";
      for (let rx = 40; rx < W; rx += 170) ctx.fillRect(rx - px * 0.6, GROUND_Y + 150, 90, 12);
      return;
    }

    if (name === "night_sky") {
      for (let i = 0; i < 46; i++) {
        const sx = ((i * 197 + 53) % 1040) + 20;
        const sy = 300 + ((i * 131 + 19) % 660);
        const tw = 0.35 + 0.65 * Math.abs(Math.sin(localT * 2.2 + i));
        ctx.fillStyle = (i % 4 === 0 ? "rgba(127, 227, 90, " : "rgba(234, 243, 230, ") + (tw * 0.8).toFixed(2) + ")";
        ctx.beginPath(); ctx.arc(sx - px * 0.15, sy, (i % 3 === 0 ? 3.5 : 2), 0, Math.PI * 2); ctx.fill();
      }
      const mx = 830 - px * 0.2, my = 560;
      const mg = ctx.createRadialGradient(mx, my, 40, mx, my, 210);
      mg.addColorStop(0, "rgba(127, 227, 90, 0.30)");
      mg.addColorStop(1, "rgba(127, 227, 90, 0)");
      ctx.fillStyle = mg; ctx.beginPath(); ctx.arc(mx, my, 210, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#EAF3E6"; ctx.beginPath(); ctx.arc(mx, my, 62, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#0B1A0E"; ctx.beginPath(); ctx.arc(mx - 24, my - 12, 54, 0, Math.PI * 2); ctx.fill();

      ctx.fillStyle = "#07140A";
      ctx.beginPath(); ctx.moveTo(0, GROUND_Y);
      ctx.quadraticCurveTo(280 - px * 0.3, 1000, 620 - px * 0.3, 1110);
      ctx.quadraticCurveTo(880 - px * 0.3, 1030, W, 1140);
      ctx.lineTo(W, GROUND_Y); ctx.closePath(); ctx.fill();
      ground("#0B1A0E", "#050805");
      return;
    }

    if (name === "desert") {
      // Night desert: green moon glow, layered dark dunes
      const sx = 270 - px * 0.2, sy = 580;
      const sg = ctx.createRadialGradient(sx, sy, 30, sx, sy, 240);
      sg.addColorStop(0, "rgba(127, 227, 90, 0.45)");
      sg.addColorStop(1, "rgba(127, 227, 90, 0)");
      ctx.fillStyle = sg; ctx.beginPath(); ctx.arc(sx, sy, 240, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "rgba(127,227,90,0.8)"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(sx, sy, 64, 0, Math.PI * 2); ctx.stroke();

      ctx.fillStyle = "#07140A";
      ctx.beginPath(); ctx.moveTo(0, GROUND_Y);
      ctx.quadraticCurveTo(320 - px * 0.3, 960, 680 - px * 0.3, 1090);
      ctx.quadraticCurveTo(920 - px * 0.3, 1010, W, 1120);
      ctx.lineTo(W, GROUND_Y); ctx.closePath(); ctx.fill();
      ground("#0B1A0E", "#050805");
      return;
    }

    // Default "forest" at night: dark trees with green rim light
    const drawTree = (tx, ty, scale) => {
      ctx.save();
      ctx.translate(tx, ty);
      ctx.scale(scale, scale);
      ctx.fillStyle = "#07140A";
      ctx.beginPath();
      ctx.moveTo(-22, 0); ctx.lineTo(-14, -210); ctx.lineTo(14, -210); ctx.lineTo(22, 0);
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = "#0B1A0E";
      ctx.beginPath();
      ctx.arc(0, -250, 95, 0, Math.PI * 2);
      ctx.arc(-68, -210, 72, 0, Math.PI * 2);
      ctx.arc(68, -210, 74, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "rgba(127,227,90,0.45)"; ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(0, -250, 95, Math.PI * 1.05, Math.PI * 1.75);
      ctx.stroke();
      ctx.restore();
    };
    // faint stars
    for (let i = 0; i < 26; i++) {
      const stx = ((i * 211 + 37) % 1040) + 20;
      const sty = 320 + ((i * 97 + 11) % 420);
      ctx.fillStyle = i % 3 === 0 ? "rgba(127,227,90,0.55)" : "rgba(234,243,230,0.45)";
      ctx.beginPath(); ctx.arc(stx, sty, 2.4, 0, Math.PI * 2); ctx.fill();
    }
    ctx.fillStyle = "#07140A";
    ctx.beginPath(); ctx.moveTo(0, GROUND_Y);
    ctx.quadraticCurveTo(260 - px * 0.25, 960, 580 - px * 0.25, 1070);
    ctx.quadraticCurveTo(860 - px * 0.25, 980, W, 1080);
    ctx.lineTo(W, GROUND_Y); ctx.closePath(); ctx.fill();
    drawTree(155 - px * 0.45, GROUND_Y - 12, 1.05);
    drawTree(925 - px * 0.45, GROUND_Y - 10, 1.15);
    drawTree(520 - px * 0.30, GROUND_Y - 45, 0.72);
    ground("#0B1A0E", "#050805");
  }

  // =========================================================================
  // 2. POSE & ACTION KEYFRAME EVALUATOR (Eased Hierarchical Joint Angles)
  // =========================================================================
  function neutralPose() {
    return {
      dx: 0, dy: 0, bodyRot: 0,
      torsoRot: 0, headRot: 0,
      armLA: 0.28, armLB: 0.25,   // back arm upper, forearm
      armRA: -0.25, armRB: -0.30, // front arm upper, forearm
      legLA: 0.10, legLB: 0.05,   // back leg thigh, shin
      legRA: -0.10, legRB: 0.05,  // front leg thigh, shin
      squashX: 1, squashY: 1,
      expr: "normal",
      impactFlash: 0,
      dizzy: 0,
      confetti: 0,
      dust: 0,
      thoughtDots: 0,
    };
  }

  function evalActionPose(action, p, localT, isSpeaking) {
    const pose = neutralPose();
    const act = String(action || "idle").toLowerCase();
    const cyc = localT * 7.5;

    if (act === "idle") {
      const br = Math.sin(localT * 3.1);
      pose.dy = br * 3.5;
      pose.torsoRot = br * 0.025;
      pose.armLA = 0.26 + br * 0.05;
      pose.armRA = -0.24 - br * 0.05;
    } else if (act === "walk") {
      const w = Math.sin(localT * 8.5);
      pose.dy = -Math.abs(w) * 14;
      pose.torsoRot = 0.06;
      pose.legRA = w * 0.52; pose.legRB = Math.max(0, -w) * 0.55;
      pose.legLA = -w * 0.52; pose.legLB = Math.max(0, w) * 0.55;
      pose.armRA = -w * 0.48; pose.armRB = -0.35;
      pose.armLA = w * 0.48; pose.armLB = -0.25;
    } else if (act === "run") {
      const r = Math.sin(localT * 14.5);
      pose.dy = -Math.abs(r) * 26;
      pose.torsoRot = 0.26;
      pose.headRot = -0.12;
      pose.legRA = r * 0.85; pose.legRB = Math.max(0.1, -r * 0.95);
      pose.legLA = -r * 0.85; pose.legLB = Math.max(0.1, r * 0.95);
      pose.armRA = -r * 0.92; pose.armRB = -0.95;
      pose.armLA = r * 0.92; pose.armLB = -0.85;
      pose.dust = 1;
    } else if (act === "jump") {
      if (p < 0.18) {
        const c = easeOutCubic(p / 0.18);
        pose.dy = c * 24;
        pose.squashX = 1 + c * 0.10; pose.squashY = 1 - c * 0.10;
        pose.legRA = -0.45 * c; pose.legRB = 0.85 * c;
        pose.legLA = -0.35 * c; pose.legLB = 0.80 * c;
        pose.armRA = 0.5 * c; pose.armLA = 0.5 * c;
      } else if (p < 0.82) {
        const jp = (p - 0.18) / 0.64;
        pose.dy = -Math.sin(jp * Math.PI) * 195;
        pose.armRA = -2.4; pose.armRB = -0.25;
        pose.armLA = -2.1; pose.armLB = -0.25;
        pose.legRA = -0.35; pose.legRB = 0.55;
        pose.legLA = 0.25; pose.legLB = 0.45;
      } else {
        const lp = (p - 0.82) / 0.18;
        const sq = Math.sin(lp * Math.PI);
        pose.dy = sq * 18;
        pose.squashX = 1 + sq * 0.12; pose.squashY = 1 - sq * 0.10;
      }
    } else if (act === "hug") {
      const e = easeOutBack(Math.min(1, p * 2.2));
      pose.torsoRot = 0.16 * e;
      pose.armRA = -1.35 * e; pose.armRB = -0.35 * e;
      pose.armLA = -1.05 * e; pose.armLB = -0.45 * e;
      pose.expr = "happy";
    } else if (act === "punch" || act === "push") {
      if (p < 0.28) {
        const w = easeOutCubic(p / 0.28);
        pose.torsoRot = -0.22 * w;
        pose.armRA = 0.85 * w; pose.armRB = -1.45 * w;
        pose.armLA = -0.65 * w;
      } else if (p < 0.62) {
        const f = easeOutBack((p - 0.28) / 0.22);
        pose.torsoRot = 0.28 * f;
        pose.dx = 26 * f;
        pose.armRA = -1.52 * f; pose.armRB = -0.05;
        pose.armLA = 0.55; pose.armLB = -0.6;
        pose.impactFlash = Math.max(0, 1 - (p - 0.28) / 0.26);
      } else {
        const s = easeOutCubic((p - 0.62) / 0.38);
        pose.torsoRot = lerp(0.28, 0.05, s);
        pose.armRA = lerp(-1.52, -0.35, s);
      }
      pose.expr = "angry";
    } else if (act === "hit") {
      const f = easeOutCubic(Math.min(1, p * 2.4));
      pose.dx = -42 * Math.sin(Math.min(1, p * 2.0) * Math.PI * 0.5);
      pose.torsoRot = -0.42 * f;
      pose.headRot = -0.28 * f;
      pose.armRA = -2.1 * f; pose.armLA = -1.7 * f;
      pose.legRA = -0.45 * f;
      pose.dizzy = 1;
      pose.expr = "shocked";
    } else if (act === "fall" || act === "fall_flat") {
      const fp = easeOutCubic(Math.min(1, p * 2.2));
      pose.bodyRot = -Math.PI * 0.48 * fp;
      pose.dy = 128 * fp;
      pose.dx = -36 * fp;
      pose.armRA = -1.8 * fp; pose.armLA = -0.9 * fp;
      pose.legRA = 0.25 * fp; pose.legLA = -0.15 * fp;
      pose.dizzy = fp > 0.65 ? 1 : 0;
      pose.dust = (fp > 0.55 && fp < 0.95) ? 1 : 0;
      pose.expr = "shocked";
    } else if (act === "point") {
      const e = easeOutBack(Math.min(1, p * 2.5));
      pose.torsoRot = 0.10 * e;
      pose.armRA = -1.48 * e; pose.armRB = -0.05;
      pose.armLA = 0.35; pose.armLB = 0.30;
    } else if (act === "think") {
      const e = easeOutCubic(Math.min(1, p * 2.4));
      pose.headRot = -0.12 * e;
      pose.armRA = -0.85 * e; pose.armRB = -1.75 * e;
      pose.armLA = 0.45 * e; pose.armLB = -1.15 * e;
      pose.thoughtDots = e;
      pose.expr = "thinking";
    } else if (act === "celebrate") {
      const bounce = Math.abs(Math.sin(cyc));
      pose.dy = -bounce * 46;
      pose.armRA = -2.55 + Math.sin(cyc * 2) * 0.25; pose.armRB = -0.15;
      pose.armLA = -2.35 - Math.sin(cyc * 2) * 0.25; pose.armLB = -0.15;
      pose.legRA = -bounce * 0.22; pose.legLA = bounce * 0.22;
      pose.confetti = 1;
      pose.expr = "happy";
    } else if (act === "facepalm") {
      const e = easeOutCubic(Math.min(1, p * 2.4));
      pose.torsoRot = 0.16 * e;
      pose.headRot = 0.22 * e;
      pose.armRA = -1.25 * e; pose.armRB = -1.85 * e;
      pose.armLA = 0.32;
      pose.expr = "sad";
    } else if (act === "shrug") {
      const e = easeOutBack(Math.min(1, p * 2.4));
      pose.headRot = 0.14 * e;
      pose.armRA = -0.55 * e; pose.armRB = -1.25 * e;
      pose.armLA = 0.55 * e; pose.armLB = 1.25 * e;
      pose.expr = "thinking";
    } else if (act === "sit") {
      pose.dy = 76;
      pose.torsoRot = -0.05;
      pose.legRA = -1.35; pose.legRB = 1.38;
      pose.legLA = -1.25; pose.legLB = 1.32;
      pose.armRA = -0.45; pose.armRB = -0.55;
      pose.armLA = 0.35; pose.armLB = -0.45;
    } else if (act === "talk") {
      const g = Math.sin(localT * 6.5);
      pose.dy = Math.sin(localT * 3.2) * 4;
      pose.headRot = Math.sin(localT * 4.1) * 0.08;
      pose.armRA = -0.65 - Math.abs(g) * 0.45; pose.armRB = -0.85 + g * 0.35;
      pose.armLA = 0.38; pose.armLB = -0.55 + g * 0.25;
      if (isSpeaking) pose.expr = "happy";
    }

    return pose;
  }

  // =========================================================================
  // 3. EXPRESSIVE FACE RENDERER (Synced Mouth Flaps + Emotions)
  // =========================================================================
  function drawFace(ctx, kind, expr, localT, isSpeaking) {
    const isSkel = (kind === "skeleton");
    const isRobot = (kind === "robot");
    const eyeCol = isRobot ? "#7FE35A" : INK;
    const blink = (Math.floor(localT * 10) % 34 === 0);

    // Eyes
    const eyeY = -6;
    const eyeLx = -16, eyeRx = 18;
    ctx.strokeStyle = eyeCol;
    ctx.fillStyle = eyeCol;
    ctx.lineWidth = 4.5;

    if (isSkel) {
      // Iconic hollow expressive skull sockets
      const ry = (expr === "shocked") ? 13 : (blink ? 2.5 : 10);
      const rx = (expr === "shocked") ? 11 : 9.5;
      ctx.beginPath(); ctx.ellipse(eyeLx, eyeY, rx, ry, 0, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(eyeRx, eyeY, rx, ry, 0, 0, Math.PI * 2); ctx.fill();
      // Expressive brow lines above sockets
      if (expr === "angry") {
        ctx.beginPath();
        ctx.moveTo(eyeLx - 10, eyeY - 16); ctx.lineTo(eyeLx + 10, eyeY - 10);
        ctx.moveTo(eyeRx + 10, eyeY - 16); ctx.lineTo(eyeRx - 10, eyeY - 10);
        ctx.stroke();
      } else if (expr === "sad") {
        ctx.beginPath();
        ctx.moveTo(eyeLx - 10, eyeY - 10); ctx.lineTo(eyeLx + 10, eyeY - 16);
        ctx.moveTo(eyeRx + 10, eyeY - 10); ctx.lineTo(eyeRx - 10, eyeY - 16);
        ctx.stroke();
      }
      // Little inverted-heart nose cavity
      ctx.beginPath(); ctx.moveTo(1, 5); ctx.lineTo(-4, 13); ctx.lineTo(6, 13); ctx.closePath(); ctx.fill();
    } else if (blink && expr !== "shocked") {
      ctx.beginPath();
      ctx.moveTo(eyeLx - 7, eyeY); ctx.lineTo(eyeLx + 7, eyeY);
      ctx.moveTo(eyeRx - 7, eyeY); ctx.lineTo(eyeRx + 7, eyeY);
      ctx.stroke();
    } else if (expr === "happy") {
      ctx.beginPath();
      ctx.arc(eyeLx, eyeY + 3, 7, Math.PI, 0);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(eyeRx, eyeY + 3, 7, Math.PI, 0);
      ctx.stroke();
    } else if (expr === "shocked") {
      ctx.fillStyle = "#FFFFFF";
      ctx.beginPath(); ctx.arc(eyeLx, eyeY, 10, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.arc(eyeRx, eyeY, 10, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = eyeCol;
      ctx.beginPath(); ctx.arc(eyeLx, eyeY, 3.8, 0, Math.PI * 2); ctx.arc(eyeRx, eyeY, 3.8, 0, Math.PI * 2); ctx.fill();
    } else {
      ctx.beginPath(); ctx.arc(eyeLx, eyeY, 5.5, 0, Math.PI * 2); ctx.arc(eyeRx, eyeY, 5.5, 0, Math.PI * 2); ctx.fill();
      if (expr === "angry") {
        ctx.beginPath();
        ctx.moveTo(eyeLx - 9, eyeY - 14); ctx.lineTo(eyeLx + 9, eyeY - 8);
        ctx.moveTo(eyeRx + 9, eyeY - 14); ctx.lineTo(eyeRx - 9, eyeY - 8);
        ctx.stroke();
      } else if (expr === "sad" || expr === "thinking") {
        ctx.beginPath();
        ctx.moveTo(eyeLx - 9, eyeY - 9); ctx.lineTo(eyeLx + 8, eyeY - 14);
        ctx.moveTo(eyeRx + 9, eyeY - 9); ctx.lineTo(eyeRx - 8, eyeY - 14);
        ctx.stroke();
      }
    }

    // Mouth (flaps dynamically when speaking!)
    const mY = 22;
    ctx.strokeStyle = eyeCol;
    ctx.fillStyle = isRobot ? "#7FE35A" : (isSkel ? INK : "#07140A");
    ctx.lineWidth = 4.2;

    if (isSpeaking) {
      const flap = 0.35 + 0.65 * Math.abs(Math.sin(localT * 18.0));
      ctx.beginPath();
      ctx.ellipse(2, mY, 11, 3 + flap * 8.5, 0, 0, Math.PI * 2);
      ctx.fill();
      if (!isSkel && !isRobot) ctx.stroke();
    } else if (expr === "happy") {
      ctx.beginPath(); ctx.arc(2, mY - 4, 13, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
    } else if (expr === "sad") {
      ctx.beginPath(); ctx.arc(2, mY + 11, 11, 1.15 * Math.PI, 1.85 * Math.PI); ctx.stroke();
    } else if (expr === "shocked") {
      ctx.beginPath(); ctx.ellipse(2, mY + 1, 8, 11, 0, 0, Math.PI * 2); ctx.fill();
    } else if (expr === "angry") {
      ctx.beginPath();
      ctx.moveTo(-10, mY + 4); ctx.lineTo(2, mY - 2); ctx.lineTo(14, mY + 4);
      ctx.stroke();
    } else if (expr === "thinking") {
      ctx.beginPath(); ctx.moveTo(-8, mY + 2); ctx.quadraticCurveTo(4, mY - 2, 12, mY + 3); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.moveTo(-9, mY); ctx.quadraticCurveTo(2, mY + 5, 11, mY); ctx.stroke();
    }
  }

  // =========================================================================
  // 4. HIERARCHICAL FLAT-VECTOR CHARACTER RIGS
  // =========================================================================
  // Shared forward kinematics in Canvas coordinates. Joint angles are
  // relative to their parent; no dependence on the preceding rendered frame.
  function limbEndpoints(sx, sy, l1, l2, a, b) {
    const ex = sx - Math.sin(a) * l1, ey = sy + Math.cos(a) * l1;
    return [ex, ey, ex - Math.sin(a+b)*l2, ey + Math.cos(a+b)*l2];
  }

  // Analytic support height including root rotation and nonuniform squash.
  function supportHeight(legs, rootAngle, sx, sy, padding) {
    const sin = Math.sin(rootAngle), cos = Math.cos(rootAngle);
    return Math.max(...legs.map(([x,y]) => sy * (x*sin+y*cos))) + padding*Math.max(sx,sy);
  }

  function drawBoneLimb(ctx, x0, y0, len1, len2, a1, a2, thickness, fillCol, isFoot) {
    ctx.save();
    ctx.translate(x0, y0);
    ctx.rotate(a1);
    // Upper segment
    ctx.fillStyle = fillCol;
    ctx.strokeStyle = INK;
    ctx.lineWidth = 6;
    roundRectPath(ctx, -thickness / 2, -thickness * 0.3, thickness, len1 + thickness * 0.5, thickness / 2);
    ctx.fill(); ctx.stroke();

    // Joint -> Lower segment
    ctx.translate(0, len1);
    // Visible joint cap keeps the elbow/knee connected at steep bends.
    ctx.beginPath(); ctx.arc(0,0,thickness*0.49,0,Math.PI*2); ctx.fill(); ctx.stroke();
    ctx.rotate(a2);
    roundRectPath(ctx, -thickness * 0.46, -thickness * 0.25, thickness * 0.92, len2 + thickness * 0.45, thickness / 2);
    ctx.fill(); ctx.stroke();

    // Hand or foot endcap
    ctx.translate(0, len2);
    if (isFoot) {
      roundRectPath(ctx, -thickness * 0.45, -4, thickness * 1.65, thickness * 0.85, thickness * 0.4);
      ctx.fill(); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.arc(0, 2, thickness * 0.62, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    ctx.restore();
  }

  // Original line-art rig. Existing action poses supply the joint angles;
  // each frame is a pure function of time, including the contact shadow.
  function drawStickman(ctx, ch, pose, localT, isSpeaking) {
    // Larger solo staging; keep room for other actors in ensemble scenes.
    const solo = ch.actorCount === 1;
    const scale = Math.max(0.65, Math.min(solo ? 2.0 : 1.45,
      (Number(ch.scale) || 1.12) * (solo ? 1.65 : 1.15)));
    const facing = ch.facing < 0 ? -1 : 1;
    const margin = Math.min(360, 145 * scale);
    const x = Math.max(margin, Math.min(W - margin, ch.cx + pose.dx * facing));
    const y = GROUND_Y + pose.dy;
    const endpoint = limbEndpoints;
    const limb = (sx, sy, l1, l2, a, b, foot) => {
      const [ex, ey, hx, hy] = endpoint(sx, sy, l1, l2, a, b);
      ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.lineTo(hx, hy);
      if (foot) ctx.lineTo(hx + 18, hy);
      ctx.stroke();
    };
    // Keep the lowest foot at floor level in upright locomotion. This is
    // vertical grounding, not full inverse-kinematic foot locking.
    const grounded = ["idle", "walk", "run", "talk", "point", "think", "shrug"].includes(pose.actName);
    const left = endpoint(-10, 0, 67, 67, pose.legLA, pose.legLB);
    const right = endpoint(10, 0, 67, 67, pose.legRA, pose.legRB);
    const support = supportHeight([[left[2],left[3]],[left[2]+18,left[3]],
      [right[2],right[3]],[right[2]+18,right[3]]],
      pose.bodyRot, pose.squashX, pose.squashY, 6.5);
    const hipY = grounded ? GROUND_Y - support * scale : y - 138 * scale;
    ctx.save();
    const glow = ctx.createRadialGradient(x, hipY - 90 * scale, 15, x, hipY - 90 * scale, 190 * scale);
    glow.addColorStop(0, "rgba(127,227,90,0.16)");
    glow.addColorStop(1, "rgba(127,227,90,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(x - 190 * scale, hipY - 280 * scale, 380 * scale, 380 * scale);
    const air = Math.max(0.4, 1 + Math.min(0, pose.dy) / 280);
    ctx.fillStyle = "rgba(5,8,5,0.68)";
    ctx.beginPath(); ctx.ellipse(x, GROUND_Y + 5, 69 * scale * air, 12 * scale * air, 0, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = "rgba(127,227,90,0.22)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.ellipse(x, GROUND_Y + 5, 82 * scale * air, 19 * scale * air, 0, 0, Math.PI * 2); ctx.stroke();
    ctx.translate(x, hipY);
    ctx.scale(scale * facing * pose.squashX, scale * pose.squashY);
    ctx.rotate(pose.bodyRot);
    ctx.lineWidth = 13; ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.strokeStyle = "#AEB9AE";
    limb(-10, 0, 67, 67, pose.legLA, pose.legLB, true);
    ctx.strokeStyle = "#EAF3E6";
    limb(10, 0, 67, 67, pose.legRA, pose.legRB, true);
    ctx.rotate(pose.torsoRot);
    ctx.strokeStyle = "#AEB9AE";
    limb(0, -105, 58, 53, pose.armLA, pose.armLB, false);
    ctx.strokeStyle = "#EAF3E6";
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -125); ctx.stroke();
    ctx.strokeStyle = "#7FE35A";
    limb(0, -105, 58, 53, pose.armRA, pose.armRB, false);
    ctx.translate(0, -172);
    ctx.rotate(pose.headRot);
    ctx.fillStyle = "#EAF3E6"; ctx.strokeStyle = "#07140A"; ctx.lineWidth = 7;
    ctx.beginPath(); ctx.arc(0, 0, 43, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    drawFace(ctx, "man", pose.expr, localT, isSpeaking);
    ctx.restore();
    if (ch.label) {
      ctx.save(); ctx.font = "800 30px Cairo, sans-serif"; ctx.direction = "rtl";
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillStyle = "#EAF3E6";
      ctx.fillText(String(ch.label), x, Math.max(560, hipY - 245 * scale), 250);
      ctx.restore();
    }
  }

  // Blend numeric joint channels across action boundaries, independent of seek order.
  function blendPose(a, b, mix) {
    const out = Object.assign({}, b);
    for (const key of Object.keys(b)) {
      if (typeof a[key] === "number" && typeof b[key] === "number") {
        out[key] = lerp(a[key], b[key], mix);
      }
    }
    return out;
  }

  // Original quadruped silhouette: shared action timeline, species-specific gait.
  function drawQuadruped(ctx, ch, pose, localT, kind) {
    const cat = kind === "cat";
    const moving = pose.actName === "walk" || pose.actName === "run";
    const running = pose.actName === "run";
    const scale = Math.max(0.65, Math.min(ch.actorCount === 1 ? 1.85 : 1.2,
      (Number(ch.scale) || 1.12) * (ch.actorCount === 1 ? 1.72 : 1.08)));
    const facing = ch.facing < 0 ? -1 : 1;
    const margin = 155 * scale;
    const x = Math.max(margin, Math.min(W - margin, ch.cx + pose.dx * facing));
    const y = GROUND_Y + (pose.actName === "jump" ? Math.min(0, pose.dy) : 0);
    const phase = localT * (running ? 14 : 8);
    const air = Math.max(0.4, 1 + (y - GROUND_Y) / 280);
    ctx.save();
    ctx.fillStyle = "rgba(5,8,5,0.65)";
    ctx.beginPath(); ctx.ellipse(x, GROUND_Y + 6, 112 * scale * air, 16 * scale * air, 0, 0, Math.PI * 2); ctx.fill();
    ctx.translate(x, y);
    ctx.scale(facing * scale, scale);
    const sit = pose.actName === "sit";
    const bob = moving ? Math.abs(Math.sin(phase)) * (running ? 9 : 4) : 0;
    const rearY = sit ? -43 : -78 - bob;
    const frontY = -78 - bob;
    const coat = cat ? "#AEB9AE" : "#C9D6C9";
    const leg = (lx, ly, offset, far, rear) => {
      const w = moving ? Math.sin(phase + offset) : 0;
      const swing = w * (running ? 37 : 23);
      const lift = moving ? Math.max(0, Math.cos(phase + offset)) * (running ? 23 : 12) : 0;
      const pawX = lx + swing + (sit && rear ? 25 : 0);
      const pawY = -8 - lift;
      ctx.lineCap = "round"; ctx.lineJoin = "round";
      const trace = () => {
        ctx.beginPath(); ctx.moveTo(lx, ly);
        ctx.lineTo(lx - swing * 0.22 + (rear ? -12 : 5), (ly + pawY) / 2);
        ctx.lineTo(pawX, pawY); ctx.lineTo(pawX + 12, pawY);
      };
      ctx.strokeStyle = "#07140A"; ctx.lineWidth = 22; trace(); ctx.stroke();
      ctx.strokeStyle = far ? "#AEB9AE" : coat; ctx.lineWidth = 15; trace(); ctx.stroke();
    };
    leg(-66, rearY, Math.PI, true, true);
    leg(63, frontY, 0, true, false);
    // Tail and body are independent of human arm angles.
    const wag = Math.sin(localT * (cat ? 3.2 : 6.5)) * 16;
    ctx.strokeStyle = "#07140A"; ctx.lineWidth = cat ? 19 : 24;
    const tail = () => {ctx.beginPath(); ctx.moveTo(-86, rearY - 20);
      ctx.quadraticCurveTo(-145, rearY - 45 + wag, -124, rearY - 95 + wag);};
    tail(); ctx.stroke(); ctx.strokeStyle = coat; ctx.lineWidth -= 7; tail(); ctx.stroke();
    ctx.fillStyle = coat; ctx.strokeStyle = "#07140A"; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.ellipse(-8, (rearY + frontY) / 2 - 20, 101, 43,
      sit ? -0.18 : 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    leg(-66, rearY, 0, false, true);
    leg(63, frontY, Math.PI, false, false);
    ctx.save(); ctx.translate(82, frontY - 51);
    ctx.rotate(Math.sin(localT * 2.1) * 0.035);
    ctx.fillStyle = coat; ctx.strokeStyle = "#07140A"; ctx.lineWidth = 6;
    if (cat) {
      ctx.beginPath(); ctx.moveTo(-32,-20); ctx.lineTo(-33,-62); ctx.lineTo(-4,-34);
      ctx.lineTo(17,-60); ctx.lineTo(34,-15); ctx.closePath(); ctx.fill(); ctx.stroke();
    }
    ctx.beginPath(); ctx.ellipse(0,0,40,36,0,0,Math.PI*2); ctx.fill(); ctx.stroke();
    if (!cat) {
      ctx.fillStyle = "#AEB9AE";
      ctx.beginPath(); ctx.ellipse(-24,-1,15,33,-0.25,0,Math.PI*2); ctx.fill(); ctx.stroke();
    }
    ctx.fillStyle = "#EAF3E6"; ctx.beginPath(); ctx.ellipse(28,12,25,17,0,0,Math.PI*2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#07140A"; ctx.beginPath(); ctx.arc(43,7,7,0,Math.PI*2); ctx.fill();
    const blink = Math.floor(localT * 10) % 34 === 0;
    ctx.beginPath(); ctx.ellipse(12,-9,5,blink ? 1.5 : 6,0,0,Math.PI*2); ctx.fill();
    ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.moveTo(-34,26); ctx.lineTo(-13,39); ctx.stroke();
    ctx.restore(); ctx.restore();
    if (ch.label) {
      ctx.save(); ctx.font = "800 30px Cairo, sans-serif"; ctx.direction = "rtl";
      ctx.textAlign = "center"; ctx.fillStyle = "#EAF3E6";
      ctx.fillText(String(ch.label), x, Math.max(560, y - 245 * scale), 250); ctx.restore();
    }
  }

  // Bird flight uses the same scene clock and horizontal path as other actors.
  function drawBird(ctx, ch, pose, localT) {
    const p = clamp01(pose.actionProgress || 0);
    const flying = pose.actName === "fly", landing = pose.actName === "land";
    const heightAt = (q) => flying ? 160 + 105 * easeInOutCubic(q) : landing ? 265 * (1-easeInOutCubic(q)) : 0;
    const height = flying || landing ? heightAt(p) : Math.max(0, -pose.dy);
    const focus = ch.actorCount === 1 && ch.visualFit === "focus" && !ch.label;
    const scale = Math.max(0.65, Math.min(ch.actorCount === 1 ? (focus ? 3.65 : 2.85) : 1.2,
      (Number(ch.scale) || 1.12) * (ch.actorCount === 1 ? (focus ? 3.18 : 2.35) : 1.08)));
    const margin = 112 * scale + (focus ? 70 : 0);
    const safeX = v => Math.max(margin, Math.min(W-margin,v));
    const x = safeX(ch.cx);
    const facing = ch.facing < 0 ? -1 : 1;
    const air = Math.max(0.35, 1 - height / 350);
    // A faint trajectory follows the authored motion, rather than decorative scenery.
    if ((flying || landing) && ch.actorCount === 1 && Number.isFinite(ch.actionFromX) && Number.isFinite(ch.actionToX)) {
      ctx.save();
      ctx.strokeStyle="rgba(127,227,90,0.65)";ctx.lineWidth=4;ctx.setLineDash([10,13]);
      ctx.beginPath();
      for(let i=0;i<=32;i++){
        const q=i/32, xx=safeX(lerp(ch.actionFromX,ch.actionToX,easeInOutCubic(q))*W);
        const yy=GROUND_Y-heightAt(q)-76*scale;
        if(i===0)ctx.moveTo(xx,yy);else ctx.lineTo(xx,yy);
      }
      ctx.stroke();ctx.setLineDash([]);ctx.restore();
    }
    ctx.save();
    ctx.fillStyle = "rgba(5,8,5,0.65)";
    ctx.beginPath(); ctx.ellipse(x, GROUND_Y + 5, 62 * scale * air, 12 * scale * air, 0, 0, Math.PI * 2); ctx.fill();
    ctx.translate(x, GROUND_Y - height - 76 * scale);
    ctx.scale(facing * scale, scale);
    const airborne = flying || landing;
    const wing = landing ? Math.max(0,1-p) : 1;
    const flap = airborne ? Math.sin(localT * 15) * wing : 0;
    ctx.rotate(airborne ? (landing ? 0.12 : -0.08) * wing : 0);
    ctx.strokeStyle = "#07140A"; ctx.lineWidth = 5; ctx.lineJoin = "round";
    const walking = ["walk", "run"].includes(pose.actName);
    const stride = walking ? Math.sin(localT * 10) * 13 : 0;
    const tuck = airborne ? wing : 0;
    for (const [lx, s] of [[-13, stride], [14, -stride]]) {
      ctx.strokeStyle = "#AEB9AE"; ctx.lineWidth = 7; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(lx, 37);
      ctx.lineTo(lx - 12 * tuck, 51);
      ctx.lineTo(lx + s - 20 * tuck, 72 - 20 * tuck);
      ctx.lineTo(lx + s + 13 - 20 * tuck, 72 - 20 * tuck); ctx.stroke();
    }
    ctx.strokeStyle = "#07140A"; ctx.lineWidth = 5;
    ctx.fillStyle = "#AEB9AE";
    ctx.beginPath(); ctx.moveTo(-37, 4); ctx.lineTo(-100, -14); ctx.lineTo(-70, 24); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#EAF3E6";
    ctx.beginPath(); ctx.ellipse(-7, 0, 61, 43, -0.1, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.save(); ctx.translate(-9, -10); ctx.rotate(-0.4 - flap * 1.1);
    ctx.fillStyle = "#C9D6C9";
    ctx.beginPath(); ctx.moveTo(17, 0); ctx.quadraticCurveTo(-20,-38,-77,-9);
    ctx.quadraticCurveTo(-47,32,17,0); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(2,2); ctx.quadraticCurveTo(-29,9,-55,-6); ctx.stroke(); ctx.restore();
    ctx.fillStyle = "#EAF3E6"; ctx.strokeStyle = "#07140A"; ctx.lineWidth = 5;
    ctx.beginPath(); ctx.arc(43,-29,32,0,Math.PI*2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#7FE35A"; ctx.beginPath(); ctx.moveTo(70,-36); ctx.lineTo(98,-23); ctx.lineTo(70,-16); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#07140A"; ctx.beginPath();
    ctx.ellipse(53,-35,5,Math.floor(localT*10)%34===0?1.5:6,0,0,Math.PI*2); ctx.fill();
    ctx.restore();
    if (ch.label) {
      ctx.save(); ctx.font = "800 30px Cairo, sans-serif"; ctx.direction = "rtl";
      ctx.textAlign = "center"; ctx.fillStyle = "#EAF3E6";
      ctx.fillText(String(ch.label), x, Math.max(560, GROUND_Y-height-160*scale), 250); ctx.restore();
    }
  }

  function drawCharacter(ctx, ch, pose, localT, isSpeaking) {
    let kind = String(ch.kind || "skeleton").toLowerCase();
    if (kind === "stickman") { drawStickman(ctx, ch, pose, localT, isSpeaking); return; }
    if (kind === "cat" || kind === "dog") { drawQuadruped(ctx, ch, pose, localT, kind); return; }
    if (kind === "bird") { drawBird(ctx, ch, pose, localT); return; }
    // The headphones mascot is retired: draw a human character instead.
    if (kind === "mascot") kind = "man";
    const facing = ch.facing < 0 ? -1 : 1;
    const human = kind === "man" || kind === "woman";
    const solo = ch.actorCount === 1;
    const scale = Math.max(0.65, Math.min(solo ? 1.85 : 1.35,
      (Number(ch.scale) || 1.12) * (solo ? 1.5 : 1.08)));
    const margin = Math.min(320, 145 * scale);
    const baseX = Math.max(margin, Math.min(W - margin, ch.cx + pose.dx * facing));
    const upright = (human || kind === "skeleton" || kind === "robot") && ["idle", "walk", "run", "talk", "point", "think", "shrug"].includes(pose.actName);
    const leftFoot = limbEndpoints(-14,-148,68,68,pose.legLA,pose.legLB);
    const rightFoot = limbEndpoints(14,-148,68,68,pose.legRA,pose.legRB);
    const lowerFoot = supportHeight([[leftFoot[2],leftFoot[3]],[rightFoot[2],rightFoot[3]]],
      pose.bodyRot,pose.squashX,pose.squashY,kind==="skeleton"?11:16);
    const baseY = upright ? GROUND_Y - lowerFoot * scale : GROUND_Y + pose.dy;

    // Ground contact shadow (shrinks when jumping)
    const airFactor = Math.max(0.35, 1 + Math.min(0, pose.dy) / 280);
    ctx.save();
    ctx.fillStyle = "rgba(15, 20, 28, 0.24)";
    ctx.beginPath();
    ctx.ellipse(baseX, GROUND_Y + 12, 68 * scale * airFactor, 16 * scale * airFactor, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    // Dust puffs (for run / fall)
    if (pose.dust > 0) {
      ctx.save();
      ctx.fillStyle = "rgba(255, 250, 238, 0.72)";
      for (let d = 0; d < 3; d++) {
        const dp = ((localT * 4 + d * 0.33) % 1);
        ctx.globalAlpha = (1 - dp) * 0.7;
        ctx.beginPath();
        ctx.arc(baseX - facing * (28 + dp * 62), GROUND_Y - 6 - dp * 24, 10 + dp * 14, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }

    ctx.save();
    const rim = ctx.createRadialGradient(baseX, baseY - 200 * scale, 20, baseX, baseY - 200 * scale, 230 * scale);
    rim.addColorStop(0, "rgba(127, 227, 90, 0.22)");
    rim.addColorStop(1, "rgba(127, 227, 90, 0)");
    ctx.fillStyle = rim;
    ctx.beginPath(); ctx.arc(baseX, baseY - 200 * scale, 230 * scale, 0, Math.PI * 2); ctx.fill();
    ctx.restore();

    if (kind === "mascot" && window.RMMascot) {
      const mExpr = pose.expr || "happy";
      const actMap = {
        celebrate: "celebrate", think: "think", shrug: "shrug",
        point: "point", jump: "celebrate", punch: "react", push: "react",
        hit: "react", talk: "wave", idle: "wave", walk: "point", run: "react",
      };
      const mGest = actMap[pose.actName || "idle"] || "wave";
      window.RMMascot.drawMascot(ctx, {
        x: baseX,
        y: baseY - 165 * scale,
        scale: scale * 1.18,
        expr: isSpeaking ? "talking" : mExpr,
        gesture: mGest,
        t: localT,
        amp: isSpeaking ? 0.65 : 0.18,
        speaking: isSpeaking,
        facing: facing,
        fullBody: true,
        showBadge: false,
        walkPhase: localT * 10,
        stride: (pose.actName === "walk" || pose.actName === "run") ? 22 : 0,
      });
      // Draw name tag above mascot if present
      if (ch.label) {
        ctx.save();
        ctx.font = "800 28px 'Cairo', 'Ar', sans-serif";
        ctx.direction = "rtl";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        const tw = ctx.measureText(ch.label).width;
        const pw = Math.max(86, tw + 34), ph = 48;
        const px0 = baseX - pw / 2, py0 = baseY - 330 * scale;
        ctx.fillStyle = "rgba(5, 8, 5, 0.92)";
        ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 3.5;
        roundRectPath(ctx, px0, py0, pw, ph, 14);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#EAF3E6";
        ctx.fillText(ch.label, baseX, py0 + ph / 2 + 2);
        ctx.restore();
      }
      return;
    }

    ctx.save();
    ctx.translate(baseX, baseY);
    ctx.scale(facing * scale * pose.squashX, scale * pose.squashY);
    ctx.rotate(pose.bodyRot);

    // Character-specific palette
    // Brand characters: white / grey bodies, dark ink outlines, neon green accents
    const primary = (
      kind === "skeleton" ? "#FFFFFF" :
      kind === "man" ? "#EAF3E6" :
      kind === "woman" ? "#C9D6C9" :
      kind === "cat" ? "#AEB9AE" :
      kind === "bird" ? "#EAF3E6" :
      "#C9D6C9"
    );
    const pants = kind === "skeleton" ? "#FFFFFF" : "#AEB9AE";
    const skin = kind === "skeleton" ? "#FFFFFF" : (kind === "robot" ? "#C9D6C9" : "#EAF3E6");
    const ACCENT = "#7FE35A";

    {
      // Humanoid / Skeleton / Robot hierarchical rig
      const hipY = -148;
      const torsoH = 104;
      const limbW = kind === "skeleton" ? 17 : (human ? 26 : 22);

      // Back arm & back leg first
      drawBoneLimb(ctx, -14, hipY, 68, 68, pose.legLA, pose.legLB, limbW, pants, true);

      // Torso group
      ctx.save();
      ctx.translate(0, hipY);
      ctx.rotate(pose.torsoRot);

      // Back arm attached at shoulder
      drawBoneLimb(ctx, -20, -torsoH + 18, 56, 52, pose.armLA, pose.armLB, limbW - 2, kind === "skeleton" ? "#FFFFFF" : primary, false);

      // Front leg
      ctx.save();
      ctx.rotate(-pose.torsoRot);
      drawBoneLimb(ctx, 14, 0, 68, 68, pose.legRA, pose.legRB, limbW, pants, true);
      ctx.restore();

      // Cat tail
      if (kind === "cat") {
        ctx.save();
        ctx.strokeStyle = INK; ctx.lineWidth = 18; ctx.lineCap = "round";
        const wag = Math.sin(localT * 5.2) * 18;
        ctx.beginPath(); ctx.moveTo(-24, -10); ctx.quadraticCurveTo(-78, -32 + wag, -68, -88 + wag); ctx.stroke();
        ctx.strokeStyle = primary; ctx.lineWidth = 9; ctx.stroke();
        ctx.restore();
      }

      // Torso shape
      ctx.strokeStyle = INK; ctx.lineWidth = 6.5;
      if (kind === "skeleton") {
        // Pelvis
        ctx.fillStyle = "#FFFFFF";
        roundRectPath(ctx, -24, -18, 48, 22, 10); ctx.fill(); ctx.stroke();
        // Spine
        ctx.beginPath(); ctx.moveTo(0, -18); ctx.lineTo(0, -torsoH); ctx.stroke();
        // Ribcage (3 crisp white ribs)
        for (let r = 0; r < 3; r++) {
          const ry = -torsoH + 18 + r * 22;
          const rw = 52 - r * 6;
          roundRectPath(ctx, -rw / 2, ry, rw, 13, 6);
          ctx.fill(); ctx.stroke();
        }
      } else if (kind === "woman") {
        // Stylized A-line tunic/dress
        ctx.fillStyle = primary;
        ctx.beginPath();
        ctx.moveTo(-24, -torsoH); ctx.lineTo(24, -torsoH);
        ctx.lineTo(40, 10); ctx.lineTo(-40, 10);
        ctx.closePath(); ctx.fill(); ctx.stroke();
      } else if (kind === "robot") {
        ctx.fillStyle = primary;
        roundRectPath(ctx, -36, -torsoH, 72, torsoH + 6, 14); ctx.fill(); ctx.stroke();
        // Chest panel
        ctx.fillStyle = "#050805";
        roundRectPath(ctx, -22, -torsoH + 22, 44, 34, 6); ctx.fill();
        ctx.fillStyle = ACCENT;
        ctx.fillRect(-14, -torsoH + 34, 28, 8);
      } else {
        // Man / Cat rounded torso
        ctx.fillStyle = primary;
        roundRectPath(ctx, -30, -torsoH, 60, torsoH + 8, 22); ctx.fill(); ctx.stroke();
        if (human) {
          ctx.fillStyle = "rgba(7,20,10,0.16)";
          roundRectPath(ctx, 12, -torsoH + 13, 14, torsoH - 18, 7); ctx.fill();
        }
      }

      // Brand accent: green scarf / collar band at the neck (all humanoids)
      if (kind !== "bird") {
        ctx.fillStyle = ACCENT;
        ctx.strokeStyle = INK; ctx.lineWidth = 5;
        roundRectPath(ctx, -26, -torsoH - 6, 52, 18, 8); ctx.fill(); ctx.stroke();
        if (kind === "man" || kind === "woman" || kind === "skeleton") {
          roundRectPath(ctx, 8, -torsoH + 8, 16, 40, 6); ctx.fill(); ctx.stroke();
        }
      }

      // Head group
      ctx.save();
      ctx.translate(0, -torsoH - 44);
      ctx.rotate(pose.headRot);

      if (kind === "skeleton") {
        // Iconic rounded white cartoon skull
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath(); ctx.arc(0, -6, 48, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        roundRectPath(ctx, -28, 18, 56, 28, 12); ctx.fill(); ctx.stroke();
        // Blend jaw seam
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(-25, 10, 50, 16);
      } else if (kind === "robot") {
        // Antenna
        ctx.beginPath(); ctx.moveTo(0, -48); ctx.lineTo(0, -72); ctx.stroke();
        ctx.fillStyle = ACCENT; ctx.beginPath(); ctx.arc(0, -76, 10, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        // Boxy head + dark screen
        ctx.fillStyle = skin;
        roundRectPath(ctx, -46, -48, 92, 86, 18); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#050805";
        roundRectPath(ctx, -36, -34, 72, 62, 12); ctx.fill();
      } else if (kind === "cat") {
        // Pointy cat ears
        ctx.fillStyle = primary;
        ctx.beginPath(); ctx.moveTo(-40, -18); ctx.lineTo(-46, -66); ctx.lineTo(-10, -40); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(40, -18); ctx.lineTo(46, -66); ctx.lineTo(10, -40); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.fillStyle = "rgba(127,227,90,0.55)";
        ctx.beginPath(); ctx.moveTo(-34, -24); ctx.lineTo(-39, -52); ctx.lineTo(-16, -36); ctx.closePath(); ctx.fill();
        ctx.beginPath(); ctx.moveTo(34, -24); ctx.lineTo(39, -52); ctx.lineTo(16, -36); ctx.closePath(); ctx.fill();
        ctx.fillStyle = primary;
        ctx.beginPath(); ctx.ellipse(0, 0, 48, 42, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      } else {
        // Man / Woman head + hair
        if (kind === "woman") {
          ctx.fillStyle = "#07140A";
          ctx.beginPath(); ctx.arc(-4, -2, 54, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          roundRectPath(ctx, -56, -4, 34, 62, 16); ctx.fill(); ctx.stroke();
        }
        ctx.fillStyle = skin;
        ctx.beginPath(); ctx.arc(0, 0, 46, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        if (kind === "man") {
          ctx.fillStyle = "#07140A";
          ctx.beginPath();
          ctx.arc(0, -10, 46, Math.PI * 1.05, Math.PI * 1.95);
          ctx.quadraticCurveTo(10, -32, -44, -14);
          ctx.closePath(); ctx.fill(); ctx.stroke();
        } else if (kind === "woman") {
          ctx.fillStyle = "#07140A";
          ctx.beginPath();
          ctx.arc(0, -12, 46, Math.PI * 1.0, Math.PI * 1.95);
          ctx.quadraticCurveTo(4, -26, -45, -8);
          ctx.closePath(); ctx.fill();
        }
      }

      drawFace(ctx, kind, pose.expr, localT, isSpeaking);
      ctx.restore(); // end head

      // Front arm attached at front shoulder
      drawBoneLimb(ctx, 20, -torsoH + 18, 56, 52, pose.armRA, pose.armRB, limbW - 2, kind === "skeleton" ? "#FFFFFF" : primary, false);

      ctx.restore(); // end torso
    }

    // Comic impact starburst for punch/push
    if (pose.impactFlash > 0.05) {
      ctx.save();
      ctx.translate(122, -220);
      const r = 38 + (1 - pose.impactFlash) * 26;
      ctx.fillStyle = "#7FE35A"; ctx.strokeStyle = INK; ctx.lineWidth = 4;
      ctx.beginPath();
      for (let k = 0; k < 16; k++) {
        const ang = (k / 16) * Math.PI * 2;
        const rad = k % 2 === 0 ? r : r * 0.48;
        if (k === 0) ctx.moveTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
        else ctx.lineTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
      }
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.restore();
    }

    // Dizzy stars for hit / fall
    if (pose.dizzy > 0) {
      ctx.save();
      ctx.translate(0, -345);
      for (let s = 0; s < 3; s++) {
        const ang = localT * 5.5 + (s * Math.PI * 2) / 3;
        ctx.fillStyle = "#7FE35A"; ctx.strokeStyle = INK; ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.arc(Math.cos(ang) * 44, Math.sin(ang) * 14, 9, 0, Math.PI * 2);
        ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    }

    // Celebration confetti sparkles
    if (pose.confetti > 0) {
      const cols = ["#7FE35A", "#5EC93B", "#EAF3E6", "#4BB42A"];
      for (let c = 0; c < 8; c++) {
        const ang = (c / 8) * Math.PI * 2 + localT * 2.2;
        const dist = 75 + ((localT * 90 + c * 23) % 85);
        ctx.fillStyle = cols[c % cols.length];
        ctx.fillRect(Math.cos(ang) * dist, -270 + Math.sin(ang) * dist * 0.65, 12, 12);
      }
    }

    ctx.restore(); // end character transform

    // Floating Arabic label pill above head (drawn upright & crisp RTL!)
    if (ch.label) {
      const rotDrop = Math.abs(Math.sin(pose.bodyRot)) * 185 * scale;
      const lblY = baseY - (kind === "bird" ? 215 : 392) * scale + rotDrop;
      ctx.save();
      ctx.font = "800 30px 'Cairo', 'Ar', sans-serif";
      ctx.direction = "rtl";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const tw = ctx.measureText(ch.label).width;
      const pw = Math.max(96, tw + 40);
      const ph = 52;
      const px0 = Math.max(76, Math.min(W - 90 - pw, baseX - pw / 2));
      const py0 = Math.max(520, Math.min(GROUND_Y - 120, lblY - ph / 2));

      ctx.fillStyle = "rgba(5, 8, 5, 0.92)";
      ctx.strokeStyle = "#7FE35A";
      ctx.lineWidth = 4;
      roundRectPath(ctx, px0, py0, pw, ph, 16);
      ctx.fill(); ctx.stroke();

      // Tiny downward pointer triangle
      ctx.beginPath();
      ctx.moveTo(px0 + pw / 2 - 9, py0 + ph);
      ctx.lineTo(px0 + pw / 2, py0 + ph + 10);
      ctx.lineTo(px0 + pw / 2 + 9, py0 + ph);
      ctx.closePath(); ctx.fill(); ctx.stroke();

      ctx.fillStyle = "#EAF3E6";
      ctx.fillText(ch.label, px0 + pw / 2, py0 + ph / 2 + 2);
      ctx.restore();
    }
  }

  // =========================================================================
  // 5. PROPS (Speech/Thought Bubbles, Icons, Arrows, Furniture/Tree)
  // =========================================================================
  function drawProps(ctx, props, localT, sceneDur, sceneMotif) {
    if (!Array.isArray(props)) return;
    for (const pr of props) {
      const st = Number(pr.start != null ? pr.start : 0) * sceneDur;
      const en = Number(pr.end != null ? pr.end : 1) * sceneDur;
      if (localT < st || localT > en) continue;
      const pop = easeOutBack(clamp01((localT - st) / 0.24));
      const x = Number(pr.x != null ? pr.x : 0.5) * W;
      const y = Number(pr.y != null ? pr.y : 0.36) * H;
      const kind = String(pr.kind || "icon").toLowerCase();

      ctx.save();
      ctx.translate(x, y);
      ctx.scale(pop, pop);

      if (kind === "speech" || kind === "thought") {
        const txt = String(pr.text || "").trim();
        if (txt) {
          ctx.font = "800 32px 'Cairo', 'Ar', sans-serif";
          ctx.direction = "rtl";
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          const tw = Math.min(460, ctx.measureText(txt).width);
          const bw = Math.max(150, tw + 56);
          const bh = 74;
          ctx.fillStyle = "rgba(11, 26, 14, 0.96)";
          ctx.strokeStyle = "#7FE35A";
          ctx.lineWidth = 5;
          ctx.shadowColor = "#7FE35A"; ctx.shadowBlur = 14;
          roundRectPath(ctx, -bw / 2, -bh / 2, bw, bh, kind === "thought" ? 36 : 22);
          ctx.fill(); ctx.stroke();
          if (kind === "thought") {
            ctx.beginPath(); ctx.arc(0, bh / 2 + 16, 11, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
            ctx.beginPath(); ctx.arc(-10, bh / 2 + 36, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          } else {
            ctx.beginPath();
            ctx.moveTo(-12, bh / 2 - 2); ctx.lineTo(-22, bh / 2 + 22); ctx.lineTo(10, bh / 2 - 2);
            ctx.closePath(); ctx.fill(); ctx.stroke();
          }
          ctx.shadowBlur = 0;
          ctx.fillStyle = "#EAF3E6";
          ctx.fillText(txt, 0, 2, bw - 30);
        }
      } else if (kind === "icon") {
        ctx.fillStyle = "rgba(5,8,5,0.92)";
        ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 5;
        ctx.shadowColor = "#7FE35A"; ctx.shadowBlur = 16;
        ctx.beginPath(); ctx.arc(0, 0, 52, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.shadowBlur = 0;
        const mid = String(pr.motif || (sceneMotif || ""));
        if (mid && window.RMMotifs && window.RMMotifs.drawMotif && window.RMMotifs.has(mid)) {
          // topic motif from the shared neon line-art library, drawn on with the prop
          const pp = Math.max(0, Math.min(1, (localT - st) / 0.7));
          window.RMMotifs.drawMotif(ctx, mid, 0, 0, 78, pp);
        } else {
          ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 5; ctx.lineCap = "round";
          ctx.beginPath();
          ctx.moveTo(-18, 2); ctx.lineTo(-4, 16); ctx.lineTo(20, -14);
          ctx.stroke();
        }
      } else if (kind === "arrow") {
        ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 10; ctx.lineCap = "round";
        ctx.beginPath(); ctx.moveTo(-60, 0); ctx.lineTo(50, 0);
        ctx.moveTo(22, -22); ctx.lineTo(52, 0); ctx.lineTo(22, 22);
        ctx.stroke();
      } else if (kind === "desk") {
        ctx.fillStyle = "#0B1A0E"; ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 5;
        roundRectPath(ctx, -110, 0, 220, 24, 6); ctx.fill(); ctx.stroke();
        ctx.fillRect(-95, 24, 18, 95); ctx.strokeRect(-95, 24, 18, 95);
        ctx.fillRect(77, 24, 18, 95); ctx.strokeRect(77, 24, 18, 95);
      }
      ctx.restore();
    }
  }

  // =========================================================================
  // 6. MAIN STAGE RENDERER + SFX EVENT COLLECTOR
  // =========================================================================
  function getSceneImpacts(anim, dur) {
    const out = [];
    if (!anim || !Array.isArray(anim.actions)) return out;
    for (const a of anim.actions) {
      const act = String(a.action || "").toLowerCase();
      if (a.impact || act === "punch" || act === "hit" || act === "fall" || act === "fall_flat") {
        const st = Number(a.start != null ? a.start : 0) * dur;
        const en = Number(a.end != null ? a.end : 1) * dur;
        const hitT = act === "punch" ? (st + (en - st) * 0.30) : (st + 0.08);
        out.push({ t: hitT, kind: act });
      }
    }
    return out;
  }

  function collectEvents(timeline) {
    const evs = [];
    for (const item of timeline) {
      const anim = item.sc && item.sc.animation;
      if (!anim) continue;
      for (const imp of getSceneImpacts(anim, item.dur)) {
        evs.push({ k: imp.kind === "fall" || imp.kind === "fall_flat" ? "bass_hit" : "impact", t: item.start + imp.t });
      }
    }
    return evs;
  }

  function renderStage(ctx, item, tc, probe) {
    const anim = item.sc && item.sc.animation;
    if (!anim) return;
    const localT = tc - item.start;
    const dur = Math.max(0.2, item.dur);
    const camP = clamp01(localT / dur);

    // Check if voice is currently speaking any word (for lip-sync mouth flaps)
    let isSpeaking = false;
    if (Array.isArray(item.words)) {
      for (let i = 0; i < item.words.length; i++) {
        if (tc >= item.words[i].start - 0.02 && tc <= item.words[i].end + 0.03) {
          isSpeaking = true;
          break;
        }
      }
    }

    // Slow camera push + punch-in zoom & damped screen shake on impact moments!
    let camScale = 1.0 + 0.045 * camP;
    let shakeX = 0, shakeY = 0;
    for (const imp of getSceneImpacts(anim, dur)) {
      const dt = localT - imp.t;
      if (dt >= 0 && dt < 0.42) {
        const decay = Math.exp(-dt * 9.5);
        camScale += 0.065 * decay;
        shakeX += Math.sin(dt * 95) * 16 * decay;
        shakeY += Math.cos(dt * 78) * 11 * decay;
      }
    }

    ctx.save();
    ctx.clearRect(0, 0, W, H);
    ctx.translate(W / 2 + shakeX, H / 2 + shakeY);
    ctx.scale(camScale, camScale);
    ctx.translate(-W / 2, -H / 2);

    // 1. Background
    drawBackground(ctx, anim.bg || "forest", localT, dur, camP);
    if (probe) probe("background",ctx);

    // 2. Characters with interpolated action timeline
    const chars = Array.isArray(anim.characters) ? anim.characters : [];
    const actions = Array.isArray(anim.actions) ? anim.actions : [];

    for (const ch of chars) {
      const cid = ch.id || "c1";
      let cx = Number(ch.x != null ? ch.x : 0.5) * W;
      let activeAct = null;
      let actP = 0;
      let facing = ch.facing != null ? Number(ch.facing) : 1;

      for (const a of actions) {
        if (a.char !== cid) continue;
        const st = Number(a.start != null ? a.start : 0) * dur;
        const en = Number(a.end != null ? a.end : 1) * dur;
        if (localT >= st && localT <= en + 0.001) {
          activeAct = a;
          actP = clamp01((localT - st) / Math.max(0.05, en - st));
          if (a.from_x != null && a.to_x != null) {
            const mp = easeInOutCubic(actP);
            cx = lerp(Number(a.from_x), Number(a.to_x), mp) * W;
            if (Math.abs(Number(a.to_x) - Number(a.from_x)) > 0.01) {
              facing = Number(a.to_x) >= Number(a.from_x) ? 1 : -1;
            }
          }
          break;
        } else if (localT > en && a.to_x != null) {
          cx = Number(a.to_x) * W;
          if (a.from_x != null && Math.abs(Number(a.to_x)-Number(a.from_x)) > 0.01) {
            facing = Number(a.to_x) >= Number(a.from_x) ? 1 : -1;
          }
        }
      }

      const actName = activeAct ? activeAct.action : "idle";
      const speaking = isSpeaking && (actName === "talk" || chars.length === 1);
      let pose = evalActionPose(actName, actP, localT, speaking);
      // Ease in/out of human and stickman gestures without blending jumps,
      // impacts or falls, whose authored timing must remain exact.
      const smoothActions = ["idle", "walk", "run", "talk", "point", "think", "shrug"];
      const smoothKind = ["man", "woman", "stickman", "skeleton", "robot"].includes(ch.kind);
      if (smoothKind && activeAct && smoothActions.includes(actName)) {
        const start = Number(activeAct.start ?? 0) * dur;
        const end = Number(activeAct.end ?? 1) * dur;
        const width = Math.min(0.18, (end - start) * 0.25);
        if (width > 0) {
          const idle = evalActionPose("idle", 0, localT, speaking);
          const weight = easeInOutCubic(clamp01(Math.min((localT - start) / width, (end - localT) / width)));
          pose = blendPose(idle, pose, weight);
        }
      }
      pose.actName = actName;
      pose.actionProgress = actP;
      if (activeAct && activeAct.expr) pose.expr = activeAct.expr;
      const charSpeaking = isSpeaking && (actName === "talk" || ch.speaks === true || (chars.length === 1 && actName === "idle"));

      const focus = item.sc._canvas_fit === "focus";
      const boost = focus && (ch.kind !== "bird" || ch.label || chars.length > 1);
      ctx.save();
      if (boost) {
        const scale = chars.length > 1 ? 1.16 : 1.42;
        ctx.translate(cx, GROUND_Y);
        ctx.scale(scale,scale);
        ctx.translate(-cx,-GROUND_Y);
      }
      drawCharacter(ctx, Object.assign({}, ch, { cx: cx, facing: facing, actorCount: chars.length,
        visualFit:item.sc._canvas_fit,
        actionFromX:activeAct && Number(activeAct.from_x),actionToX:activeAct && Number(activeAct.to_x) }), pose, localT, charSpeaking);
      ctx.restore();
    }

    // 3. Props
    drawProps(ctx, anim.props, localT, dur, item.sc && item.sc._motif);

    // Topic motif medallion for scenes without an icon prop: neon line art that
    // draws itself on, placed in the open upper area away from faces.
    const hasIcon = Array.isArray(anim.props) && anim.props.some(function (p) { return String(p.kind || "icon").toLowerCase() === "icon"; });
    const sm = item.sc && item.sc._motif;
    if (!hasIcon && sm && window.RMMotifs && window.RMMotifs.drawMotif && window.RMMotifs.has(sm)) {
      const mx = W * 0.80, my = H * 0.405, R = 92;
      const pop = easeOutBack(clamp01((localT - 0.25) / 0.35));
      if (pop > 0.01) {
        ctx.save();
        ctx.translate(mx, my + Math.sin(localT * 1.8) * 5);
        ctx.scale(pop, pop);
        ctx.fillStyle = "rgba(5, 8, 5, 0.88)";
        ctx.strokeStyle = "#7FE35A"; ctx.lineWidth = 4;
        ctx.shadowColor = "#7FE35A"; ctx.shadowBlur = 22;
        ctx.beginPath(); ctx.arc(0, 0, R, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.shadowBlur = 0;
        ctx.save();
        ctx.setLineDash([10, 12]);
        ctx.strokeStyle = "rgba(127, 227, 90, 0.45)"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(0, 0, R + 16, localT * 0.5, localT * 0.5 + Math.PI * 2); ctx.stroke();
        ctx.restore();
        window.RMMotifs.drawMotif(ctx, sm, 0, 0, 128, clamp01((localT - 0.4) / 0.9));
        ctx.restore();
      }
    }

    if (probe) probe("foreground",ctx);

    // Subtle top & bottom gradient vignettes so top title & bottom captions always stay ultra-readable
    const topG = ctx.createLinearGradient(0, 0, 0, 560);
    topG.addColorStop(0, "rgba(5, 8, 5, 0.78)");
    topG.addColorStop(0.55, "rgba(5, 8, 5, 0.46)");
    topG.addColorStop(1, "rgba(5, 8, 5, 0)");
    ctx.fillStyle = topG;
    ctx.fillRect(0, 0, W, 560);

    const botG = ctx.createLinearGradient(0, 1270, 0, H);
    botG.addColorStop(0, "rgba(5, 8, 5, 0)");
    botG.addColorStop(0.28, "rgba(5, 8, 5, 0.70)");
    botG.addColorStop(1, "rgba(5, 8, 5, 0.94)");
    ctx.fillStyle = botG;
    ctx.fillRect(0, 1270, W, H - 1270);

    ctx.restore();
  }

  // Only used at QC sample times. Measure the actual foreground envelope on
  // a 1:10 scratch render, subtracting the exact background of that frame.
  function measureStageForeground(item,tc,details=false) {
    const canvas=document.createElement("canvas");canvas.width=108;canvas.height=192;
    const ctx=canvas.getContext("2d",{willReadFrequently:true});ctx.scale(.1,.1);
    let bg,fg;
    renderStage(ctx,item,tc,(phase,c)=>{
      const pixels=c.getImageData(0,0,108,192).data;
      if(phase==="background")bg=pixels;else fg=pixels;
    });
    if(!bg||!fg)return details?null:0;
    let l=108,r=-1,t=192,b=-1,sl=102,sr=-1,st=156,sb=-1;
    for(let y=0;y<192;y++)for(let x=0;x<108;x++){
      const i=(y*108+x)*4;
      if(Math.max(Math.abs(bg[i]-fg[i]),Math.abs(bg[i+1]-fg[i+1]),Math.abs(bg[i+2]-fg[i+2]))>24){
        l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);
        if(x>=6&&x<102&&y>=32&&y<156){
          sl=Math.min(sl,x);sr=Math.max(sr,x);st=Math.min(st,y);sb=Math.max(sb,y);
        }
      }
    }
    const coverage=sr>=sl&&sb>=st?(sr-sl+1)*(sb-st+1)/(96*124):0;
    if(!details)return coverage;
    return r>=l&&b>=t?{x:l*10,y:t*10,w:(r-l+1)*10,h:(b-t+1)*10,coverage}:null;
  }

  global.AnimEngine = {
    renderStage: renderStage,
    measureStageForeground: measureStageForeground,
    collectEvents: collectEvents,
  };
})(window);

/* Readers Mix Reels v4 — Volumetric 3D-Styled Illustrated SVG Metaphors (44 Scenes)
 * Brand palette ONLY:
 *   #7FE35A (neon bright)  #5EC93B (neon core)  #4BB42A (neon deep)
 *   #050805 (void black)   #07140A (deep studio) #0B1A0E (dark glass) #15311B (mid surface)
 *   #EAF3E6 (crisp white)  #C9D6C9 (soft white)  #AEB9AE (muted silver)
 */
(function (global) {
  "use strict";

  const C = {
    neon: "#7FE35A",
    core: "#5EC93B",
    deep: "#4BB42A",
    void: "#050805",
    studio: "#07140A",
    glass: "#0B1A0E",
    surf: "#15311B",
    white: "#EAF3E6",
    soft: "#C9D6C9",
    muted: "#AEB9AE",
  };

  // --- Deterministic Easing & Math ---
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
  const lerp = (a, b, u) => a + (b - a) * u;
  const smooth = (u) => { const x = clamp(u); return x * x * (3 - 2 * x); };
  const easeOutExpo = (u) => { const x = clamp(u); return x >= 1 ? 1 : 1 - Math.pow(2, -10 * x); };
  const easeInOutCubic = (u) => { const x = clamp(u); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  const easeOutBack = (u) => { const x = clamp(u); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
  const springOut = (u) => {
    const x = clamp(u);
    return x >= 1 ? 1 : 1 - Math.exp(-7 * x) * Math.cos(11 * x);
  };
  const esc = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const f = (n) => Number(n).toFixed(1);

  function resamplePts(pts, count) {
    if (!pts.length) return [];
    if (pts.length === 1) return Array.from({ length: count }, () => pts[0]);
    const dists = [0];
    let total = 0;
    for (let i = 1; i < pts.length; i++) {
      total += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      dists.push(total);
    }
    if (total < 1e-4) return Array.from({ length: count }, () => pts[0]);
    const out = [];
    for (let k = 0; k < count; k++) {
      const target = (k / (count - 1)) * total;
      let j = 1;
      while (j < dists.length - 1 && dists[j] < target) j++;
      const segLen = Math.max(1e-6, dists[j] - dists[j - 1]);
      const u = (target - dists[j - 1]) / segLen;
      out.push([lerp(pts[j - 1][0], pts[j][0], u), lerp(pts[j - 1][1], pts[j][1], u)]);
    }
    return out;
  }

  function morphPolyline(ptsA, ptsB, u, count = 48) {
    const a = resamplePts(ptsA, count);
    const b = resamplePts(ptsB, count);
    const t = easeInOutCubic(u);
    let d = "";
    for (let i = 0; i < count; i++) {
      const x = lerp(a[i][0], b[i][0], t);
      const y = lerp(a[i][1], b[i][1], t);
      d += (i === 0 ? "M" : "L") + f(x) + " " + f(y) + " ";
    }
    return d.trim();
  }

  function prand(seed) {
    const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453123;
    return x - Math.floor(x);
  }

  function polar(cx, cy, r, deg) {
    const rad = (deg - 90) * Math.PI / 180;
    return [cx + r * Math.cos(rad), cy + r * Math.sin(rad)];
  }

  // Math-angle polar (0=right, 90=down, 180=left, -90=up) for exact official logo tracing
  function polarMath(cx, cy, r, deg) {
    const rad = deg * Math.PI / 180;
    return [cx + r * Math.cos(rad), cy + r * Math.sin(rad)];
  }

  function arcPath(cx, cy, r, startDeg, endDeg) {
    const span = Math.max(0.5, Math.min(359.5, endDeg - startDeg));
    const [x0, y0] = polar(cx, cy, r, startDeg);
    const [x1, y1] = polar(cx, cy, r, startDeg + span);
    const large = span > 180 ? 1 : 0;
    return `M${f(x0)} ${f(y0)} A${f(r)} ${f(r)} 0 ${large} 1 ${f(x1)} ${f(y1)}`;
  }

  function arcPathMath(cx, cy, r, startDeg, spanDeg) {
    const span = Math.max(0.5, Math.min(359.5, spanDeg));
    const [x0, y0] = polarMath(cx, cy, r, startDeg);
    const [x1, y1] = polarMath(cx, cy, r, startDeg + span);
    const large = span > 180 ? 1 : 0;
    return `M${f(x0)} ${f(y0)} A${f(r)} ${f(r)} 0 ${large} 1 ${f(x1)} ${f(y1)}`;
  }

  // Rich 3D clay / glossy app-icon SVG shaders (strictly Readers Mix 10-color palette)
  function sharedDefs() {
    return `<defs>
      <!-- Glossy 3D bright green front face -->
      <linearGradient id="gClay" x1="15%" y1="5%" x2="85%" y2="95%">
        <stop offset="0%" stop-color="#EAF3E6"/>
        <stop offset="16%" stop-color="#7FE35A"/>
        <stop offset="62%" stop-color="#5EC93B"/>
        <stop offset="100%" stop-color="#4BB42A"/>
      </linearGradient>
      <!-- Solid sculpted emerald body (for dark 3D casings & bevels) -->
      <linearGradient id="gBody" x1="10%" y1="0%" x2="90%" y2="100%">
        <stop offset="0%" stop-color="#15311B"/>
        <stop offset="52%" stop-color="#0B1A0E"/>
        <stop offset="100%" stop-color="#07140A"/>
      </linearGradient>
      <!-- Extruded 3D side-wall shadow -->
      <linearGradient id="gExtrude" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#0B1A0E"/>
        <stop offset="100%" stop-color="#050805"/>
      </linearGradient>
      <!-- Vertical glossy 3D cylinder/bar -->
      <linearGradient id="gBar3D" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#7FE35A"/>
        <stop offset="45%" stop-color="#5EC93B"/>
        <stop offset="85%" stop-color="#4BB42A"/>
        <stop offset="100%" stop-color="#15311B"/>
      </linearGradient>
      <!-- Glossy 3D sphere / orb (off-center specular highlight) -->
      <radialGradient id="gOrb" cx="32%" cy="28%" r="68%">
        <stop offset="0%" stop-color="#EAF3E6"/>
        <stop offset="28%" stop-color="#7FE35A"/>
        <stop offset="68%" stop-color="#4BB42A"/>
        <stop offset="100%" stop-color="#0B1A0E"/>
      </radialGradient>
      <!-- Dark glossy 3D sphere -->
      <radialGradient id="gDarkOrb" cx="30%" cy="25%" r="72%">
        <stop offset="0%" stop-color="#15311B"/>
        <stop offset="58%" stop-color="#0B1A0E"/>
        <stop offset="100%" stop-color="#050805"/>
      </radialGradient>
      <!-- Specular glass streak -->
      <linearGradient id="gSpec" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#EAF3E6" stop-opacity="0.72"/>
        <stop offset="48%" stop-color="#7FE35A" stop-opacity="0.18"/>
        <stop offset="100%" stop-color="#7FE35A" stop-opacity="0"/>
      </linearGradient>
      <!-- Volumetric light cone -->
      <linearGradient id="gBeam" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#7FE35A" stop-opacity="0.48"/>
        <stop offset="100%" stop-color="#7FE35A" stop-opacity="0"/>
      </linearGradient>
      <!-- Studio backdrop radial glow (restrained accent) -->
      <radialGradient id="gHalo" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="#5EC93B" stop-opacity="0.34"/>
        <stop offset="55%" stop-color="#15311B" stop-opacity="0.16"/>
        <stop offset="100%" stop-color="#050805" stop-opacity="0"/>
      </radialGradient>
      <!-- Reflective studio floor shadow + green bounce -->
      <radialGradient id="gFloor" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="#5EC93B" stop-opacity="0.42"/>
        <stop offset="52%" stop-color="#15311B" stop-opacity="0.24"/>
        <stop offset="100%" stop-color="#050805" stop-opacity="0"/>
      </radialGradient>
      <filter id="fShadow" x="-25%" y="-25%" width="150%" height="150%">
        <feDropShadow dx="0" dy="16" stdDeviation="12" flood-color="#050805" flood-opacity="0.82"/>
      </filter>
      <filter id="fLogoShadow" x="-25%" y="-25%" width="150%" height="150%" color-interpolation-filters="sRGB"><feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#62A939" flood-opacity="0.18"/></filter>
      <filter id="fGlow" x="-25%" y="-25%" width="150%" height="150%">
        <feGaussianBlur stdDeviation="5.5" result="b"/>
        <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
      </filter>
      <filter id="fBloom" x="-35%" y="-35%" width="170%" height="170%">
        <feGaussianBlur stdDeviation="11" result="b"/>
        <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
      </filter>
    </defs>`;
  }

  // Glossy reflective studio pedestal + contact drop shadow
  function studioPedestal(y = 562, rx = 250, ry = 38) {
    return `
      <ellipse cx="320" cy="${f(y)}" rx="${f(rx * 1.12)}" ry="${f(ry * 1.25)}" fill="url(#gFloor)"/>
      <ellipse cx="320" cy="${f(y - 2)}" rx="${f(rx * 0.68)}" ry="${f(ry * 0.55)}" fill="#050805" opacity="0.72"/>
      <ellipse cx="320" cy="${f(y)}" rx="${f(rx * 0.92)}" ry="${f(ry * 0.72)}" fill="none" stroke="#5EC93B" stroke-width="2" opacity="0.32"/>
      <ellipse cx="320" cy="${f(y)}" rx="${f(rx * 0.56)}" ry="${f(ry * 0.42)}" fill="none" stroke="#7FE35A" stroke-width="1.6" opacity="0.26"/>
    `;
  }

  // Orbiting 3D depth spheres & floating micro-shards so no frame is a lone icon in a void
  function orbitDepth(t, seed = 1, count = 7, rad = 248) {
    let out = "";
    for (let i = 0; i < count; i++) {
      const a = (i / count) * 360 + t * (14 + (i % 3) * 6);
      const r = rad - (i % 3) * 28 + Math.sin(t * 2 + i) * 10;
      const [x, y] = polar(320, 305, r, a);
      const sz = 5 + (i % 3) * 3.5;
      const op = 0.45 + 0.45 * (0.5 + 0.5 * Math.sin(t * 3 + i * 1.4));
      out += `<circle cx="${f(x)}" cy="${f(y)}" r="${f(sz)}" fill="${i % 2 ? "url(#gOrb)" : C.neon}" opacity="${f(op)}"/>`;
    }
    return out;
  }

  // =========================================================================
  // 44 VOLUMETRIC 3D-STYLED ILLUSTRATED SVG METAPHORS (640x640 viewBox)
  // =========================================================================
  // Small CPU-only mesh projector. Vertices remain in object coordinates;
  // camera rotation, perspective, depth sort and face shading are deterministic.
  function projectMesh(parts, yaw, pitch, cy = 315) {
    const ca = Math.cos(yaw), sa = Math.sin(yaw);
    const cb = Math.cos(pitch), sb = Math.sin(pitch);
    const rotate = ([x,y,z]) => {
      const xx = x*ca + z*sa, zz = -x*sa + z*ca;
      return [xx, y*cb - zz*sb, y*sb + zz*cb];
    };
    const faces = [];
    for (const part of parts) {
      const vertices = part.vertices.map(rotate);
      for (const face of part.faces) {
        const points = face.map(i => vertices[i]);
        const [a,b,c] = points;
        const u = b.map((v,i) => v-a[i]), v = c.map((v,i) => v-a[i]);
        const n = [u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
        const length = Math.hypot(...n);
        if (length < 1e-6) continue;
        const center = [0,1,2].map(i=>points.reduce((sum,q)=>sum+q[i],0)/points.length);
        // Camera is on the positive z axis, 850 units from the origin.
        if (n[0]*(-center[0])+n[1]*(-center[1])+n[2]*(850-center[2]) <= 0) continue;
        const light = clamp((n[0]*(-0.4)+n[1]*(-0.6)+n[2]*0.69)/length,0,1);
        const coords = points.map(([x,y,z]) => {
          const s = 850 / Math.max(100,850-z);
          return f(320+x*s)+","+f(cy+y*s);
        }).join(" ");
        faces.push({z:center[2],coords,fill:part.color,shade:0.44*(1-light)});
      }
    }
    return faces.sort((a,b)=>a.z-b.z).map(q =>
      `<polygon data-mesh-face="1" points="${q.coords}" fill="${q.fill}" stroke="${q.fill}" stroke-width="0.8"/><polygon points="${q.coords}" fill="#050805" opacity="${q.shade.toFixed(3)}"/>`
    ).join("");
  }

  // Cylinder along the x axis: caps and side quads share exact vertices.
  function cylinderMesh(x, half, radius, color, segments = 20) {
    const vertices = [];
    for (const end of [-half,half]) {
      for (let i=0;i<segments;i++) {
        const a=2*Math.PI*i/segments;
        vertices.push([x+end,radius*Math.cos(a),radius*Math.sin(a)]);
      }
    }
    const faces = [Array.from({length:segments},(_,i)=>segments-1-i),
      Array.from({length:segments},(_,i)=>segments+i)];
    for(let i=0;i<segments;i++){
      const j=(i+1)%segments;
      faces.push([i,j,segments+j,segments+i]);
    }
    return {vertices,faces,color};
  }

  // A rigid part may be translated independently before camera projection.
  function translateMesh(part, dx, dy, dz) {
    return Object.assign({}, part, {
      vertices: part.vertices.map(([x,y,z]) => [x+dx,y+dy,z+dz])
    });
  }

  // Reusable box mesh with outward-facing winding for educational assemblies.
  function boxMesh(x,y,z,hx,hy,hz,color) {
    return {
      vertices: [[-hx,-hy,-hz],[hx,-hy,-hz],[hx,hy,-hz],[-hx,hy,-hz],
        [-hx,-hy,hz],[hx,-hy,hz],[hx,hy,hz],[-hx,hy,hz]]
        .map(([a,b,c])=>[a+x,b+y,c+z]),
      faces: [[3,2,1,0],[4,5,6,7],[0,1,5,4],[3,7,6,2],[0,4,7,3],[1,2,6,5]],
      color
    };
  }

  const R = {
    // 1. BRAIN: Unmistakable glossy 3D anatomical brain (sculpted left/right hemispheres + sulci) inside dark-glass head silhouette + 30m clock
    brain(p, t, params) {
      const enter = springOut(p * 2.1);
      const pulse = 0.96 + 0.04 * Math.sin(t * 4.2);
      const mins = params && params.clock_minutes ? Number(params.clock_minutes) : 0;
      const showClock = Boolean((params && params.show_clock) || mins > 0);
      const targetDeg = mins > 0 ? (mins / 60) * 360 : 180;
      const sweepDeg = targetDeg * easeInOutCubic(clamp((p - 0.06) / 0.72));

      // Sleek dark-glass head silhouette framing the brain (gives instant unmistakable anatomical context!)
      const headPath = "M248 504 C242 454 226 426 202 396 C162 350 152 288 166 228 C184 142 254 98 340 104 C424 110 474 174 470 254 C468 286 486 312 494 328 C500 340 490 352 476 355 L470 364 C470 388 462 418 444 428 C426 438 404 436 394 452 C386 468 388 492 394 504 Z";

      // Solid glossy 3D sculpted anatomical brain (two curved hemisphere lobes + cerebellum)
      const brainMain = "M220 264 C208 214 238 162 294 152 C328 140 378 146 408 172 C444 192 456 238 438 282 C442 320 416 356 376 360 C346 372 298 368 268 348 C230 342 206 306 220 264 Z";
      const brainRightShade = "M328 148 C362 146 394 158 408 172 C444 192 456 238 438 282 C442 320 416 356 376 360 C358 366 340 368 326 366 Z";
      const sulci = [
        "M244 242 C268 214 304 218 314 244 C322 266 298 286 270 282",
        "M334 192 C368 186 404 208 406 240 C408 266 382 282 356 274",
        "M246 304 C268 284 304 288 318 312 C326 328 310 344 286 340",
        "M340 298 C370 288 406 302 412 328 C414 344 392 354 366 348",
        "M326 160 C330 222 328 292 326 356",
      ];
      let sulciSvg = sulci.map((d, i) =>
        `<path d="${d}" fill="none" stroke="#07140A" stroke-width="${i === 4 ? 10 : 9}" stroke-linecap="round" opacity="0.72"/>
         <path d="${d}" fill="none" stroke="#EAF3E6" stroke-width="3" stroke-linecap="round" opacity="0.65"/>`
      ).join("");

      let clockSvg = "";
      if (showClock) {
        const [hx, hy] = polar(320, 294, 248, sweepDeg);
        clockSvg = `
          <circle cx="320" cy="294" r="248" fill="none" stroke="#0B1A0E" stroke-width="22"/>
          <circle cx="320" cy="294" r="248" fill="none" stroke="#15311B" stroke-width="16"/>
          <path d="${arcPath(320, 294, 248, 0, Math.max(4, sweepDeg))}" fill="none" stroke="url(#gClay)" stroke-width="20" stroke-linecap="round" filter="url(#fGlow)"/>
          <circle cx="${f(hx)}" cy="${f(hy)}" r="15" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="3"/>
          ${mins > 0 ? `<g transform="translate(494,108)" filter="url(#fShadow)">
            <rect x="-64" y="-34" width="128" height="68" rx="34" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="5"/>
            <rect x="-54" y="-26" width="108" height="22" rx="11" fill="url(#gSpec)" opacity="0.5"/>
            <text x="0" y="12" text-anchor="middle" fill="#EAF3E6" font-family="Montserrat,Cairo,sans-serif" font-size="34" font-weight="900">${mins}m</text>
          </g>` : ""}
        `;
      }

      return `
        ${studioPedestal(566, 255, 36)}
        <circle cx="320" cy="294" r="255" fill="url(#gHalo)"/>
        ${orbitDepth(t, 1, 7, 276)}
        ${clockSvg}
        <g transform="translate(320,300) scale(${f((0.86 + 0.14 * enter) * pulse)}) translate(-320,-300)" filter="url(#fShadow)">
          <path d="${headPath}" transform="translate(8,12)" fill="url(#gExtrude)"/>
          <path d="${headPath}" fill="url(#gBody)" stroke="#5EC93B" stroke-width="6"/>
          <path d="${brainMain}" transform="translate(6,10)" fill="#050805" opacity="0.65"/>
          <path d="${brainMain}" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="5"/>
          <path d="${brainRightShade}" fill="#07140A" opacity="0.18"/>
          <ellipse cx="288" cy="196" rx="56" ry="22" transform="rotate(-18 288 196)" fill="url(#gSpec)" opacity="0.72"/>
          ${sulciSvg}
        </g>
      `;
    },

    // 2. NEURONS: Dense, frame-filling 3D glossy neural network with thick sculpted axons & traveling orbs
    neurons(p, t) {
      const nodes = [
        [320, 305, 52], [128, 148, 34], [512, 144, 36], [108, 382, 32],
        [528, 392, 34], [228, 512, 30], [434, 506, 32], [318, 96, 30],
        [194, 268, 26], [452, 268, 26], [150, 488, 22], [504, 486, 22],
      ];
      const edges = [
        [0,1],[0,2],[0,3],[0,4],[0,5],[0,6],[0,7],[0,8],[0,9],
        [1,7],[2,7],[1,8],[8,3],[2,9],[9,4],[3,5],[4,6],[5,6],[3,10],[10,5],[4,11],[11,6],
      ];
      let axons = "";
      let pulses = "";
      edges.forEach(([a, b], i) => {
        const [x0, y0] = nodes[a], [x1, y1] = nodes[b];
        const mx = (x0 + x1) / 2 + (i % 2 ? 26 : -26);
        const my = (y0 + y1) / 2 + (i % 3 ? -20 : 20);
        const draw = easeOutExpo(clamp((p * 1.7 - i * 0.025) / 0.50));
        const len = Math.hypot(x1 - x0, y1 - y0) * 1.25;
        const primary = i < 9;
        axons += `
          <path d="M${x0} ${y0} Q${f(mx)} ${f(my)} ${x1} ${y1}" fill="none" stroke="#0B1A0E" stroke-width="${primary ? 18 : 11}" stroke-linecap="round" stroke-dasharray="${f(len)}" stroke-dashoffset="${f(len * (1 - draw))}"/>
          <path d="M${x0} ${y0} Q${f(mx)} ${f(my)} ${x1} ${y1}" fill="none" stroke="${primary ? "url(#gClay)" : C.deep}" stroke-width="${primary ? 10 : 6}" stroke-linecap="round" stroke-dasharray="${f(len)}" stroke-dashoffset="${f(len * (1 - draw))}" opacity="${primary ? 0.95 : 0.72}"/>
        `;
        if (draw > 0.3) {
          const u = (t * (0.85 + (i % 4) * 0.25) + i * 0.19) % 1;
          const sx = (1 - u) * (1 - u) * x0 + 2 * (1 - u) * u * mx + u * u * x1;
          const sy = (1 - u) * (1 - u) * y0 + 2 * (1 - u) * u * my + u * u * y1;
          pulses += `<circle cx="${f(sx)}" cy="${f(sy)}" r="11" fill="#7FE35A" opacity="0.45"/>
                     <circle cx="${f(sx)}" cy="${f(sy)}" r="6" fill="#EAF3E6" filter="url(#fGlow)"/>`;
        }
      });
      let somas = "";
      nodes.forEach(([x, y, r], i) => {
        const sc = springOut(clamp((p * 1.8 - i * 0.03) / 0.42));
        const rr = r * sc;
        somas += `
          <circle cx="${f(x + 6)}" cy="${f(y + 10)}" r="${f(rr)}" fill="#050805" opacity="0.72"/>
          <circle cx="${x}" cy="${y}" r="${f(rr)}" fill="url(#gOrb)" stroke="#15311B" stroke-width="3.5"/>
          <ellipse cx="${f(x - rr * 0.26)}" cy="${f(y - rr * 0.28)}" rx="${f(rr * 0.34)}" ry="${f(rr * 0.18)}" transform="rotate(-28 ${f(x - rr * 0.26)} ${f(y - rr * 0.28)})" fill="#EAF3E6" opacity="0.65"/>
        `;
      });
      return `
        <circle cx="320" cy="305" r="295" fill="url(#gHalo)"/>
        <g>${axons}${pulses}${somas}</g>
      `;
    },

    // 3. CLOCK_HOURGLASS: Solid 3D glossy bevelled chronometer
    clock_hourglass(p, t, params) {
      const enter = springOut(p * 2.2);
      const mins = params && params.clock_minutes ? Number(params.clock_minutes) : 0;
      const targetDeg = (mins / 60) * 360;
      const sweep = targetDeg * easeInOutCubic(clamp((p - 0.05) / 0.78));
      let ticks = "";
      for (let i = 0; i < 12; i++) {
        const [x0, y0] = polar(320, 315, 162, i * 30);
        const [x1, y1] = polar(320, 315, 192, i * 30);
        const lit = i * 30 <= sweep;
        ticks += `<line x1="${f(x0)}" y1="${f(y0)}" x2="${f(x1)}" y2="${f(y1)}" stroke="${lit ? C.neon : C.muted}" stroke-width="${i % 3 === 0 ? 10 : 6}" stroke-linecap="round"/>`;
      }
      const [hx, hy] = polar(320, 315, 146, sweep);
      const numLabel = (params && params.number) ? String(params.number) : (params && params.clock_minutes ? String(params.clock_minutes) : "");
      return `
        ${studioPedestal(572, 245, 34)}
        <circle cx="320" cy="315" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t, 3, 6, 272)}
        <g transform="translate(320,315) scale(${f(0.84 + 0.16 * enter)}) translate(-320,-315)" filter="url(#fShadow)">
          <rect x="278" y="42" width="84" height="36" rx="14" fill="url(#gClay)" stroke="#15311B" stroke-width="4"/>
          <circle cx="328" cy="330" r="236" fill="url(#gExtrude)"/>
          <circle cx="320" cy="315" r="236" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="14"/>
          <circle cx="320" cy="315" r="204" fill="url(#gDarkOrb)" stroke="#15311B" stroke-width="6"/>
          <path d="${arcPath(320, 315, 206, 0, Math.max(4, sweep))}" fill="none" stroke="url(#gClay)" stroke-width="24" stroke-linecap="round" filter="url(#fGlow)"/>
          ${ticks}
          <line x1="320" y1="315" x2="${f(hx)}" y2="${f(hy)}" stroke="#EAF3E6" stroke-width="12" stroke-linecap="round"/>
          <circle cx="320" cy="315" r="24" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="4"/>
          <ellipse cx="265" cy="185" rx="95" ry="34" transform="rotate(-22 265 185)" fill="url(#gSpec)" opacity="0.55"/>
          ${numLabel ? `<text x="320" y="425" text-anchor="middle" fill="#EAF3E6" font-family="Montserrat,Cairo,sans-serif" font-size="52" font-weight="900">${esc(numLabel)}</text>` : ""}
        </g>
      `;
    },

    // 4. LENS_TARGET: Solid 3D optical camera barrel + glossy iris blades + 3D focal orb
    lens_target(p, t) {
      const snap = springOut(clamp((p - 0.10) / 0.55));
      const rot1 = lerp(-68, 0, snap) + Math.sin(t * 2.2) * 3;
      const rot2 = lerp(82, 0, snap) - Math.sin(t * 1.9) * 3;
      const irisR = lerp(118, 62, easeInOutCubic(clamp(p / 0.62)));
      const locked = p > 0.50;
      let blades = "";
      for (let i = 0; i < 6; i++) {
        const a = i * 60 + rot1;
        const p0 = polar(320, 310, irisR + 4, a);
        const p1 = polar(320, 310, 198, a + 16);
        const p2 = polar(320, 310, 198, a + 58);
        blades += `<polygon points="${f(p0[0])},${f(p0[1])} ${f(p1[0])},${f(p1[1])} ${f(p2[0])},${f(p2[1])}" fill="${i % 2 ? "url(#gBody)" : "#15311B"}" stroke="#5EC93B" stroke-width="4"/>`;
      }
      return `
        ${studioPedestal(570, 250, 34)}
        <circle cx="320" cy="310" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t, 4, 6, 274)}
        <g filter="url(#fShadow)">
          <circle cx="328" cy="326" r="236" fill="url(#gExtrude)"/>
          <circle cx="320" cy="310" r="236" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="16"/>
          <g transform="rotate(${f(rot2)} 320 310)">
            <path d="${arcPath(320,310,236,-35,45)} ${arcPath(320,310,236,145,225)}" fill="none" stroke="#EAF3E6" stroke-width="10" stroke-linecap="round" opacity="0.85"/>
          </g>
          <circle cx="320" cy="310" r="198" fill="#07140A"/>
          ${blades}
          <circle cx="320" cy="310" r="${f(irisR)}" fill="url(#gDarkOrb)" stroke="${locked ? C.white : C.neon}" stroke-width="10" filter="url(#fGlow)"/>
          <circle cx="320" cy="310" r="${f(26 + (locked ? 5 * Math.sin(t * 8) : 0))}" fill="url(#gOrb)"/>
          <ellipse cx="268" cy="182" rx="108" ry="34" transform="rotate(-24 268 182)" fill="url(#gSpec)" opacity="0.65"/>
        </g>
      `;
    },

    // 5. VAULT_LOCK: Heavy sculpted 3D armored steel vault with extruded depth + glossy locking wheel
    vault_lock(p, t) {
      const enter = springOut(p * 2.2);
      const wheelRot = lerp(-135, 0, easeInOutCubic(clamp(p / 0.62)));
      const boltPush = springOut(clamp((p - 0.44) / 0.34));
      const locked = p > 0.60;
      // Reveal a shallow exploded assembly at entry, then seat it into the lock.
      const gap = 1 - smooth(clamp(p / 0.43));
      const housing = [
        boxMesh(0,0,0,188,188,34,C.surf),
        translateMesh(boxMesh(0,0,42,174,174,8,C.deep),0,0,42*gap)
      ];
      let spokes = "";
      for (let i = 0; i < 4; i++) {
        const [x1, y1] = polar(320, 315, 108, i * 90);
        spokes += `<line x1="320" y1="315" x2="${f(x1)}" y2="${f(y1)}" stroke="url(#gClay)" stroke-width="22" stroke-linecap="round"/>`;
      }
      let bolts = "";
      for (let i = 0; i < 4; i++) {
        const ang = 45 + i * 90;
        const [bx0, by0] = polar(320, 315, 154 + 18 * boltPush, ang);
        const [bx1, by1] = polar(320, 315, 206 + 22 * boltPush, ang);
        bolts += `<line x1="${f(bx0)}" y1="${f(by0)}" x2="${f(bx1)}" y2="${f(by1)}" stroke="${locked ? C.white : C.neon}" stroke-width="24" stroke-linecap="round" filter="url(#fGlow)"/>`;
      }
      return `
        ${studioPedestal(574, 255, 34)}
        <circle cx="320" cy="315" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t, 5, 6, 278)}
        <g data-projected-mesh="vault" opacity="${f(gap)}">
          ${projectMesh(housing,-0.48,0.16,315)}
        </g>
        <g transform="translate(320,315) scale(${f(0.84 + 0.16 * enter)}) translate(-320,-315)" opacity="${f(1-0.75*gap)}" filter="url(#fShadow)">
          <rect x="108" y="114" width="444" height="444" rx="74" fill="url(#gExtrude)"/>
          <rect x="96" y="96" width="448" height="448" rx="74" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="14"/>
          <rect x="134" y="134" width="372" height="372" rx="52" fill="#07140A" stroke="#15311B" stroke-width="8"/>
          <rect x="122" y="108" width="396" height="44" rx="22" fill="url(#gSpec)" opacity="0.55"/>
          ${bolts}
          <g transform="rotate(${f(wheelRot)} 320 315)">
            <circle cx="326" cy="327" r="118" fill="none" stroke="#050805" stroke-width="26"/>
            <circle cx="320" cy="315" r="118" fill="none" stroke="url(#gClay)" stroke-width="24" filter="url(#fGlow)"/>
            ${spokes}
            <circle cx="320" cy="315" r="44" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="5"/>
          </g>
        </g>
      `;
    },

    // 6. KNOT_UNTANGLE: Thick glossy 3D cable morphing smoothly into a solid neon beam
    knot_untangle(p, t) {
      const morphU = clamp((p - 0.10) / 0.74);
      const knotPts = [];
      const linePts = [];
      const N = 56;
      for (let i = 0; i < N; i++) {
        const u = i / (N - 1);
        const ang = u * Math.PI * 6;
        const env = Math.sin(u * Math.PI);
        const kx = 68 + u * 504 + Math.sin(ang * 1.35) * 116 * env;
        const ky = 315 + Math.cos(ang * 1.85) * 150 * env + Math.sin(ang * 0.7) * 58 * env;
        knotPts.push([kx, ky]);
        linePts.push([54 + u * 532, 315]);
      }
      const mainD = morphPolyline(knotPts, linePts, morphU, N);
      const shadowPts = knotPts.map(([x, y]) => [x + 8, y + 16]);
      const shadowLine = linePts.map(([x, y]) => [x + 8, y + 16]);
      const shadowD = morphPolyline(shadowPts, shadowLine, morphU, N);
      const headX = lerp(95, 586, easeInOutCubic(morphU));
      return `
        ${studioPedestal(555, 265, 34)}
        <circle cx="${f(headX)}" cy="315" r="${f(185 + 65 * morphU)}" fill="url(#gHalo)"/>
        ${orbitDepth(t, 6, 8, 265)}
        <path d="${shadowD}" fill="none" stroke="#050805" stroke-width="28" stroke-linecap="round" opacity="0.75"/>
        <path d="${mainD}" fill="none" stroke="#15311B" stroke-width="26" stroke-linecap="round"/>
        <path d="${mainD}" fill="none" stroke="url(#gClay)" stroke-width="18" stroke-linecap="round" filter="url(#fGlow)"/>
        <path d="${mainD}" fill="none" stroke="#EAF3E6" stroke-width="5.5" stroke-linecap="round" opacity="0.88"/>
        <circle cx="${f(headX)}" cy="315" r="20" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="4" filter="url(#fGlow)"/>
      `;
    },

    // 7. BOOK_OPEN: Solid 3D hardcover book with glossy glowing pages & light shaft
    book_open(p, t) {
      const open = springOut(p * 2.0);
      const flip = 0.5 + 0.5 * Math.sin(p * Math.PI * 2.5);
      const pageX = lerp(145, 495, flip);
      const pageY = 235 - Math.sin(flip * Math.PI) * 76;
      return `
        ${studioPedestal(555, 265, 34)}
        <polygon points="120,360 520,360 590,65 50,65" fill="url(#gBeam)" opacity="${f(0.45 + 0.35 * open)}"/>
        ${orbitDepth(t, 7, 8, 265)}
        <g transform="translate(320,390) scale(${f(0.84 + 0.16 * open)}) translate(-320,-390)" filter="url(#fShadow)">
          <path d="M68 430 L320 492 L572 430 L550 398 L320 454 L90 398 Z" fill="url(#gClay)" stroke="#15311B" stroke-width="5"/>
          <path d="M88 400 C165 344 252 348 320 432 C388 348 475 344 552 400 L524 248 C458 206 378 222 320 295 C262 222 182 206 116 248 Z" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="10"/>
          <path d="M320 295 L320 442" stroke="#EAF3E6" stroke-width="6"/>
          <path d="M320 432 Q${f((320 + pageX) / 2)} ${f(pageY)} ${f(pageX)} 266" fill="none" stroke="#EAF3E6" stroke-width="8" stroke-linecap="round" filter="url(#fGlow)"/>
          <line x1="152" y1="292" x2="270" y2="324" stroke="#7FE35A" stroke-width="8" stroke-linecap="round"/>
          <line x1="146" y1="330" x2="266" y2="362" stroke="#5EC93B" stroke-width="7" stroke-linecap="round" opacity="0.75"/>
          <line x1="370" y1="324" x2="488" y2="292" stroke="#7FE35A" stroke-width="8" stroke-linecap="round"/>
          <line x1="374" y1="362" x2="494" y2="330" stroke="#5EC93B" stroke-width="7" stroke-linecap="round" opacity="0.75"/>
        </g>
      `;
    },

    // 8. LIGHTBULB: Solid 3D glossy glass & neon bulb with volumetric rays
    lightbulb(p, t) {
      const ignite = easeOutExpo(clamp((p - 0.08) / 0.55));
      const pulse = 0.92 + 0.08 * Math.sin(t * 6);
      let rays = "";
      for (let i = 0; i < 8; i++) {
        const a = i * 45 + t * 14;
        const [x0, y0] = polar(320, 238, 162, a);
        const [x1, y1] = polar(320, 238, 162 + 64 * ignite, a);
        rays += `<line x1="${f(x0)}" y1="${f(y0)}" x2="${f(x1)}" y2="${f(y1)}" stroke="url(#gClay)" stroke-width="14" stroke-linecap="round" opacity="${f(0.9 * ignite)}"/>`;
      }
      return `
        ${studioPedestal(570, 235, 34)}
        <circle cx="320" cy="238" r="${f(265 * ignite * pulse)}" fill="url(#gHalo)"/>
        ${orbitDepth(t, 8, 6, 275)}
        ${rays}
        <g filter="url(#fShadow)">
          <path d="M196 238 C196 156 250 100 320 100 C390 100 444 156 444 238 C444 298 402 336 386 388 L254 388 C238 336 196 298 196 238 Z" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="6"/>
          <ellipse cx="268" cy="176" rx="46" ry="22" transform="rotate(-32 268 176)" fill="#EAF3E6" opacity="0.72"/>
          <path d="M282 384 L300 266 L320 296 L340 266 L358 384" fill="none" stroke="#07140A" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" opacity="0.55"/>
          <path d="M282 384 L300 266 L320 296 L340 266 L358 384" fill="none" stroke="#EAF3E6" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
          <rect x="254" y="400" width="132" height="32" rx="14" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="6"/>
          <rect x="266" y="440" width="108" height="32" rx="14" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="6"/>
          <path d="M284 478 L356 478 L342 512 L298 512 Z" fill="url(#gClay)"/>
        </g>
      `;
    },

    // 9. GEARS: Three chunky 3D sculpted meshing gears
    gears(p, t) {
      function gearPath(cx, cy, rOuter, rInner, teeth) {
        let d = "";
        for (let i = 0; i < teeth; i++) {
          const a0 = (i / teeth) * 360, a1 = ((i + 0.24) / teeth) * 360, a2 = ((i + 0.50) / teeth) * 360, a3 = ((i + 0.74) / teeth) * 360;
          const p0 = polar(cx, cy, rInner, a0), p1 = polar(cx, cy, rOuter, a1), p2 = polar(cx, cy, rOuter, a2), p3 = polar(cx, cy, rInner, a3);
          d += (i === 0 ? "M" : "L") + `${f(p0[0])} ${f(p0[1])} L${f(p1[0])} ${f(p1[1])} L${f(p2[0])} ${f(p2[1])} L${f(p3[0])} ${f(p3[1])} `;
        }
        return d + "Z";
      }
      const rot = t * 48, sc = springOut(p * 2.2);
      return `
        ${studioPedestal(568, 255, 34)}
        <circle cx="320" cy="315" r="265" fill="url(#gHalo)"/>
        <g transform="translate(320,315) scale(${f(0.84 + 0.16 * sc)}) translate(-320,-315)" filter="url(#fShadow)">
          <g transform="rotate(${f(rot)} 240 272)">
            <path d="${gearPath(240, 272, 134, 102, 12)}" fill="url(#gClay)" stroke="#15311B" stroke-width="6"/>
            <circle cx="240" cy="272" r="48" fill="url(#gDarkOrb)" stroke="#EAF3E6" stroke-width="6"/>
          </g>
          <g transform="rotate(${f(-rot * 1.5 + 15)} 434 202)">
            <path d="${gearPath(434, 202, 86, 64, 8)}" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="7"/>
            <circle cx="434" cy="202" r="30" fill="url(#gOrb)"/>
          </g>
          <g transform="rotate(${f(-rot * 1.2 + 10)} 414 416)">
            <path d="${gearPath(414, 416, 106, 80, 10)}" fill="url(#gClay)" stroke="#15311B" stroke-width="6"/>
            <circle cx="414" cy="416" r="38" fill="url(#gDarkOrb)" stroke="#EAF3E6" stroke-width="5"/>
          </g>
        </g>
      `;
    },

    // 10. SEED_TREE: Solid 3D clay tree blooming from sculpted glowing mound
    seed_tree(p, t) {
      const grow = easeInOutCubic(clamp(p / 0.75));
      const leafU = springOut(clamp((p - 0.30) / 0.55));
      const stemTop = lerp(475, 225, grow);
      const leaves = [[320, 165, 78], [228, 232, 66], [412, 232, 66], [206, 308, 56], [434, 308, 56], [320, 245, 72]];
      let canopy = leaves.map(([lx, ly, lr], i) => {
        const s = springOut(clamp((p - 0.28 - i * 0.05) / 0.40));
        return `<circle cx="${f(lx + 6)}" cy="${f(ly + 12)}" r="${f(lr * s)}" fill="#07140A"/>
                <circle cx="${lx}" cy="${ly}" r="${f(lr * s)}" fill="url(#gOrb)" stroke="#15311B" stroke-width="4"/>`;
      }).join("");
      return `
        ${studioPedestal(550, 255, 34)}
        <circle cx="320" cy="255" r="255" fill="url(#gHalo)" opacity="${f(0.4 + 0.6 * leafU)}"/>
        ${orbitDepth(t, 10, 7, 272)}
        <g filter="url(#fShadow)">
          <ellipse cx="320" cy="505" rx="176" ry="34" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="6"/>
          <path d="M320 502 Q312 380 320 ${f(stemTop)}" fill="none" stroke="url(#gClay)" stroke-width="24" stroke-linecap="round"/>
          ${canopy}
        </g>
      `;
    },

    // 11. MOUNTAIN_FLAG: Sculpted 3D mountain peaks + glowing trail + solid 3D summit flag
    mountain_flag(p, t) {
      const trailU = easeInOutCubic(clamp(p / 0.68));
      const flagU = springOut(clamp((p - 0.52) / 0.34));
      const wave = Math.sin(t * 7) * 8;
      return `
        ${studioPedestal(558, 270, 34)}
        <circle cx="320" cy="230" r="255" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <polygon points="55,522 238,242 418,522" fill="url(#gBody)" stroke="#15311B" stroke-width="5"/>
          <polygon points="228,522 442,272 590,522" fill="url(#gBody)" stroke="#15311B" stroke-width="5"/>
          <polygon points="105,522 320,164 535,522" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
          <polygon points="320,164 535,522 320,522" fill="#07140A" opacity="0.45"/>
          <path d="M168 514 Q248 420 264 352 T320 178" fill="none" stroke="url(#gClay)" stroke-width="14" stroke-linecap="round" stroke-dasharray="450" stroke-dashoffset="${f(450 * (1 - trailU))}" filter="url(#fGlow)"/>
          <g transform="translate(320,164) scale(${f(flagU)})">
            <line x1="0" y1="0" x2="0" y2="-98" stroke="#EAF3E6" stroke-width="9" stroke-linecap="round"/>
            <path d="M0 -96 Q44 ${f(-104 + wave)} 92 -80 Q44 ${f(-60 + wave)} 0 -52 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="3"/>
          </g>
        </g>
      `;
    },

    // 12. ROAD_FORK: Solid 3D diverging highway with glossy lit neon chosen lane
    road_fork(p, t) {
      const u = easeInOutCubic(clamp(p / 0.72));
      const dash = (t * 90) % 44;
      return `
        ${studioPedestal(562, 265, 34)}
        <circle cx="440" cy="200" r="215" fill="url(#gHalo)" opacity="${f(0.4 + 0.6 * u)}"/>
        <g filter="url(#fShadow)">
          <path d="M262 544 L286 355 L92 155 L178 136 L320 296 L462 136 L548 155 L354 355 L378 544 Z" fill="url(#gBody)" stroke="#15311B" stroke-width="8"/>
          <path d="M320 538 L320 338 L142 162" fill="none" stroke="#15311B" stroke-width="14" stroke-dasharray="22 18"/>
          <path d="M320 538 L320 338 L502 158" fill="none" stroke="url(#gClay)" stroke-width="24" stroke-linecap="round" stroke-dasharray="590" stroke-dashoffset="${f(590 * (1 - u))}" filter="url(#fGlow)"/>
          <path d="M320 538 L320 338 L502 158" fill="none" stroke="#EAF3E6" stroke-width="6" stroke-dasharray="20 24" stroke-dashoffset="${f(-dash)}"/>
          <polygon points="508,114 542,174 476,164" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="4" opacity="${f(u)}"/>
        </g>
      `;
    },

    // 13. LADDER_STAIRS: Chunky 3D extruded ascending blocks + glossy bouncing orb
    ladder_stairs(p, t) {
      let steps = "";
      for (let i = 0; i < 5; i++) {
        const s = springOut(clamp((p * 1.6 - i * 0.13) / 0.36));
        const x = 92 + i * 92, y = 456 - i * 74, w = 104, h = 548 - y;
        steps += `<g opacity="${f(s)}" transform="translate(0,${f((1 - s) * 38)})">
          <rect x="${x + 10}" y="${y + 12}" width="${w}" height="${h}" rx="18" fill="#050805" opacity="0.72"/>
          <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="18" fill="${i === 4 ? "url(#gBar3D)" : "url(#gBody)"}" stroke="url(#gClay)" stroke-width="6"/>
          <rect x="${x + 12}" y="${y + 10}" width="${w - 24}" height="14" rx="7" fill="url(#gSpec)" opacity="0.75"/>
        </g>`;
      }
      const orbP = easeInOutCubic(clamp((p - 0.1) / 0.78));
      const ox = lerp(142, 512, orbP), oy = lerp(410, 128, orbP) - Math.abs(Math.sin(orbP * Math.PI * 4)) * 38;
      return `
        ${studioPedestal(564, 265, 34)}
        <circle cx="${f(ox)}" cy="${f(oy)}" r="185" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">${steps}</g>
        <circle cx="${f(ox)}" cy="${f(oy)}" r="30" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="4" filter="url(#fGlow)"/>
      `;
    },

    // 14. SCALE_BALANCE: Solid 3D bevelled balance scale tilting to level
    scale_balance(p, t) {
      const tilt = lerp(-18, 0, springOut(clamp((p - 0.08) / 0.65))) + Math.sin(t * 2.5) * 1.5;
      const rad = tilt * Math.PI / 180;
      const lx = 320 - Math.cos(rad) * 184, ly = 232 - Math.sin(rad) * 184;
      const rx = 320 + Math.cos(rad) * 184, ry = 232 + Math.sin(rad) * 184;
      return `
        ${studioPedestal(565, 250, 34)}
        <circle cx="320" cy="295" r="255" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <rect x="192" y="492" width="256" height="40" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="6"/>
          <rect x="306" y="168" width="28" height="330" rx="14" fill="url(#gClay)"/>
          <line x1="${f(lx)}" y1="${f(ly)}" x2="${f(rx)}" y2="${f(ry)}" stroke="#EAF3E6" stroke-width="16" stroke-linecap="round"/>
          <circle cx="320" cy="232" r="28" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="5"/>
          <path d="M${f(lx)} ${f(ly)} L${f(lx - 58)} ${f(ly + 124)} L${f(lx + 58)} ${f(ly + 124)} Z" fill="none" stroke="#5EC93B" stroke-width="6"/>
          <path d="M${f(lx - 72)} ${f(ly + 124)} Q${f(lx)} ${f(ly + 178)} ${f(lx + 72)} ${f(ly + 124)} Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="4"/>
          <path d="M${f(rx)} ${f(ry)} L${f(rx - 58)} ${f(ry + 124)} L${f(rx + 58)} ${f(ry + 124)} Z" fill="none" stroke="#5EC93B" stroke-width="6"/>
          <path d="M${f(rx - 72)} ${f(ry + 124)} Q${f(rx)} ${f(ry + 178)} ${f(rx + 72)} ${f(ry + 124)} Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="4"/>
        </g>
      `;
    },

    // 15. HEART_PULSE: Solid 3D clay glossy heart + thick ECG pulse
    heart_pulse(p, t) {
      const beat = 1 + 0.08 * Math.pow(Math.max(0, Math.sin(t * 7.5)), 6);
      const ecgU = easeInOutCubic(clamp(p / 0.85));
      const ecgD = "M68 315 L208 315 L246 248 L278 402 L316 196 L354 366 L384 315 L572 315";
      return `
        ${studioPedestal(562, 240, 34)}
        <circle cx="320" cy="300" r="${f(250 * beat)}" fill="url(#gHalo)"/>
        <g transform="translate(320,305) scale(${f(beat)}) translate(-320,-305)" filter="url(#fShadow)">
          <path d="M320 492 C196 402 114 322 114 222 C114 148 168 102 232 102 C276 102 306 128 320 158 C334 128 364 102 408 102 C472 102 526 148 526 222 C526 322 444 402 320 492 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="6"/>
          <ellipse cx="222" cy="186" rx="48" ry="22" transform="rotate(-32 222 186)" fill="#EAF3E6" opacity="0.68"/>
        </g>
        <path d="${ecgD}" fill="none" stroke="#07140A" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="720" stroke-dashoffset="${f(720 * (1 - ecgU))}" opacity="0.65"/>
        <path d="${ecgD}" fill="none" stroke="#EAF3E6" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="720" stroke-dashoffset="${f(720 * (1 - ecgU))}" filter="url(#fGlow)"/>
      `;
    },

    // 16. CHAIN_BREAK: Thick 3D sculpted chain links snapping apart with 3D spark orbs
    chain_break(p, t) {
      const snap = springOut(clamp((p - 0.32) / 0.46));
      const sep = 62 * snap, tilt = 18 * snap;
      let sparks = "";
      if (p > 0.30) {
        const sp = clamp((p - 0.30) / 0.55);
        for (let i = 0; i < 10; i++) {
          const [sx, sy] = polar(320, 315, 28 + 145 * sp, i * 36 + 14);
          sparks += `<circle cx="${f(sx)}" cy="${f(sy)}" r="${f(12 * (1 - sp * 0.5))}" fill="url(#gOrb)" opacity="${f(1 - sp * 0.65)}"/>`;
        }
      }
      return `
        ${studioPedestal(555, 255, 34)}
        <circle cx="320" cy="315" r="${f(165 + 115 * snap)}" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <g transform="translate(${f(-sep)},0) rotate(${f(-tilt)} 250 315)">
            <rect x="74" y="258" width="152" height="114" rx="57" fill="none" stroke="url(#gBody)" stroke-width="34"/>
            <rect x="74" y="258" width="152" height="114" rx="57" fill="none" stroke="url(#gClay)" stroke-width="24"/>
            <rect x="174" y="258" width="144" height="114" rx="57" fill="none" stroke="url(#gClay)" stroke-width="26"/>
          </g>
          <g transform="translate(${f(sep)},0) rotate(${f(tilt)} 390 315)">
            <rect x="322" y="258" width="144" height="114" rx="57" fill="none" stroke="url(#gClay)" stroke-width="26"/>
            <rect x="414" y="258" width="152" height="114" rx="57" fill="none" stroke="url(#gBody)" stroke-width="34"/>
            <rect x="414" y="258" width="152" height="114" rx="57" fill="none" stroke="url(#gClay)" stroke-width="24"/>
          </g>
        </g>
        ${sparks}
      `;
    },

    // 17. BATTERY_CHARGE: Chunky 3D glossy energy cell filling segment by segment
    battery_charge(p, t, params) {
      const drain = params && params.mode === "drain";
      const level = drain ? lerp(0.95, 0.18, easeInOutCubic(p)) : lerp(0.15, 1.0, easeInOutCubic(p));
      let bars = "";
      for (let i = 0; i < 5; i++) {
        const lit = level >= (i + 0.5) / 5;
        const y = 436 - i * 68;
        bars += `<rect x="206" y="${y}" width="228" height="54" rx="16" fill="${lit ? "url(#gClay)" : "#07140A"}" stroke="${lit ? C.white : "#15311B"}" stroke-width="4" ${lit ? 'filter="url(#fGlow)"' : ""}/>`;
      }
      return `
        ${studioPedestal(574, 235, 34)}
        <circle cx="320" cy="315" r="255" fill="url(#gHalo)" opacity="${f(0.35 + 0.65 * level)}"/>
        <g filter="url(#fShadow)">
          <rect x="260" y="76" width="120" height="38" rx="14" fill="url(#gClay)" stroke="#15311B" stroke-width="5"/>
          <rect x="184" y="116" width="286" height="416" rx="44" fill="url(#gExtrude)"/>
          <rect x="176" y="110" width="288" height="416" rx="44" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="12"/>
          ${bars}
          <polygon points="342,205 274,326 326,326 300,432 372,304 320,304" fill="#EAF3E6" stroke="#07140A" stroke-width="4" filter="url(#fGlow)"/>
        </g>
      `;
    },

    // 18. SHIELD: Heavy sculpted 3D split-facet bevelled heraldic shield + orbiting defense orbs
    shield(p, t) {
      const sc = springOut(p * 2.1);
      const rip = 1 + ((t * 0.75) % 0.42);
      const shOuter = "M320 76 L516 154 L496 346 C486 452 408 524 320 562 C232 524 154 452 144 346 L124 154 Z";
      const shRight = "M320 76 L516 154 L496 346 C486 452 408 524 320 562 Z";
      const shInner = "M320 118 L474 180 L458 336 C450 422 388 482 320 516 C252 482 190 422 182 336 L166 180 Z";
      return `
        ${studioPedestal(578, 240, 34)}
        <circle cx="320" cy="315" r="${f(205 * rip)}" fill="none" stroke="#7FE35A" stroke-width="4" opacity="${f(0.45 * (1.42 - rip))}"/>
        <circle cx="320" cy="315" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t, 18, 6, 275)}
        <g transform="translate(320,315) scale(${f(0.84 + 0.16 * sc)}) translate(-320,-315)" filter="url(#fShadow)">
          <path d="${shOuter}" transform="translate(12,18)" fill="url(#gExtrude)"/>
          <path d="${shOuter}" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="6"/>
          <path d="${shRight}" fill="#07140A" opacity="0.22"/>
          <path d="${shInner}" fill="url(#gBody)" stroke="#7FE35A" stroke-width="6"/>
          <ellipse cx="255" cy="185" rx="76" ry="26" transform="rotate(-22 255 185)" fill="url(#gSpec)" opacity="0.65"/>
          <path d="M250 322 L302 374 L402 262" fill="none" stroke="#050805" stroke-width="26" stroke-linecap="round" stroke-linejoin="round" opacity="0.6"/>
          <path d="M250 316 L302 368 L402 256" fill="none" stroke="url(#gClay)" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M250 316 L302 368 L402 256" fill="none" stroke="#EAF3E6" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
        </g>
      `;
    },

    // 19. MAGNET: Heavy 3D U-magnet with glossy metallic tips + orbiting attracted orbs
    magnet(p, t) {
      const sc = springOut(p * 2.1);
      let field = "";
      for (let i = 0; i < 8; i++) {
        const u = (t * 0.8 + i / 8) % 1;
        const x = lerp(95, 225, u) + (i % 2 ? 290 : 0) * (1 - u);
        const y = lerp(75, 195, u) + (i % 3) * 18;
        field += `<circle cx="${f(x)}" cy="${f(y)}" r="${f(10 * (1 - u * 0.35))}" fill="url(#gOrb)"/>`;
      }
      return `
        ${studioPedestal(565, 240, 34)}
        <circle cx="320" cy="310" r="255" fill="url(#gHalo)"/>
        <path d="M168 128 Q320 55 472 128" fill="none" stroke="#7FE35A" stroke-width="6" stroke-dasharray="18 14" opacity="0.75"/>
        ${field}
        <g transform="translate(320,350) scale(${f(0.84 + 0.16 * sc)}) translate(-320,-350)" filter="url(#fShadow)">
          <path d="M188 192 L188 370 C188 460 248 512 320 512 C392 512 452 460 452 370 L452 192" fill="none" stroke="url(#gClay)" stroke-width="64" stroke-linecap="butt"/>
          <path d="M188 192 L188 370 C188 460 248 512 320 512 C392 512 452 460 452 370 L452 192" fill="none" stroke="url(#gBody)" stroke-width="34"/>
          <rect x="154" y="162" width="68" height="58" rx="14" fill="#EAF3E6" stroke="#15311B" stroke-width="5"/>
          <rect x="418" y="162" width="68" height="58" rx="14" fill="#EAF3E6" stroke="#15311B" stroke-width="5"/>
        </g>
      `;
    },

    // 20. COMPASS: Heavy 3D glossy brass-emerald compass with sculpted needle
    compass(p, t) {
      const needleAng = lerp(-135, 0, springOut(clamp(p / 0.72))) + Math.sin(t * 4) * 2.5;
      return `
        ${studioPedestal(572, 245, 34)}
        <circle cx="320" cy="315" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t, 20, 6, 274)}
        <g filter="url(#fShadow)">
          <circle cx="328" cy="330" r="236" fill="url(#gExtrude)"/>
          <circle cx="320" cy="315" r="236" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="16"/>
          <circle cx="320" cy="315" r="196" fill="url(#gDarkOrb)" stroke="#15311B" stroke-width="6"/>
          <ellipse cx="268" cy="186" rx="95" ry="30" transform="rotate(-22 268 186)" fill="url(#gSpec)" opacity="0.58"/>
          <g transform="rotate(${f(needleAng)} 320 315)">
            <polygon points="320,128 360,315 320,288 280,315" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="4"/>
            <polygon points="320,502 360,315 320,342 280,315" fill="url(#gBody)" stroke="#5EC93B" stroke-width="4"/>
            <circle cx="320" cy="315" r="24" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="4"/>
          </g>
        </g>
      `;
    },

    // 21. ROCKET: Chunky 3D glossy clay rocket lifting off with multi-layer volumetric exhaust
    rocket(p, t) {
      const lift = easeInOutCubic(p), yOff = lerp(55, -42, lift);
      const flame = 68 + 30 * (0.5 + 0.5 * Math.sin(t * 28));
      return `
        ${studioPedestal(570, 235, 34)}
        <circle cx="320" cy="${f(310 + yOff)}" r="255" fill="url(#gHalo)"/>
        ${orbitDepth(t * 1.8, 21, 8, 265)}
        <g transform="translate(0,${f(yOff)})" filter="url(#fShadow)">
          <path d="M276 432 Q320 ${f(446 + flame * 1.4)} 364 432 Z" fill="url(#gClay)" filter="url(#fBloom)"/>
          <path d="M294 432 Q320 ${f(438 + flame)} 346 432 Z" fill="#EAF3E6"/>
          <path d="M254 366 L186 446 L262 422 Z" fill="url(#gClay)" stroke="#15311B" stroke-width="5"/>
          <path d="M386 366 L454 446 L378 422 Z" fill="url(#gClay)" stroke="#15311B" stroke-width="5"/>
          <path d="M320 88 C388 164 402 276 392 430 L248 430 C238 276 252 164 320 88 Z" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="10"/>
          <path d="M320 88 C358 134 374 186 382 232 L258 232 C266 186 282 134 320 88 Z" fill="url(#gClay)"/>
          <ellipse cx="294" cy="295" rx="18" ry="64" fill="url(#gSpec)" opacity="0.55"/>
          <circle cx="320" cy="285" r="46" fill="url(#gDarkOrb)" stroke="#EAF3E6" stroke-width="8"/>
          <circle cx="320" cy="285" r="22" fill="url(#gOrb)"/>
        </g>
      `;
    },

    // 22. MAZE_SOLVED: Solid 3D bevelled labyrinth slab with thick glowing solution path
    maze_solved(p, t) {
      const solve = easeInOutCubic(clamp(p / 0.8));
      const solD = "M125 496 L125 388 L244 388 L244 272 L364 272 L364 166 L512 166";
      return `
        ${studioPedestal(570, 255, 34)}
        <circle cx="320" cy="315" r="260" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <rect x="108" y="122" width="444" height="422" rx="44" fill="url(#gExtrude)"/>
          <rect x="96" y="106" width="448" height="422" rx="44" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="10"/>
          <g stroke="#15311B" stroke-width="20" stroke-linecap="round">
            <line x1="184" y1="106" x2="184" y2="335"/><line x1="302" y1="208" x2="302" y2="462"/>
            <line x1="426" y1="224" x2="426" y2="528"/><line x1="184" y1="214" x2="352" y2="214"/>
            <line x1="302" y1="336" x2="486" y2="336"/><line x1="184" y1="452" x2="362" y2="452"/>
          </g>
          <path d="${solD}" fill="none" stroke="url(#gClay)" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="920" stroke-dashoffset="${f(920 * (1 - solve))}" filter="url(#fGlow)"/>
          <circle cx="512" cy="166" r="22" fill="url(#gOrb)" opacity="${f(solve)}"/>
        </g>
      `;
    },

    // 23. BRIDGE: Solid 3D arch bridge with thick pillars & glowing energy orb crossing
    bridge(p, t) {
      const draw = easeInOutCubic(clamp(p / 0.65));
      const pulseX = lerp(82, 558, (t * 0.65) % 1);
      return `
        ${studioPedestal(545, 270, 34)}
        <circle cx="320" cy="315" r="255" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <rect x="64" y="384" width="512" height="32" rx="16" fill="url(#gClay)" stroke="#15311B" stroke-width="5"/>
          <path d="M104 388 Q320 128 536 388" fill="none" stroke="url(#gClay)" stroke-width="18" stroke-dasharray="640" stroke-dashoffset="${f(640 * (1 - draw))}" filter="url(#fGlow)"/>
          <rect x="156" y="196" width="32" height="292" rx="14" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="6"/>
          <rect x="452" y="196" width="32" height="292" rx="14" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="6"/>
          <circle cx="${f(pulseX)}" cy="400" r="20" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="4"/>
        </g>
      `;
    },

    // 24. PUZZLE_JOIN: Two chunky 3D clay puzzle blocks snapping flush
    puzzle_join(p, t) {
      const join = springOut(clamp(p / 0.65)), gap = lerp(86, 0, join);
      const flash = p > 0.55 ? Math.max(0, 1 - (p - 0.55) * 3.5) : 0;
      return `
        ${studioPedestal(558, 255, 34)}
        <circle cx="320" cy="315" r="${f(240 + 45 * flash)}" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <g transform="translate(${f(-gap)},0)">
            <path d="M108 186 L312 186 L312 268 C362 268 362 362 312 362 L312 444 L108 444 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="6"/>
          </g>
          <g transform="translate(${f(gap)},0)">
            <path d="M324 186 L532 186 L532 444 L324 444 L324 362 C374 362 374 268 324 268 Z" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
          </g>
        </g>
      `;
    },

    // 25. DIALOGUE_BUBBLES: Two solid 3D glossy busts + chunky 3D speech capsules
    dialogue_bubbles(p, t) {
      const b1 = springOut(clamp(p * 2.2)), b2 = springOut(clamp((p - 0.22) * 2.2));
      const waveX = lerp(220, 420, (t * 0.75) % 1);
      return `
        ${studioPedestal(562, 265, 34)}
        <circle cx="320" cy="305" r="255" fill="url(#gHalo)"/>
        ${orbitDepth(t, 25, 6, 272)}
        <g filter="url(#fShadow)">
          <circle cx="142" cy="355" r="54" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="7"/>
          <path d="M68 518 C76 442 104 416 142 416 C180 416 208 442 216 518 Z" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="7"/>
          <circle cx="498" cy="355" r="54" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="6"/>
          <path d="M424 518 C432 442 460 416 498 416 C536 416 564 442 572 518 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="5"/>
          <g opacity="${f(b1)}" transform="translate(0,${f((1 - b1) * 24)})">
            <rect x="108" y="124" width="232" height="104" rx="34" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="7"/>
            <rect x="136" y="158" width="168" height="14" rx="7" fill="#EAF3E6"/>
            <rect x="136" y="186" width="118" height="12" rx="6" fill="#7FE35A"/>
          </g>
          <g opacity="${f(b2)}" transform="translate(0,${f((1 - b2) * 24)})">
            <rect x="298" y="198" width="232" height="104" rx="34" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="5"/>
            <rect x="326" y="232" width="168" height="14" rx="7" fill="#07140A" opacity="0.72"/>
            <rect x="326" y="260" width="122" height="12" rx="6" fill="#07140A" opacity="0.48"/>
          </g>
          <circle cx="${f(waveX)}" cy="365" r="14" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="3"/>
        </g>
      `;
    },

    // 26. CROWD_INDIVIDUAL: Solid 3D dark figures with one radiant 3D clay leader rising
    crowd_individual(p, t) {
      const rise = springOut(clamp((p - 0.12) / 0.55));
      let crowd = "";
      for (let row = 0; row < 2; row++) {
        for (let col = 0; col < 5; col++) {
          if (row === 1 && col === 2) continue;
          const x = 112 + col * 104, y = 228 + row * 126;
          crowd += `<circle cx="${x}" cy="${y}" r="28" fill="url(#gDarkOrb)" stroke="#15311B" stroke-width="4"/>
                    <path d="M${x - 36} ${y + 84} C${x - 30} ${y + 40} ${x + 30} ${y + 40} ${x + 36} ${y + 84} Z" fill="url(#gBody)" stroke="#15311B" stroke-width="4"/>`;
        }
      }
      const cy = lerp(355, 305, rise);
      return `
        ${studioPedestal(562, 265, 34)}
        ${crowd}
        <circle cx="320" cy="${f(cy + 20)}" r="${f(185 * rise)}" fill="url(#gHalo)"/>
        <g transform="translate(320,${f(cy)}) scale(${f(1 + 0.28 * rise)}) translate(-320,${f(-cy)})" filter="url(#fShadow)">
          <circle cx="320" cy="${f(cy)}" r="42" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="5"/>
          <path d="M262 ${f(cy + 126)} C270 ${f(cy + 58)} 370 ${f(cy + 58)} 378 ${f(cy + 126)} Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="5"/>
        </g>
      `;
    },

    // 27. MIRROR: Solid 3D arched glass mirror with glossy reflection
    mirror(p, t) {
      const scanY = lerp(128, 498, (p * 1.4) % 1);
      return `
        ${studioPedestal(574, 225, 34)}
        <circle cx="320" cy="315" r="255" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <path d="M174 522 L174 242 C174 142 238 88 320 88 C402 88 466 142 466 242 L466 522 Z" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="16"/>
          <circle cx="320" cy="248" r="56" fill="url(#gOrb)"/>
          <path d="M230 486 C242 372 398 372 410 486 Z" fill="url(#gClay)"/>
          <line x1="188" y1="${f(scanY)}" x2="452" y2="${f(scanY)}" stroke="#EAF3E6" stroke-width="8" filter="url(#fGlow)"/>
        </g>
      `;
    },

    // 28. EYE_VISION: Solid 3D sculpted anatomical eye with glossy iris & catchlight
    eye_vision(p, t) {
      const open = springOut(p * 2.2), pupilR = 42 + 12 * Math.sin(t * 4);
      const topY = lerp(315, 148, open), botY = lerp(315, 482, open);
      return `
        ${studioPedestal(558, 260, 34)}
        <circle cx="320" cy="315" r="260" fill="url(#gHalo)"/>
        ${orbitDepth(t, 28, 6, 272)}
        <g filter="url(#fShadow)">
          <path d="M62 315 Q320 ${f(topY + 14)} 578 315 Q320 ${f(botY + 14)} 62 315 Z" fill="url(#gExtrude)"/>
          <path d="M62 315 Q320 ${f(topY)} 578 315 Q320 ${f(botY)} 62 315 Z" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="14"/>
          <circle cx="320" cy="315" r="${f(106 * open)}" fill="url(#gClay)" stroke="#15311B" stroke-width="8"/>
          <circle cx="320" cy="315" r="${f(pupilR * open)}" fill="url(#gDarkOrb)" stroke="#EAF3E6" stroke-width="5"/>
          <circle cx="352" cy="284" r="${f(18 * open)}" fill="#EAF3E6"/>
          <circle cx="294" cy="336" r="${f(8 * open)}" fill="#EAF3E6" opacity="0.65"/>
        </g>
      `;
    },

    // 29. PHONE_DISTRACTION: Solid 3D smartphone with glossy popping notification tiles
    phone_distraction(p, t) {
      const sc = springOut(p * 2.1);
      const badges = [[140, 185, 0.10], [496, 215, 0.20], [132, 335, 0.32], [504, 372, 0.44]];
      let pings = badges.map(([bx, by, t0], i) => {
        const bp = springOut(clamp((p - t0) / 0.26)), wob = Math.sin(t * 9 + i) * 5;
        return `<g opacity="${f(bp)}" transform="translate(${f(bx)},${f(by + wob)}) scale(${f(bp)})" filter="url(#fShadow)">
          <rect x="-66" y="-30" width="132" height="60" rx="20" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="4"/>
          <circle cx="-36" cy="0" r="14" fill="#07140A"/>
          <rect x="-10" y="-10" width="56" height="9" rx="4" fill="#07140A" opacity="0.75"/>
          <rect x="-10" y="6" width="38" height="8" rx="4" fill="#07140A" opacity="0.5"/>
        </g>`;
      }).join("");
      return `
        ${studioPedestal(574, 225, 34)}
        <circle cx="320" cy="315" r="255" fill="url(#gHalo)"/>
        <g transform="translate(320,315) scale(${f(0.84 + 0.16 * sc)}) translate(-320,-315)" filter="url(#fShadow)">
          <rect x="202" y="96" width="256" height="456" rx="48" fill="url(#gExtrude)"/>
          <rect x="192" y="86" width="256" height="456" rx="48" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="12"/>
          <rect x="276" y="108" width="88" height="14" rx="7" fill="#15311B"/>
          <rect x="220" y="156" width="200" height="84" rx="20" fill="#15311B" stroke="#5EC93B" stroke-width="4"/>
          <rect x="220" y="262" width="200" height="84" rx="20" fill="#15311B" stroke="#5EC93B" stroke-width="4"/>
          <rect x="220" y="368" width="200" height="84" rx="20" fill="#15311B" stroke="#5EC93B" stroke-width="4"/>
        </g>
        ${pings}
      `;
    },

    // 30. MONEY_GROWTH: Chunky 3D extruded bar columns + glossy rising arrow + 3D coins
    money_growth(p, t) {
      const cols = [132, 206, 286, 376];
      let bars = "";
      cols.forEach((h, i) => {
        const s = springOut(clamp((p * 1.5 - i * 0.11) / 0.38));
        const bh = h * s, x = 98 + i * 116, y = 516 - bh;
        bars += `
          <rect x="${x + 12}" y="${f(y + 12)}" width="84" height="${f(bh)}" rx="18" fill="#050805" opacity="0.72"/>
          <rect x="${x}" y="${f(y)}" width="84" height="${f(bh)}" rx="18" fill="url(#gBar3D)" stroke="#EAF3E6" stroke-width="4"/>
          <rect x="${x + 10}" y="${f(y + 10)}" width="64" height="16" rx="8" fill="url(#gSpec)" opacity="0.8"/>
        `;
      });
      const curveU = easeInOutCubic(clamp((p - 0.14) / 0.65));
      const curveD = "M96 420 Q255 376 368 262 T548 104";
      return `
        ${studioPedestal(566, 270, 34)}
        <circle cx="380" cy="240" r="255" fill="url(#gHalo)"/>
        ${orbitDepth(t, 30, 6, 272)}
        <g filter="url(#fShadow)">
          <rect x="72" y="514" width="496" height="18" rx="9" fill="url(#gBody)" stroke="#5EC93B" stroke-width="4"/>
          ${bars}
          <path d="${curveD}" fill="none" stroke="#07140A" stroke-width="22" stroke-linecap="round" stroke-dasharray="600" stroke-dashoffset="${f(600 * (1 - curveU))}" opacity="0.55"/>
          <path d="${curveD}" fill="none" stroke="#EAF3E6" stroke-width="12" stroke-linecap="round" stroke-dasharray="600" stroke-dashoffset="${f(600 * (1 - curveU))}" filter="url(#fGlow)"/>
          <polygon points="562,84 566,144 506,118" fill="#EAF3E6" opacity="${f(curveU)}"/>
        </g>
      `;
    },

    // 31. CALENDAR_STREAK: Chunky 3D glossy app-icon calendar with glowing streak tiles
    calendar_streak(p, t) {
      const litCount = Math.floor(easeInOutCubic(p) * 15);
      let cells = "";
      for (let r = 0; r < 3; r++) {
        for (let c = 0; c < 5; c++) {
          const lit = r * 5 + c <= litCount;
          const x = 132 + c * 78, y = 248 + r * 82;
          cells += `<rect x="${x}" y="${y}" width="64" height="64" rx="18" fill="${lit ? "url(#gClay)" : "#07140A"}" stroke="${lit ? C.white : "#15311B"}" stroke-width="4"/>`;
          if (lit) {
            cells += `<path d="M${x + 17} ${y + 33} L${x + 28} ${y + 44} L${x + 48} ${y + 21}" fill="none" stroke="#050805" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
          }
        }
      }
      return `
        ${studioPedestal(570, 255, 34)}
        <circle cx="320" cy="315" r="260" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <rect x="108" y="138" width="444" height="402" rx="46" fill="url(#gExtrude)"/>
          <rect x="96" y="124" width="448" height="402" rx="46" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="12"/>
          <rect x="96" y="124" width="448" height="92" rx="46" fill="url(#gClay)"/>
          <rect x="190" y="88" width="32" height="72" rx="16" fill="#EAF3E6" stroke="#15311B" stroke-width="5"/>
          <rect x="418" y="88" width="32" height="72" rx="16" fill="#EAF3E6" stroke="#15311B" stroke-width="5"/>
          ${cells}
        </g>
      `;
    },

    // 32. SLEEP_MOON: Solid 3D clay crescent moon + glossy star orbs
    sleep_moon(p, t) {
      const breath = 1 + 0.06 * Math.sin(t * 2.5);
      return `
        ${studioPedestal(558, 240, 34)}
        <circle cx="315" cy="295" r="${f(250 * breath)}" fill="url(#gHalo)"/>
        ${orbitDepth(t * 0.6, 32, 8, 268)}
        <g filter="url(#fShadow)">
          <path d="M376 122 C276 128 198 208 198 312 C198 418 286 502 396 502 C442 502 482 486 512 456 C480 466 446 466 414 454 C330 426 286 334 316 250 C328 212 350 178 380 154 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="6"/>
          <circle cx="468" cy="200" r="18" fill="url(#gOrb)"/>
          <circle cx="512" cy="268" r="12" fill="url(#gOrb)"/>
        </g>
      `;
    },

    // 33. WATER_RIPPLES: Solid 3D glossy liquid drop + sculpted concentric bevelled ripple rings
    water_ripples(p, t) {
      const dropU = clamp(p / 0.30);
      const dropY = lerp(84, 348, dropU * dropU);
      let rings = "";
      for (let i = 3; i >= 0; i--) {
        const ru = ((t * 0.52 + i * 0.25) % 1);
        const rx = 56 + ru * 245, ry = 20 + ru * 86;
        rings += `
          <ellipse cx="320" cy="396" rx="${f(rx)}" ry="${f(ry)}" fill="none" stroke="#0B1A0E" stroke-width="${f(20 * (1 - ru * 0.45))}" opacity="${f(0.85 * (1 - ru * 0.7))}"/>
          <ellipse cx="320" cy="392" rx="${f(rx)}" ry="${f(ry)}" fill="none" stroke="${i % 2 ? C.white : "url(#gClay)"}" stroke-width="${f(12 * (1 - ru * 0.5))}" opacity="${f(0.95 * (1 - ru * 0.75))}" filter="url(#fGlow)"/>
        `;
      }
      return `
        ${studioPedestal(555, 275, 42)}
        <circle cx="320" cy="355" r="255" fill="url(#gHalo)"/>
        ${orbitDepth(t, 33, 6, 272)}
        <ellipse cx="320" cy="396" rx="268" ry="96" fill="url(#gBody)" stroke="#15311B" stroke-width="6"/>
        ${rings}
        <g filter="url(#fShadow)">
          <path d="M320 ${f(dropY - 72)} C368 ${f(dropY - 8)} 386 ${f(dropY + 34)} 386 ${f(dropY + 62)} C386 ${f(dropY + 102)} 356 ${f(dropY + 128)} 320 ${f(dropY + 128)} C284 ${f(dropY + 128)} 254 ${f(dropY + 102)} 254 ${f(dropY + 62)} C254 ${f(dropY + 34)} 272 ${f(dropY - 8)} 320 ${f(dropY - 72)} Z" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="5"/>
          <ellipse cx="296" cy="${f(dropY + 42)}" rx="18" ry="34" transform="rotate(-18 296 ${f(dropY + 42)})" fill="#EAF3E6" opacity="0.72"/>
        </g>
      `;
    },

    // 34. FIRE_SPARK: Multi-layered 3D sculpted glossy flame + rising 3D ember orbs
    fire_spark(p, t) {
      const sway = Math.sin(t * 9) * 16, sc = springOut(p * 2.2);
      return `
        ${studioPedestal(566, 235, 34)}
        <circle cx="320" cy="340" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t * 2.2, 34, 8, 265)}
        <g transform="translate(320,515) scale(${f(0.84 + 0.16 * sc)}) translate(-320,-515)" filter="url(#fShadow)">
          <path d="M320 76 C418 192 486 286 478 396 C472 482 404 532 320 532 C236 532 168 482 162 396 C154 286 222 192 320 76 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="6"/>
          <path d="M320 ${f(188 + sway * 0.4)} C382 272 422 338 416 414 C412 474 372 506 320 506 C268 506 228 474 224 414 C218 338 258 272 320 ${f(188 + sway * 0.4)} Z" fill="#EAF3E6" opacity="0.92"/>
          <ellipse cx="268" cy="356" rx="22" ry="52" transform="rotate(-14 268 356)" fill="url(#gSpec)" opacity="0.65"/>
        </g>
      `;
    },

    // 35. WALL_BREAK: Solid 3D monolith blocks cracking & bursting open with neon beam
    wall_break(p, t) {
      const brk = springOut(clamp((p - 0.24) / 0.5)), sep = 52 * brk;
      return `
        ${studioPedestal(566, 260, 34)}
        <circle cx="320" cy="315" r="${f(165 + 135 * brk)}" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <g transform="translate(${f(-sep)},0) rotate(${f(-9 * brk)} 195 320)">
            <rect x="88" y="128" width="214" height="114" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
            <rect x="88" y="260" width="194" height="114" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
            <rect x="88" y="392" width="218" height="114" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
          </g>
          <g transform="translate(${f(sep)},0) rotate(${f(9 * brk)} 445 320)">
            <rect x="338" y="128" width="214" height="114" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
            <rect x="358" y="260" width="194" height="114" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
            <rect x="334" y="392" width="218" height="114" rx="20" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
          </g>
          <path d="M320 108 L298 224 L344 315 L294 426 L324 526" fill="none" stroke="#EAF3E6" stroke-width="${f(10 + 8 * brk)}" stroke-linecap="round" filter="url(#fBloom)"/>
        </g>
      `;
    },

    // 36. DOOR_OPEN: Solid 3D portal door swinging open with volumetric neon light pouring out
    door_open(p, t) {
      const open = easeInOutCubic(clamp((p - 0.08) / 0.68)), edgeX = lerp(448, 246, open);
      return `
        ${studioPedestal(566, 265, 34)}
        <polygon points="192,516 448,516 575,582 65,582" fill="url(#gBeam)" opacity="${f(0.25 + 0.75 * open)}"/>
        <g filter="url(#fShadow)">
          <rect x="184" y="106" width="272" height="412" rx="24" fill="url(#gClay)" opacity="${f(0.28 + 0.72 * open)}" filter="url(#fBloom)"/>
          <rect x="184" y="106" width="272" height="412" rx="24" fill="none" stroke="url(#gClay)" stroke-width="16"/>
          <polygon points="190,112 ${f(edgeX)},142 ${f(edgeX)},492 190,512" fill="url(#gBody)" stroke="#EAF3E6" stroke-width="8"/>
          <circle cx="${f(lerp(418, 236, open))}" cy="316" r="16" fill="url(#gOrb)"/>
        </g>
      `;
    },

    // 37. CROWN: Heavy sculpted 3D royal crown with faceted peaks & glossy jewel orbs
    crown(p, t) {
      const drop = springOut(p * 2.0), yOff = lerp(-56, 0, drop);
      return `
        ${studioPedestal(554, 255, 34)}
        <circle cx="320" cy="300" r="260" fill="url(#gHalo)"/>
        ${orbitDepth(t, 37, 7, 272)}
        <g transform="translate(0,${f(yOff)})" filter="url(#fShadow)">
          <path d="M114 432 L86 206 L218 304 L320 128 L422 304 L554 206 L526 432 Z" transform="translate(10,16)" fill="url(#gExtrude)"/>
          <path d="M114 432 L86 206 L218 304 L320 128 L422 304 L554 206 L526 432 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="7" stroke-linejoin="round"/>
          <path d="M320 128 L422 304 L554 206 L526 432 L320 432 Z" fill="#07140A" opacity="0.22"/>
          <rect x="112" y="424" width="416" height="62" rx="22" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="9"/>
          <circle cx="320" cy="455" r="18" fill="url(#gOrb)"/>
          <circle cx="222" cy="455" r="13" fill="url(#gOrb)"/>
          <circle cx="418" cy="455" r="13" fill="url(#gOrb)"/>
          <circle cx="320" cy="118" r="22" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="4"/>
          <circle cx="86" cy="198" r="18" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="3"/>
          <circle cx="554" cy="198" r="18" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="3"/>
        </g>
      `;
    },

    // 38. TROPHY: Heavy 3D sculpted championship cup on glossy pedestal
    trophy(p, t) {
      const rise = springOut(p * 2.0);
      return `
        ${studioPedestal(572, 240, 34)}
        <circle cx="320" cy="280" r="260" fill="url(#gHalo)"/>
        ${orbitDepth(t, 38, 8, 272)}
        <g transform="translate(320,330) scale(${f(0.84 + 0.16 * rise)}) translate(-320,-330)" filter="url(#fShadow)">
          <path d="M196 168 C118 168 112 292 214 302" fill="none" stroke="url(#gClay)" stroke-width="22" stroke-linecap="round"/>
          <path d="M444 168 C522 168 528 292 426 302" fill="none" stroke="url(#gClay)" stroke-width="22" stroke-linecap="round"/>
          <path d="M188 128 L452 128 L424 304 C412 372 370 408 320 408 C270 408 228 372 216 304 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="7"/>
          <ellipse cx="268" cy="220" rx="26" ry="72" transform="rotate(-12 268 220)" fill="url(#gSpec)" opacity="0.65"/>
          <rect x="290" y="404" width="60" height="72" fill="url(#gClay)"/>
          <rect x="196" y="472" width="248" height="54" rx="18" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="8"/>
          <polygon points="320,196 338,236 382,242 348,272 356,316 320,294 284,316 292,272 258,242 302,236" fill="#EAF3E6"/>
        </g>
      `;
    },

    // 39. MAP_PIN: Solid 3D perspective map slab + bouncing glossy 3D pin
    map_pin(p, t) {
      // Schematic route only: no invented geographic coordinates or place names.
      const routeU = easeInOutCubic(clamp(p / 0.78));
      const points = [[128,444],[205,390],[270,415],[350,333],[423,359],[492,278]];
      const lengths = points.slice(1).map((q,i)=>Math.hypot(q[0]-points[i][0],q[1]-points[i][1]));
      const total = lengths.reduce((sum,n)=>sum+n,0);
      let remaining = total*routeU, cursor = points[0], traveled = 0;
      for(let i=0;i<lengths.length;i++){
        const u = clamp(remaining/lengths[i]);
        cursor = [lerp(points[i][0],points[i+1][0],u),lerp(points[i][1],points[i+1][1],u)];
        if(remaining<=lengths[i]) break;
        remaining -= lengths[i];
      }
      const route = points.map((q,i)=>(i?"L":"M")+q.join(" ")).join(" ");
      const nodes = points.map(([x,y],i)=>{
        const reached = total*routeU+0.01>=traveled;
        traveled += lengths[i] || 0;
        return `<circle cx="${x}" cy="${y}" r="${i===0||i===points.length-1?12:7}" fill="${reached?C.white:C.surf}" stroke="${reached?C.neon:C.muted}" stroke-width="3"/>`;
      }).join("");
      const pinU = smooth(clamp((p-0.78)/0.18));
      return `
        ${studioPedestal(558,265,34)}
        <circle cx="320" cy="295" r="250" fill="url(#gHalo)"/>
        <g data-schematic-route="1" filter="url(#fShadow)">
          <path d="M70 465 L156 258 L322 225 L493 254 L570 469 L398 508 L234 488 Z" fill="url(#gBody)" stroke="#5EC93B" stroke-width="5"/>
          <path d="M156 258 L234 488 M322 225 L398 508 M493 254 L398 508 M108 374 L537 369" fill="none" stroke="#AEB9AE" stroke-width="2" opacity="0.3"/>
          <path d="${route}" fill="none" stroke="#AEB9AE" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" opacity="0.35"/>
          <path d="${route}" fill="none" stroke="#7FE35A" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${(1-routeU).toFixed(5)}"/>
          ${nodes}
          <circle cx="${f(cursor[0])}" cy="${f(cursor[1])}" r="15" fill="#EAF3E6" stroke="#07140A" stroke-width="4"/>
          <g transform="translate(492,278) scale(${pinU.toFixed(4)})">
            <path d="M0 0 C-30 -42 -46 -67 -46 -94 A46 46 0 0 1 46 -94 C46 -67 30 -42 0 0 Z" fill="url(#gClay)" stroke="#EAF3E6" stroke-width="5"/>
            <circle cx="0" cy="-94" r="18" fill="#07140A"/>
          </g>
        </g>
      `;
    },

    // 40. STORM_TO_SUN: Solid 3D clay cloud parting to reveal glossy radiant 3D sun orb
    storm_to_sun(p, t) {
      const clear = easeInOutCubic(clamp((p - 0.14) / 0.66)), shift = lerp(0, 128, clear);
      let rays = "";
      for (let i = 0; i < 10; i++) {
        const a = i * 36 + t * 14;
        const [x0, y0] = polar(320, 286, 118, a), [x1, y1] = polar(320, 286, 118 + 72 * clear, a);
        rays += `<line x1="${f(x0)}" y1="${f(y0)}" x2="${f(x1)}" y2="${f(y1)}" stroke="url(#gClay)" stroke-width="14" stroke-linecap="round" opacity="${f(clear)}"/>`;
      }
      return `
        ${studioPedestal(562, 255, 34)}
        <circle cx="320" cy="286" r="${f(145 + 135 * clear)}" fill="url(#gHalo)"/>
        ${rays}
        <g filter="url(#fShadow)">
          <circle cx="320" cy="286" r="${f(92 + 16 * clear)}" fill="url(#gOrb)" stroke="#EAF3E6" stroke-width="6" opacity="${f(0.35 + 0.65 * clear)}"/>
          <g transform="translate(${f(-shift)},0)" opacity="${f(1 - 0.48 * clear)}">
            <path d="M144 402 C100 402 78 368 88 330 C96 296 128 278 162 286 C180 240 230 220 276 240 C310 254 328 290 326 328 C356 336 372 368 358 392 C350 402 336 402 320 402 Z" fill="url(#gBody)" stroke="#5EC93B" stroke-width="8"/>
          </g>
        </g>
      `;
    },

    // 41. WEIGHTS_STRENGTH: Heavy 3D glossy barbell plates lifting steadily
    weights_strength(p, t) {
      const lift = lerp(44,-34,easeInOutCubic(p));
      const yaw = 0.32 + 0.42 * Math.sin(p * Math.PI);
      const parts = [
        cylinderMesh(0,236,13,C.soft),
        cylinderMesh(-185,22,80,C.surf),
        cylinderMesh(-140,27,115,C.core),
        cylinderMesh(140,27,115,C.core),
        cylinderMesh(185,22,80,C.surf),
      ];
      return `
        ${studioPedestal(566,265,34)}
        <circle cx="320" cy="${f(315+lift)}" r="250" fill="url(#gHalo)"/>
        <g data-projected-mesh="weights" filter="url(#fShadow)">
          ${projectMesh(parts,yaw,-0.18,315+lift)}
        </g>
      `;
    },

    // 42. STAT_CALLOUT: Massive 3D glossy gauge torus (ONLY with verified script number!)
    stat_callout(p, t, params) {
      const numStr = (params && params.number) ? String(params.number) : "";
      const unitStr = (params && params.unit) ? String(params.unit) : "";
      const sc = springOut(p * 2.1);
      // A quantitative arc is meaningful only for a verified percentage in range.
      const normalized = numStr.replace(/[٠-٩]/g,d=>"٠١٢٣٤٥٦٧٨٩".indexOf(d))
        .replace(/[۰-۹]/g,d=>"۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/٪/g,"%").replace(/٫/g,".");
      const match = /^\s*(\d+(?:[.,]\d+)?)\s*%\s*$/.exec(normalized);
      const value = match ? Number(match[1].replace(",",".")) : NaN;
      const percent = Number.isFinite(value) && value>=0 && value<=100;
      const sweep = percent ? 295*(value/100)*easeInOutCubic(clamp(p/0.72)) : 0;
      return `
        ${studioPedestal(570, 250, 34)}
        <circle cx="320" cy="315" r="265" fill="url(#gHalo)"/>
        ${orbitDepth(t, 42, 6, 274)}
        <g filter="url(#fShadow)">
          <circle cx="328" cy="330" r="232" fill="url(#gExtrude)"/>
          <circle cx="320" cy="315" r="232" fill="url(#gBody)" stroke="#15311B" stroke-width="24"/>
          ${percent && sweep>0.5 ? `<path data-verified-percent="1" d="${arcPath(320,315,224,-145,-145+sweep)}" fill="none" stroke="url(#gClay)" stroke-width="28" stroke-linecap="round" filter="url(#fGlow)"/>` : ""}
          <circle cx="320" cy="315" r="188" fill="url(#gDarkOrb)" stroke="#5EC93B" stroke-width="4" opacity="0.9"/>
          <ellipse cx="268" cy="192" rx="92" ry="28" transform="rotate(-22 268 192)" fill="url(#gSpec)" opacity="0.55"/>
          <g transform="translate(320,315) scale(${f(0.82 + 0.18 * sc)}) translate(-320,-315)">
            <text x="320" y="346" text-anchor="middle" fill="#EAF3E6" font-family="Montserrat,Cairo,sans-serif" font-size="${numStr.length > 4 ? 92 : 128}" font-weight="900">${esc(numStr)}</text>
            ${unitStr ? `<text x="320" y="416" text-anchor="middle" fill="#7FE35A" font-family="Cairo,sans-serif" font-size="38" font-weight="800">${esc(unitStr)}</text>` : ""}
          </g>
        </g>
      `;
    },

    // 43. QUOTE_TYPE: Sculptural 3D glossy quote medallion
    quote_type(p, t) {
      const draw = easeInOutCubic(clamp(p / 0.7));
      return `
        ${studioPedestal(562, 245, 34)}
        <circle cx="320" cy="315" r="255" fill="url(#gHalo)"/>
        <g filter="url(#fShadow)">
          <circle cx="320" cy="315" r="218" fill="url(#gBody)" stroke="url(#gClay)" stroke-width="14"/>
          <path d="${arcPath(320, 315, 218, -55, -55 + 110 * draw)}" fill="none" stroke="#EAF3E6" stroke-width="10" stroke-linecap="round"/>
          <text x="235" y="382" text-anchor="middle" fill="url(#gClay)" font-family="Georgia,serif" font-size="250" font-weight="900">“</text>
          <text x="415" y="452" text-anchor="middle" fill="#EAF3E6" font-family="Georgia,serif" font-size="250" font-weight="900" opacity="0.82">”</text>
        </g>
      `;
    },


    // Narrative scenes: qualitative processes, no fabricated measurements.
    memory_decay(p, t) {
      const u = easeInOutCubic(clamp(p / 0.85));
      const cards = Array.from({length: 6}, (_, i) => {
        const loss = smooth(clamp((u - i * 0.10) / 0.45));
        const x = 95 + (i % 3) * 160, y = 120 + Math.floor(i / 3) * 155;
        return `<g transform="translate(${f(x + loss * (i % 2 ? 48 : -38))},${f(y + loss * 155)}) rotate(${f(loss * (i % 2 ? 18 : -14))},65,48)" opacity="${f(1 - loss * 0.88)}">
          <rect width="130" height="96" rx="15" fill="#EAF3E6"/>
          <path d="M20 28H106 M20 46H84 M20 64H98" stroke="#15311B" stroke-width="7" stroke-linecap="round"/>
        </g>`;
      }).join("");
      return `<g data-narrative-scene="memory_decay">
        <path d="M70 90V550H580" fill="none" stroke="#C9D6C9" stroke-width="3" opacity=".35"/>
        <path d="M90 110 C150 370 280 465 550 495" fill="none" stroke="#7FE35A" stroke-width="9" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${f(1-u)}"/>
        ${cards}
        ${global.RMTabler ? global.RMTabler.render("book", 480, 70, 82, "#EAF3E6") : ""}
        <circle cx="${f(90+460*u)}" cy="${f(110+385*(1-Math.pow(1-u,3)))}" r="12" fill="#EAF3E6"/>
      </g>`;
    },

    active_recall(p, t) {
      const reveal = smooth(clamp((p-.36)/.27));
      const flip = Math.abs(Math.cos(Math.PI * reveal));
      const back = reveal >= .5;
      return `<g data-narrative-scene="active_recall">
        <rect x="110" y="120" width="360" height="330" rx="24" fill="#15311B" transform="rotate(-9 290 285)"/>
        <rect x="165" y="140" width="360" height="330" rx="24" fill="#AEB9AE" transform="rotate(7 345 305)"/>
        <g transform="translate(320,290) scale(${f(Math.max(.015,flip))},1) translate(-320,-290)">
          <rect x="130" y="120" width="380" height="340" rx="28" fill="#EAF3E6" stroke="#7FE35A" stroke-width="5"/>
          ${back ? (global.RMTabler ? global.RMTabler.render("check",205,175,230,"#15311B") : '<path d="M240 290L300 350L410 220" fill="none" stroke="#15311B" stroke-width="24" stroke-linecap="round" stroke-linejoin="round"/>') : '<text x="320" y="356" text-anchor="middle" font-family="Cairo,sans-serif" font-size="164" font-weight="900" fill="#15311B">؟</text>'}
        </g>
        <path d="M120 500H520" stroke="#15311B" stroke-width="8" stroke-linecap="round"/>
        <path d="M520 500H${f(520-400*reveal)}" stroke="#7FE35A" stroke-width="8" stroke-linecap="round"/>
      </g>`;
    },

    spaced_review(p, t) {
      const progress = smooth(clamp(p/.88));
      return `<g data-narrative-scene="spaced_review">
        ${global.RMTabler ? global.RMTabler.render("calendar", 485, 65, 82, "#EAF3E6") : ""}
        <path d="M555 500H85" stroke="#AEB9AE" stroke-width="5" stroke-linecap="round"/>
        ${[535,425,280,95].map((x,i)=>{
          const u=smooth(clamp((progress-i*.19)/.28));
          const y=350-i*64;
          return `<g transform="translate(${x},${y})">
            <path d="M0 45V${500-y}" stroke="#AEB9AE" stroke-width="3" stroke-dasharray="5 8"/>
            <rect x="-49" y="-42" width="98" height="92" rx="14" fill="#EAF3E6" opacity="${f(.35+.65*u)}"/>
            <path d="M-25 0L-6 19L27 -20" stroke="#15311B" stroke-width="9" fill="none" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${f(1-u)}"/>
            <circle cx="0" cy="${500-y}" r="9" fill="${u>.9?'#7FE35A':'#AEB9AE'}"/>
          </g>`;
        }).join("")}
      </g>`;
    },

    // 44. CTA_ARCS: HUGE strong finale using the EXACT official Readers Mix logo silhouette (IoU=0.9720)!
    // Official proportions: dot r = 1.000*U, arc1 r_mid = 2.5214*U, sw1 = 0.9888*U,
    // arc2 r_mid = 4.5430*U, sw2 = 0.9865*U, both 300-deg sweep from 120.15 deg to 59.85 deg, stroke-linecap="butt".
    cta_arcs(p, t) {
      const drawU = easeInOutCubic(clamp(p / 0.42));
      const wordU = springOut(clamp((p - 0.24) / 0.32));
      const btnU = springOut(clamp((p - 0.38) / 0.30));
      const clickU = clamp((p - 0.66) / 0.16);
      const clicked = p >= 0.76;
      // Approach the lower-right edge from the outside, then retreat and fade after clicking.
      const approach = easeInOutCubic(clamp((p - 0.46) / 0.20));
      const retreat = easeInOutCubic(clamp((p - 0.78) / 0.10));
      const curX = lerp(lerp(548, 480, approach), 548, retreat);
      const curY = lerp(lerp(590, 556, approach), 590, retreat);
      const curOpacity = clamp((p - 0.46) / 0.08) * (1 - clamp((p - 0.80) / 0.08));
      const curScale = clickU > 0 && clickU < 1 ? 1 - 0.20 * Math.sin(clickU * Math.PI) : 1;

      // Official logo centered at (320, 214), U = 36 -> outer diameter = 2 * 5.04 * 36 = 363px in 640px viewBox (~488px on 1080p!)
      const lcx = 320, lcy = 214, U = 36.0;
      const rDot = 1.000 * U;
      const r1 = 2.5214 * U, sw1 = 0.9888 * U;
      const r2 = 4.5430 * U, sw2 = 0.9865 * U;

      const u1 = easeInOutCubic(clamp(drawU * 1.35, 0, 1));
      const u2 = easeInOutCubic(clamp((drawU - 0.12) * 1.35, 0, 1));
      const span1 = 299.7 * u1;
      const span2 = 299.7 * u2;

      return `
        ${studioPedestal(592, 275, 36)}
        <circle cx="320" cy="214" r="275" fill="url(#gHalo)"/>
        ${orbitDepth(t, 44, 8, 285)}
        <!-- Official Readers Mix Logo: flat official color; only an outer drop shadow -->
        <g data-official-logo="cta" filter="url(#fLogoShadow)" fill="#62A939" stroke="#62A939">
          <circle cx="${lcx}" cy="${lcy}" r="${f(rDot * Math.max(0.25, drawU))}" stroke="none"/>
          ${span1 > 1 ? `<path d="${arcPathMath(lcx, lcy, r1, 120.15, span1)}" fill="none" stroke-width="${f(sw1)}" stroke-linecap="butt"/>` : ""}
          ${span2 > 1 ? `<path d="${arcPathMath(lcx, lcy, r2, 120.15, span2)}" fill="none" stroke-width="${f(sw2)}" stroke-linecap="butt"/>` : ""}
        </g>
        <!-- Big Wordmark + Bidi-Safe @readersmix -->
        <g opacity="${f(wordU)}" transform="translate(0,${f((1 - wordU) * 18)})">
          <text x="320" y="424" text-anchor="middle" fill="#EAF3E6" font-family="Montserrat,sans-serif" font-size="60" font-weight="900" letter-spacing="4">READERS MIX</text>
          <text x="320" y="468" text-anchor="middle" fill="#7FE35A" font-family="Montserrat,sans-serif" font-size="32" font-weight="800" style="direction:ltr;unicode-bidi:bidi-override">&#x2066;@readersmix&#x2069;</text>
        </g>
        <!-- Chunky 3D Glossy Follow Button -->
        <g opacity="${f(btnU)}" transform="translate(320,536) scale(${f(btnU * (clicked ? 0.95 : 1))}) translate(-320,-536)" filter="url(#fShadow)">
          <rect x="130" y="494" width="380" height="86" rx="43" fill="#07140A" transform="translate(0,8)"/>
          <rect data-cta-button="bg" x="130" y="492" width="380" height="86" rx="43" fill="${clicked ? C.white : "url(#gClay)"}" stroke="#EAF3E6" stroke-width="4"/>
          <rect x="166" y="500" width="308" height="24" rx="12" fill="url(#gSpec)" opacity="0.65"/>
          <text data-cta-button="text" x="320" y="548" text-anchor="middle" fill="#050805" font-family="Cairo,sans-serif" font-size="36" font-weight="900" style="direction:rtl;unicode-bidi:isolate">${clicked ? "تمت المتابعة ✓" : "تابع الآن"}</text>
        </g>
        ${p > 0.46 && p < 0.88 ? `<g data-cta-cursor="1" opacity="${f(curOpacity)}" transform="translate(${f(curX)},${f(curY)}) scale(${f(curScale * 1.18)})" filter="url(#fShadow)">
          <polygon points="0,0 0,44 13,33 24,50 33,44 22,27 38,26" fill="#EAF3E6" stroke="#050805" stroke-width="3.5"/>
        </g>` : ""}
      `;
    },
  };

  function renderMetaphor(id, p, t, params) {
    const fn = R[id] || R.lightbulb;
    return fn(clamp(p, 0, 1), t || 0, params || {});
  }

  global.V4Metaphors = {
    C,
    CATALOG: Object.keys(R),
    sharedDefs,
    renderMetaphor,
    morphPolyline,
    ease: { clamp, lerp, smooth, easeOutExpo, easeInOutCubic, easeOutBack, springOut },
  };
})(window);

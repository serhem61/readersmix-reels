// Paper layers for the existing v4 camera. All motion is sampled at absolute time.
// Upgraded with 5 distinct editorial layouts & brand-token surface polarities
// driven by beat.art_direction (zero repetition across consecutive scenes).
(function (global) {
  "use strict";
  const images = new Map();
  const layers = new WeakMap();
  const clamp = x => Math.max(0, Math.min(1, x));
  const edge = "polygon(0 6%,8% 3%,14% 5%,23% 2%,31% 4%,43% 1%,53% 4%,68% 0,76% 3%,85% 2%,94% 5%,100% 2%,100% 95%,87% 99%,76% 96%,63% 98%,51% 95%,42% 99%,24% 97%,15% 100%,0 96%)";

  const LAYOUT_ANCHORS = {
    hero_center:     (i, n, s) => ({ x: i ? s * 195 : 0,      y: i ? 145 : -24,  rot: i ? s * 11 : s * -3, baseScale: i ? 0.88 : 1.06 }),
    split_diagonal:  (i, n, s) => ({ x: s * (i ? 190 : -110), y: i ? 170 : -65,  rot: s * (i ? 14 : -7),   baseScale: i ? 0.86 : 1.02 }),
    depth_orbit:     (i, n, s) => ({ x: s * (i ? -185 : 35),  y: i ? -120 : 28,  rot: s * (i ? -10 : 4),   baseScale: i ? 0.82 : 1.04 }),
    corner_anchor:   (i, n, s) => ({ x: s * (i ? 165 : -130), y: i ? -115 : 105, rot: s * (i ? 8 : -5),    baseScale: i ? 0.80 : 1.00 }),
    editorial_stack: (i, n, s) => ({ x: s * (i ? 120 : -20),  y: i ? 185 : -45,  rot: s * (i ? 6 : -2),    baseScale: i ? 0.84 : 0.98 }),
  };

  async function preload(pieces) {
    await Promise.all(Object.entries(pieces || {}).map(async ([key, uri]) => {
      if (!/^data:image\/(png|jpeg);base64,/.test(uri)) return;
      const img = new Image();
      img.src = uri;
      try {
        await img.decode();
        const square = key.startsWith("cutouts/") && !key.startsWith("cutouts/editorial/") && img.naturalWidth === img.naturalHeight;
        const large = key.startsWith("cutouts/editorial/") && Math.max(img.naturalWidth, img.naturalHeight) > 512;
        const output = square || large ? await printed(img, large).catch(() => img) : img;
        images.set(key, output);
      } catch { /* Preserve the semantic fallback for unreadable assets. */ }
    }));
  }

  function layer(parent, name) {
    const node = document.createElement("div");
    node.className = "paper-" + name;
    parent.append(node);
    return node;
  }

  // Only streaming workers evict. Offline studio seeks remain synchronous.
  let active = "";
  global.preparePaperFrame = async function(beats, t) {
    const i = beats.findIndex(b => t < b.end);
    const current = beats[i < 0 ? beats.length-1 : i];
    // Keep the outgoing image through the longest v4 transition.
    const previous = i > 0 && t < current.start + .52 ? beats[i-1] : null;
    const keys = new Set([current, previous].flatMap(b => (b?.collage || []).map(p => p.id)));
    if (keys.size) keys.add("photos/brick.png");
    const signature = [...keys].join("|");
    if (signature === active) return;
    for (const [key, img] of images) {
      if (keys.has(key)) continue;
      if (img.src.startsWith("blob:")) URL.revokeObjectURL(img.src);
      images.delete(key);
    }
    for (const slot of document.querySelectorAll(".v4-metaphor-slot")) {
      const state = layers.get(slot);
      if (state && state.beat !== current && state.beat !== previous) layers.delete(slot);
    }
    const needed = [...keys].filter(k => !images.has(k));
    if (needed.length) await preload(await global.loadPaperAssets(needed));
    active = signature;
  };

  // Rasterize the print treatment once, before seeking. Reapplying four
  // alpha masks to each moving cutout dominated frame capture on CPU.
  async function printed(img, photo) {
    const canvas = document.createElement("canvas");
    const ratio = 512 / Math.max(img.naturalWidth, img.naturalHeight);
    canvas.width = photo ? Math.round(img.naturalWidth*ratio) : 544;
    canvas.height = photo ? Math.round(img.naturalHeight*ratio) : 544;
    const ctx = canvas.getContext("2d");
    if (!ctx || !("filter" in ctx)) return img;
    if (photo) {
      ctx.imageSmoothingQuality = "high";
      ctx.filter = "grayscale(1) contrast(1.1)";
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    } else {
      ctx.filter = "grayscale(1) contrast(1.16) drop-shadow(4px 0 #EAF3E6) " +
        "drop-shadow(-4px 0 #EAF3E6) drop-shadow(0 4px #EAF3E6) " +
        "drop-shadow(0 -4px #EAF3E6) drop-shadow(4px 8px 2px #05080588)";
      ctx.drawImage(img, 16, 16, 512, 512);
    }
    const blob = await new Promise(resolve => canvas.toBlob(resolve));
    canvas.width = canvas.height = 0;
    const print = new Image();
    print.src = URL.createObjectURL(blob);
    try { await print.decode(); }
    catch (err) { URL.revokeObjectURL(print.src); throw err; }
    print.className = photo ? "toned" : "printed";
    return print;
  }

  function mount(slot, beat) {
    const root = document.createElement("div");
    root.className = "paper-world";
    const ad = beat.art_direction || {};
    if (ad.polarity) root.dataset.polarity = ad.polarity;
    if (ad.layers) root.dataset.art = ad.style;
    if (ad.layout) root.dataset.layout = ad.layout;
    if (ad.camera_move) root.dataset.camera = ad.camera_move;

    const sun = layer(root, "sun");
    const texture = images.get("photos/brick.png");
    if (texture) sun.append(texture.cloneNode());
    const pieces = beat.collage.map(({id}, i) => {
      const photo = id.startsWith("photos/");
      const card = layer(root, photo ? "print" : "cutout");
      if (photo) card.style.clipPath = edge;
      card.dataset.piece = id;
      const plan = ad.layers?.[i];
      if (plan) {
        card.dataset.mask = plan.mask;
        card.style.width = plan.width + "px";
        if (plan.mask !== "alpha") card.style.clipPath = "";
      }
      const img = images.get(id).cloneNode();
      card.append(img);
      if (i) {
        card.classList.add("paper-detail");
        img.classList.add(photo ? "rotateInDownLeft" : "zoomIn");
      }
      return card;
    });
    const strip = layer(root, "strip");
    strip.style.clipPath = edge;
    slot.replaceChildren(root);
    const state = {root, beat, sun, pieces, strip};
    layers.set(slot, state);
    return state;
  }

  function available(beat) {
    return Boolean(beat.collage?.length && beat.collage.every(p => images.has(p.id)));
  }

  function paint(slot, beat, t) {
    if (!available(beat)) return false;
    let state = layers.get(slot);
    if (state?.beat !== beat || state.root.parentElement !== slot) state = mount(slot, beat);
    const ad = beat.art_direction || {};
    const layoutName = ad.layout && LAYOUT_ANCHORS[ad.layout] ? ad.layout : "split_diagonal";
    const anchorFn = LAYOUT_ANCHORS[layoutName];
    const camMove = ad.camera_move || (beat.collage_motion === "dolly" ? "push_in" : "parallax_drift");
    const depth = typeof ad.parallax_depth === "number" ? ad.parallax_depth : 1.0;

    const dt = t - beat.start;
    const sign = beat.beat_index % 2 ? -1 : 1;
    const p = clamp(dt / beat.dur);
    const drift = Math.sin(2.1 * dt);
    const travel = p * p * (3 - 2 * p);

    const sunX = sign * (55 - 95 * p) * depth;
    const sunY = (layoutName === "corner_anchor" ? 40 : -34) + 22 * p;
    if (ad.layers) state.sun.style.transform = `translate3d(${Math.round(sunX)}px,${Math.round(sunY+40)}px,0)`;
    else
      state.sun.style.transform = `translate(${sunX}px,${sunY}px) rotate(${sign * 9 * p}deg) scale(${0.86 + 0.14 * clamp(dt / 0.36)})`;

    const camZoom = camMove === "push_in" ? 0.09 * travel
                  : camMove === "pull_out" ? -0.07 * travel + 0.07
                  : 0.03 * p;
    const camPan = camMove === "pan_rtl" ? (travel - 0.5) * -58
                 : camMove === "pan_ltr" ? (travel - 0.5) * 58
                 : camMove === "parallax_drift" ? sign * (travel - 0.5) * 44
                 : 0;

    state.pieces.forEach((node, i) => {
      const layer = ad.layers?.[i];
      if (layer) {
        const [[at, from], [end, to]] = layer.keys;
        const u = clamp((t-at)/Math.max(.001,end-at));
        const scale = from+(to-from)*(1-(1-u)**3);
        const x = Math.round(layer.pan
          ? layer.pan[0][1] + (layer.pan[1][1]-layer.pan[0][1])*u
          : layer.x + layer.depth * (travel-.5) * (i ? -58 : 26));
        const y = layer.y + (i ? 48*(1-u) : 0);
        if (i) node.firstElementChild.style.animationDelay = (-340*u) + "ms";
        node.style.opacity = i ? clamp((t-at)/.08) : 1;
        node.style.transform = `translate3d(${x}px,${y}px,0) rotate(${layer.rotation}deg) scale(${scale})`;
        return;
      }
      const a = anchorFn(i, state.pieces.length, sign);
      const since = t - beat.collage[i].at;
      const u = clamp(since / 0.34);
      const pop = 1 + 2.6 * (u - 1) ** 3 + 1.6 * (u - 1) ** 2;
      const layerDepth = (i ? 1.25 : 0.9) * depth;
      const x = a.x + camPan * layerDepth + sign * (i ? -24 : 18) * p;
      const y = a.y + 64 * (1 - pop) + (i ? -12 : 8) * drift;
      const angle = a.rot + sign * (3 * p + drift * 0.9);
      const scale = (0.85 + 0.15 * pop) * a.baseScale + camZoom * (i ? 0.7 : 1.0);
      if (i) node.firstElementChild.style.animationDelay = (-340 * u) + "ms";
      node.style.opacity = i ? clamp(since / 0.08) : 0.78 + 0.22 * u;
      node.style.transform = `translate(${x}px,${y}px) rotate(${angle}deg) scale(${scale})`;
    });
    state.strip.style.transform = `translateX(${sign * (38 - 76 * p)}px) rotate(${sign * (layoutName === "hero_center" ? -2 : -3.5)}deg)`;
    return true;
  }
  // Absolute-time masks cover the incoming illustration; the moving paper edge
  // also crosses editorial/canvas beats where the camera slots are hidden.
  function transition(stage, prev, curr, beat, u) {
    const kind = beat.art_direction?.transition;
    let veil = stage.querySelector(".paper-transition");
    curr.style.clipPath = "";
    if (!kind || kind === "cut" || u >= 1) {
      if (veil) veil.hidden = true;
      return;
    }
    if (!veil) veil = layer(stage, "transition");
    veil.hidden = false;
    veil.dataset.kind = kind;
    const p = u*u*(3-2*u);
    const x = 115-130*p;
    const y = -15+130*p;
    let mask, seam;
    switch (kind) {
      case "iris":
        mask = `circle(${100*p}% at 50% 50%)`;
        seam = `radial-gradient(circle closest-side, transparent ${190*p}%, var(--brand-green) ${190*p}% ${190*p+4}%, var(--brand-chalk) ${190*p+4}% ${190*p+7}%, transparent ${190*p+7}%)`;
        break;
      case "ribbon":
        mask = `polygon(0 0,100% 0,100% ${y-12}%,0 ${y+12}%)`;
        seam = `linear-gradient(166deg, transparent ${y-6}%, var(--brand-chalk) ${y-6}% ${y-5}%, var(--brand-bg-top) ${y-5}% ${y+4}%, var(--brand-green) ${y+4}% ${y+5}%, transparent ${y+5}%)`;
        break;
      case "stamps": {
        const steps = [0,1,2,3,4].map(i => Math.round(100*clamp(p*1.6-i*.15)));
        mask = "polygon(0 0," + steps.map((a,i) => `${a}% ${20*i}%,${a}% ${20*i+20}%`).join(",") + ",0 100%)";
        seam = steps.map((a,i) => `radial-gradient(circle at ${a}% ${i*20+10}%,var(--brand-ink) 0 4%,var(--brand-green) 4% 5%,var(--brand-chalk) 5% 6%,transparent 6%)`).join(",");
        break;
      }
      case "wipe_rtl":
        mask = `inset(0 0 0 ${x}%)`;
        seam = `linear-gradient(to right,transparent ${x-2}%, var(--brand-chalk) ${x-2}% ${x}%,var(--brand-green) ${x}% ${x+3}%,transparent ${x+3}%)`;
        break;
      case "tear": {
        const points = [2,-1,1,-3,0,-1,2,0,3,-1,2];
        const edge = points.map((a,i) => `${10*i}% ${a+y}%`);
        mask = `polygon(0 0, ${edge.join(",")}, 100% 0)`;
        const back = points.map((a,i) => `${10*i}% ${a+y+3+i%2}%`).reverse();
        veil.style.clipPath = `polygon(${edge.concat(back).join(",")})`;
        seam = "var(--brand-chalk)";
        break;
      }
      default: veil.hidden = true; return;
    }
    if (kind !== "tear") veil.style.clipPath = "";
    veil.style.background = seam;
    veil.style.opacity = clamp(Math.min(u,1-u)*5);
    if (prev.style.display !== "none") {
      curr.style.clipPath = mask;
      curr.style.opacity = "1";
      prev.style.opacity = 1-p;
    }
  }

  global.RMCollage = {preload, available, paint, transition};
})(window);

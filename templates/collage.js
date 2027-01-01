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
        images.set(key, img);
      } catch { /* Preserve the semantic fallback for unreadable assets. */ }
    }));
  }

  function layer(parent, name) {
    const node = document.createElement("div");
    node.className = "paper-" + name;
    parent.append(node);
    return node;
  }

  function mount(slot, beat) {
    const root = document.createElement("div");
    root.className = "paper-world";
    const ad = beat.art_direction || {};
    if (ad.polarity) root.dataset.polarity = ad.polarity;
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
      const img = images.get(id).cloneNode();
      card.append(img);
      if (i) {
        card.classList.add("paper-detail");
        img.className = photo ? "rotateInDownLeft" : "zoomIn";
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
    state.sun.style.transform = `translate(${sunX}px,${sunY}px) rotate(${sign * 9 * p}deg) scale(${0.86 + 0.14 * clamp(dt / 0.36)})`;

    const camZoom = camMove === "push_in" ? 0.09 * travel
                  : camMove === "pull_out" ? -0.07 * travel + 0.07
                  : 0.03 * p;
    const camPan = camMove === "pan_rtl" ? (travel - 0.5) * -58
                 : camMove === "pan_ltr" ? (travel - 0.5) * 58
                 : camMove === "parallax_drift" ? sign * (travel - 0.5) * 44
                 : 0;

    state.pieces.forEach((node, i) => {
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
  global.RMCollage = {preload, available, paint};
})(window);

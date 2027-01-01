// Paper layers for the existing v4 camera. All motion is sampled at absolute time.
(function (global) {
  "use strict";
  const images = new Map();
  const layers = new WeakMap();
  const clamp = x => Math.max(0, Math.min(1, x));
  const edge = "polygon(0 6%,8% 3%,14% 5%,23% 2%,31% 4%,43% 1%,53% 4%,68% 0,76% 3%,85% 2%,94% 5%,100% 2%,100% 95%,87% 99%,76% 96%,63% 98%,51% 95%,42% 99%,24% 97%,15% 100%,0 96%)";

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
    if (!photo) print.className = "printed";
    return print;
  }

  function mount(slot, beat) {
    const root = document.createElement("div");
    root.className = "paper-world";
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
    const dt = t - beat.start;
    const sign = beat.beat_index % 2 ? -1 : 1;
    const p = clamp(dt / beat.dur);
    const drift = Math.sin(2.1 * dt);
    const dolly = beat.collage_motion === "dolly";
    const travel = p*p*(3-2*p);
    state.sun.style.transform = `translate(${sign*(55-90*p)}px,${-34+18*p}px) rotate(${sign*8*p}deg) scale(${.88+.12*clamp(dt/.36)})`;
    state.pieces.forEach((node, i) => {
      const since = t - beat.collage[i].at;
      const u = clamp(since / .34);
      const pop = 1 + 2.6*(u-1)**3 + 1.6*(u-1)**2;
      const x = sign * (i ? 182-32*p : (state.pieces.length > 1 ? -65 : 0)+22*p);
      const y = (i ? 130 : -18) + 68*(1-pop) + (i ? -13 : 8)*drift;
      const angle = sign * ((i ? 13 : -6)+3*p+drift);
      // A slower push-in with opposite foreground drift for cinema cues.
      const scale = .85 + .15*pop + (dolly ? .13*travel-.07 : .03*p);
      const pan = dolly ? sign*(travel-.5)*(i ? -64 : 52) : 0;
      // The imported entrance is paused. Negative delay samples its exact frame.
      if (i) node.firstElementChild.style.animationDelay = (-340*u) + "ms";
      node.style.opacity = i ? clamp(since/.08) : .78+.22*u;
      node.style.transform = `translate(${x+pan}px,${y}px) rotate(${angle}deg) scale(${scale})`;
    });
    state.strip.style.transform = `translateX(${sign*(35-70*p)}px) rotate(${sign*-3}deg)`;
    return true;
  }
  global.RMCollage = {preload, available, paint};
})(window);

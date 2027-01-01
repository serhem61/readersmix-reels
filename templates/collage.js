// Paper layers for the existing v4 camera. All motion is sampled at absolute time.
(function (global) {
  "use strict";
  const images = new Map();
  const layers = new WeakMap();
  const clamp = x => Math.max(0, Math.min(1, x));
  const edge = "polygon(0 6%,8% 3%,14% 5%,23% 2%,31% 4%,43% 1%,53% 4%,68% 0,76% 3%,85% 2%,94% 5%,100% 2%,100% 95%,87% 99%,76% 96%,63% 98%,51% 95%,42% 99%,24% 97%,15% 100%,0 96%)";

  // Rasterize the print treatment once, before seeking. Reapplying four
  // alpha masks to a moving 730px cutout dominated frame capture on CPU.
  async function printed(img) {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 544;
    const ctx = canvas.getContext("2d");
    if (!ctx || !("filter" in ctx)) return img;
    ctx.filter = "grayscale(1) contrast(1.16) drop-shadow(4px 0 #EAF3E6) " +
      "drop-shadow(-4px 0 #EAF3E6) drop-shadow(0 4px #EAF3E6) " +
      "drop-shadow(0 -4px #EAF3E6) drop-shadow(4px 8px 2px #05080588)";
    ctx.drawImage(img, 16, 16, 512, 512);
    const print = new Image();
    print.src = canvas.toDataURL();
    await print.decode();
    print.className = "printed";
    return print;
  }

  async function preload(pieces) {
    await Promise.all(Object.entries(pieces || {}).map(async ([key, uri]) => {
      if (!/^data:image\/(png|jpeg);base64,/.test(uri)) return;
      const img = new Image();
      img.src = uri;
      try {
        await img.decode();
        const square = key.startsWith("cutouts/") && img.naturalWidth === img.naturalHeight;
        images.set(key, square ? await printed(img).catch(() => img) : img);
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
      const orbit = beat.collage_motion === "orbit";
      if (orbit ? id === "cutouts/full-moon.png" : i) card.classList.add("paper-detail");
      if (i) {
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

  // Build the film from the timeline, never from the last frame painted by
  // this worker. Only already-decoded assets may appear on the contact sheet.
  const sets = new WeakMap();
  function dress(stage, beats, index, progress, reveal) {
    const beat = beats[index];
    const active = available(beat);
    stage.classList.toggle("paper-shot", active);
    if (!active) {
      delete stage.dataset.paper;
      return;
    }
    let set = sets.get(stage);
    if (set?.beat !== beat) {
      set?.sheet.remove();
      const sheet = layer(stage, "sheet");
      stage.prepend(sheet);
      const style = beat.collage_motion === "dolly" ? "film"
        : ["rays", "film", "ivory", "ink"][index % 4];
      const reels = [];
      if (style === "film") {
        const ids = beats.slice(Math.max(0,index-3),index+1)
          .flatMap(b => b === beat ? b.collage.slice(0,1) : (b.collage || []))
          .map(piece => piece.id).filter(id => images.has(id));
        for (let side = 0; side < 2; side++) {
          const reel = layer(sheet, "reel");
          reels.push(reel);
          for (let j = 0; j < 10; j++) {
            reel.append(images.get(ids[(j+side)%ids.length]).cloneNode());
          }
        }
      }
      const texture = images.get("photos/brick.png");
      if (texture) layer(sheet, "grain").append(texture.cloneNode());
      set = {sheet, reels, beat, style};
      sets.set(stage, set);
    }
    stage.dataset.paper = set.style;
    set.sheet.style.transform = `translateY(${index ? -2100*(1-reveal)**3 : 0}px)`;
    set.reels.forEach((reel,i) => {
      const dir = i ? 1 : -1;
      reel.style.transform = `rotate(${dir*7}deg) translateY(${dir*(progress-.5)*360}px)`;
    });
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
      const orbit = beat.collage_motion === "orbit";
      const moon = node.dataset.piece === "cutouts/full-moon.png";
      // Project an illustrative circular path. No period or scale is implied.
      const phase = travel * Math.PI * 2 + .4;
      const depth = Math.sin(phase);
      const x = sign * (i ? 244-32*p : (state.pieces.length > 1 ? -85 : 0)+22*p);
      const y = (i ? 187 : -12) + 68*(1-pop) + (i ? -13 : 8)*drift;
      const angle = sign * ((i ? 13 : -6)+3*p+drift);
      // A slower push-in with opposite foreground drift for cinema cues.
      const scale = .85 + .15*pop + (dolly ? .13*travel-.07 : .03*p);
      const pan = dolly ? sign*(travel-.5)*(i ? -64 : 52) : 0;
      // The imported entrance is paused. Negative delay samples its exact frame.
      if (i) node.firstElementChild.style.animationDelay = (-340*u) + "ms";
      node.style.opacity = i ? clamp(since/.08) : .78+.22*u;
      if (orbit) {
        node.style.zIndex = moon ? (depth < 0 ? 1 : 3) : 2;
        node.style.transform = moon
          ? `translate(${333*Math.cos(phase)}px,${90*depth}px) scale(${.58+.12*depth})`
          : `rotate(${-14+travel*22}deg) scale(${.80+.06*pop})`;
      } else node.style.transform = `translate(${x+pan}px,${y}px) rotate(${angle}deg) scale(${scale})`;
    });
    state.strip.style.transform = `translateX(${sign*(35-70*p)}px) rotate(${sign*-3}deg)`;
    return true;
  }
  global.RMCollage = {preload, available, paint, dress};
})(window);

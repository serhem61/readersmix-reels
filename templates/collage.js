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
    if (!ctx || !("filter" in ctx)) throw new Error("Print filter unavailable");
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
        const mask = ["photos/camera.png", "photos/retina.jpg", "photos/clock_motion.png",
          "cutouts/cityscape.png"].includes(key);
        images.set(key, img);
        if (square || mask) images.set(key, await printed(mask ? isolate(img, key) : img));
      } catch { /* Preserve the semantic fallback for unreadable assets. */ }
    }));
  }

  function layer(parent, name) {
    const node = document.createElement("div");
    node.className = "paper-" + name;
    parent.append(node);
    return node;
  }

  // A mask on the original CC0 photograph, in its native pixel coordinates.
  function isolate(img, key) {
    const mask = document.createElement("canvas");
    mask.width = mask.height = 512;
    const ctx = mask.getContext("2d");
    if (key === "photos/camera.png") {
      ctx.clip(new Path2D("M0 251 L22 219 49 185 Q66 131 130 124 L155 105 161 106 " +
        "Q188 40 251 85 Q280 110 265 138 L325 140 325 156 318 157 318 167 " +
        "Q348 182 315 226 L301 232 299 313 338 302 338 308 310 320 405 512 " +
        "393 512 299 338 299 483 287 486 286 342 240 512 230 512 280 313 " +
        "289 312 289 281 Q252 337 207 294 L141 382 151 512 0 512 Z " +
        "M243 183 L253 169 250 149 260 151 260 182 277 185 273 202 244 204 Z"), "evenodd");
    } else if (key === "cutouts/cityscape.png") {
      // Drop the square sky so the silhouette can rise out of the book.
      ctx.clip(new Path2D("M32 480 V224 H64 V128 H144 V96 H208 V176 H288 Q304 176 304 192 V256 H448 V304 H480 V480 Z"));
    } else {
      ctx.beginPath();
      ctx.arc(256, 256, 229, 0, 2*Math.PI);
      ctx.clip();
    }
    ctx.drawImage(img, 0, 0, 512, 512);
    return mask;
  }

  // Set dressing uses only preloaded, credited assets. It never changes
  // which spoken word triggers a main piece.
  function scenery(root, beat) {
    const nodes = [];
    for (const id of beat.paper_design?.scenery || []) {
      if (!images.has(id)) continue;
      const cloud = id === "cutouts/cloud.png";
      for (const side of [-1, 1]) {
        const node = layer(root, cloud ? "cloud" : "ridge");
        node.append(images.get(id).cloneNode());
        nodes.push({node, cloud, side});
      }
    }
    if (beat.paper_design?.layout === "echo") {
      for (const side of [-1, 1]) {
        const node = layer(root, "echo");
        node.append(images.get(beat.collage[0].id).cloneNode());
        nodes.push({node, side, echo:true});
      }
    }
    return nodes;
  }

  function poseScenery(nodes, p, dt) {
    for (const {node, cloud, side, echo} of nodes) {
      if (echo) {
        const u = 1 - (1-clamp((dt-.18)/.42))**3;
        node.style.transform = `translate(${side*330*u}px,${158*u+18*Math.sin(dt*4)}px) rotate(${side*(18*u+3*p)}deg)`;
      } else if (cloud) {
        node.style.transform = `translate(${side*(485-90*p)}px,${-157+side*54+11*Math.sin(dt*2)}px) scaleX(${side})`;
      } else {
        node.style.transform = `translate(${side*(317+50*p)}px,360px) scaleX(${side})`;
      }
    }
  }

  function stagePiece(layout, id, p, dt, pop, i, partnerAt) {
    const sway = Math.sin(dt*3);
    if (layout === "flight") {
      const x = 118-238*p, y = -72+35*sway;
      if (id === "cutouts/dove.png") return [x,y, -10+6*sway,.83+.05*p,4];
      if (id === "cutouts/envelope.png") return [x-86,y+246,-9+7*sway,.51,3];
      return [0,190,0,.85,2];
    }
    if (layout === "storybook") {
      if (id === "cutouts/open-book.png") {
        const lower = i ? 1 : clamp((dt-partnerAt+.36)/.42);
        const settle = lower*lower*(3-2*lower);
        return [0,22+194*settle+6*sway,0,1.16,4,settle];
      }
      return [0,-99+232*(1-pop),-3+5*p,.86+.06*p,3];
    }
    if (layout === "photographer") {
      if (id === "photos/camera.png") return [56-32*p,-5,0,1.28+.06*p,4];
      return [250,106+70*(1-pop),7,.68,2];
    }
    if (layout === "echo") return [0,-20,-8+16*p,.89,4];
    if (layout === "lens" && !i) return [-26+44*p,-12,-8+12*p,.98+.07*p,2];
    if (layout === "launch" && !i) return [0,60-120*p,-5+7*p,1.02+.09*p,2];
    return null;
  }

  function mount(slot, beat) {
    const root = document.createElement("div");
    root.className = "paper-world";
    const sun = layer(root, "sun");
    const texture = images.get("photos/brick.png");
    if (texture) sun.append(texture.cloneNode());
    const decor = scenery(root, beat);
    root.dataset.layout = beat.paper_design?.layout || "poster";
    const pieces = beat.collage.map(({id}, i) => {
      const photo = id.startsWith("photos/");
      const framed = photo && !images.get(id).classList.contains("printed");
      const card = layer(root, framed ? "print" : "cutout");
      if (framed) card.style.clipPath = edge;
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
    const state = {root, beat, sun, pieces, strip, decor};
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
      const style = beat.paper_design?.stock || "ink";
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
    poseScenery(state.decor, p, dt);
    const partnerAt = (beat.collage[1]?.at ?? beat.start) - beat.start;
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
      node.style.opacity = i ? clamp(since/.08) : 1;
      const pose = stagePiece(state.root.dataset.layout, node.dataset.piece, p, dt, i ? pop : 1, i, partnerAt);
      if (pose) {
        const [px, py, angle, zoom, depth] = pose;
        node.style.zIndex = depth;
        const settle = pose[5];
        const fold = settle == null ? "" :
          ` perspective(1400px) rotateX(${28+20*settle}deg) scaleY(${.84-.23*settle})`;
        node.style.transform = `translate(${px}px,${py}px) rotate(${angle}deg) scale(${zoom})${fold}`;
      } else if (orbit) {
        node.style.zIndex = moon ? (depth < 0 ? 1 : 3) : 2;
        node.style.transform = moon
          ? `translate(${333*Math.cos(phase)}px,${90*depth}px) scale(${.58+.12*depth})`
          : `rotate(${-14+travel*22}deg) scale(${.80+.06*pop})`;
      } else node.style.transform = `translate(${x+pan}px,${y}px) rotate(${angle}deg) scale(${scale})`;
    });
    state.strip.style.transform = `translateX(${sign*(35-70*p)}px) rotate(${sign*-3}deg)`;
    return true;
  }
  function wipe(prev, curr, u) {
    if (u >= 1) {
      prev.style.clipPath = curr.style.clipPath = "";
      curr.style.removeProperty("--tear");
      return;
    }
    const y = -480 + 1820*u;
    const points = [[-500,75],[0,50],[140,22],[228,31],[338,5],[450,20],
      [566,-12],[690,-4],[740,-27],[980,-40],[1360,-90]];
    const tear = points.map(([x,dy]) => x+"px "+(y+dy)+"px").join(",");
    // The white seam travels with the incoming mask in camera coordinates.
    curr.style.clipPath = `polygon(-500px -500px, ${tear}, 1360px -500px)`;
    const edge = points.map(([x,dy],i) =>
      (x+500)+"px "+(y+dy+485-(i%3)*5)+"px").join(",");
    curr.style.setProperty("--tear", `polygon(0 100%, ${edge}, 100% 100%)`);
    prev.style.clipPath = `polygon(-500px 1400px, ${tear}, 1360px 1400px)`;
  }
  global.RMCollage = {preload, available, paint, dress, wipe};
})(window);

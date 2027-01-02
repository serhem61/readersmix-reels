/* Readers Mix Reels v4 — Continuous World Camera, Continuity Transitions, Kinetic Typography & QC Hooks
 * 100% deterministic from setT(t): safe for multi-worker parallel Playwright capture.
 */
(function (global) {
  "use strict";

  const M = global.V4Metaphors;
  const { clamp, lerp, easeOutExpo, easeInOutCubic, springOut } = M.ease;
  const esc = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  // SVG fragment IDs are document-wide, even in separate inline SVGs.
  // Isolate trusted renderer-generated definitions and their references.
  function scopedSvg(markup, scope) {
    return markup.replace(/\bid="([A-Za-z][\w.-]*)"/g, (_, id) => 'id="' + scope + id + '"')
      .replace(/url\(#([A-Za-z][\w.-]*)\)/g, (_, id) => "url(#" + scope + id + ")")
      .replace(/\b(href|xlink:href)="#([A-Za-z][\w.-]*)"/g, (_, attr, id) =>
        attr + '="#' + scope + id + '"');
  }

  function isLatinToken(tok) {
    return /^[A-Za-z0-9@#%_+./:-]+$/.test(tok) && /[A-Za-z]/.test(tok);
  }

  function formatTokenHtml(tok) {
    const safe = esc(tok);
    return isLatinToken(tok) ? `<span class="bidi-ltr">${safe}</span>` : safe;
  }

  // Match complete normalized words, never fragments of Arabic glyphs.
  function trackingToken(value) {
    return String(value || "").normalize("NFKC").toLowerCase()
      .replace(/[\u064b-\u065f\u0670\u0640]/g, "")
      .replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي")
      .replace(/^[\p{P}\p{S}]+|[\p{P}\p{S}]+$/gu, "");
  }

  function headlineTiming(beat, ttsWords) {
    const headline = String(beat.headline || "").trim().split(/\s+/).filter(Boolean).map(trackingToken);
    if (!headline.length || headline.some((w) => !w)) return null;
    const spoken = [];
    for (const w of ttsWords) {
      if (!w || w.start == null || w.end == null) continue;
      const start = Number(w.start), end = Number(w.end);
      if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start ||
          start < beat.start || start >= beat.end) continue;
      const tokens = String(w.text || w.word || "").trim().split(/\s+/).map(trackingToken).filter(Boolean);
      for (const token of tokens) spoken.push({ token, start, end: Math.min(end, beat.end) });
    }
    spoken.sort((a, b) => a.start - b.start);
    const matches = [];
    for (let i = 0; i <= spoken.length - headline.length; i++) {
      if (headline.every((w, j) => w === spoken[i + j].token)) {
        matches.push(spoken.slice(i, i + headline.length));
      }
    }
    // A repeated phrase is ambiguous; retain deterministic proportional tracking.
    if (matches.length) return matches.length === 1 ? matches[0] : null;
    // Condensed headlines may omit connecting words. Earliest and latest
    // ordered alignments must agree, otherwise do not guess the emphasis.
    const aligned = [];
    let i = 0;
    for (const word of headline) {
      while (i < spoken.length && spoken[i].token !== word) i++;
      if (i === spoken.length) return null;
      aligned.push(spoken[i++]);
    }
    i = spoken.length - 1;
    for (let j = headline.length - 1; j >= 0; j--) {
      while (i >= 0 && spoken[i].token !== headline[j]) i--;
      if (spoken[i--] !== aligned[j]) return null;
    }
    return aligned;
  }

  function wordTimeline(cfg) {
    const tts=cfg._tts || {};
    if (Array.isArray(tts.words) && tts.words.length) return tts.words;
    return Array.isArray(tts.scenes) ? tts.scenes.flatMap(s=>Array.isArray(s.words)?s.words:[]) : [];
  }

  // Prefer the actual speech interval over the previous item's display grace.
  // Search by time on every seek, including reverse playback.
  function spokenIndex(items, t, lead) {
    let nearby = -1;
    for (let i = 0; i < items.length; i++) {
      const start = Number(items[i].start), end = Number(items[i].end);
      if (t >= start && t < end) return i;
      if (nearby < 0 && t >= start - lead && t <= end + 0.08) nearby = i;
    }
    return nearby;
  }

  function buildCaptionsFromConfig(cfg, totalDur) {
    if (Array.isArray(cfg.captions) && cfg.captions.length) {
      return cfg.captions.map((c) => {
        const wList = Array.isArray(c.words) ? c.words : [];
        const derivedText = String(
          c.text || wList.map((w) => (typeof w === "string" ? w : (w.text || w.word || ""))).join(" ")
        ).trim();
        return {
          start: Number(c.start != null ? c.start : (c.t0 != null ? c.t0 : 0)),
          end: Number(c.end != null ? c.end : (c.t1 != null ? c.t1 : 0)),
          text: derivedText,
          words: wList,
        };
      }).filter((c) => c.text && c.end > c.start);
    }
    // Synthesize captions from TTS words or scene narration
    const ttsWords = wordTimeline(cfg);
    if (ttsWords.length) {
      const chunks = [];
      for (let i = 0; i < ttsWords.length; i += 4) {
        const slice = ttsWords.slice(i, i + 4);
        chunks.push({
          start: Number(slice[0].start || 0),
          end: Number(slice[slice.length - 1].end || 0),
          text: slice.map((w) => w.word || w.text || "").join(" ").trim(),
          words: slice,
        });
      }
      return chunks.filter((c) => c.text);
    }
    const beats = (cfg._v4_storyboard && cfg._v4_storyboard.beats) || [];
    return beats.map((b) => ({
      start: Number(b.start || 0),
      end: Number(b.end || totalDur),
      text: String(b.text_span || b.headline || "").trim(),
      words: [],
    })).filter((c) => c.text);
  }

  function buildBeatsFallback(cfg) {
    if (cfg._v4_storyboard && Array.isArray(cfg._v4_storyboard.beats) && cfg._v4_storyboard.beats.length) {
      return cfg._v4_storyboard.beats;
    }
    const scenes = Array.isArray(cfg.scenes) ? cfg.scenes : [];
    let cur = 0;
    return scenes.map((sc, i) => {
      const d = Number(sc.dur || 4.0);
      const t0 = sc.start != null ? Number(sc.start) : cur;
      const t1 = sc.end != null ? Number(sc.end) : t0 + d;
      cur = t1;
      const isCta = sc.type === "cta";
      return {
        id: "b" + i,
        beat_index: i,
        scene_index: i,
        is_cta: isCta,
        start: t0,
        end: t1,
        dur: Math.max(0.5, t1 - t0),
        text_span: String(sc.narr || sc.title || ""),
        headline: String(sc.narr || sc.title || "").trim().split(/\s+/).slice(0, 6).join(" "),
        metaphor: isCta ? "cta_arcs" : (i === 0 ? "brain" : "lightbulb"),
        params: {},
        camera: { move: "push_in", zoom: 1.09, pan_x: 0, pan_y: -10, tilt: 0 },
        transition: i === 0 ? "slam_in" : (isCta ? "draw_on" : "morph"),
        emphasis: [],
        sfx: isCta ? ["morph", "sonic_logo", "click"] : ["whoosh"],
      };
    });
  }

  function buildV4Events(beats, totalDur) {
    const ev = [];
    const add = (k, t, extra = {}) => {
      if (Number.isFinite(t) && t >= 0 && t < totalDur - 0.05)
        ev.push({ k, t: Number(t.toFixed(3)), ...extra });
    };
    add("hit", 0.04);
    beats.forEach((b, i) => {
      const t0 = Number(b.start || 0);
      const d = Math.max(0, Number(b.dur || (b.end - b.start) || 2.5));
      const sfx = Array.isArray(b.sfx) ? b.sfx : [];
      if (b.is_cta || b.metaphor === "cta_arcs") {
        // One signature cue, not three competing cues over the closing voice.
        add("sonic_logo", t0 + Math.min(0.12, d * 0.25));
      } else if (i > 0 && d >= 1.5 && b.transition !== "match_cut" && b.art_direction?.transition !== "match_cut" && sfx.length) {
        // Honour the director's decision to suppress a cue. Never add a
        // second automatic transition sound on top of the chosen effect.
        const tear = b.art_direction?.transition === "tear" && sfx[0] === "whoosh";
        const reveal = Number(b.collage?.[1]?.at);
        const timedPop = sfx[0] === "pop" && reveal > t0 && reveal < t0+d-.08;
        add(tear ? "paper" : sfx[0], timedPop ? reveal : t0 + Math.min(0.14, d * 0.25));
      }
    });
    return ev.sort((a, b) => a.t - b.t);
  }

  function renderParticlesSvg(t, layerSeed, count, speed) {
    let out = "";
    for (let i = 0; i < count; i++) {
      const s = layerSeed * 101 + i * 17;
      const rx = ((Math.sin(s * 12.9898) * 43758.5453) % 1 + 1) % 1;
      const ry = ((Math.sin(s * 78.233) * 43758.5453) % 1 + 1) % 1;
      const x = 60 + rx * 960 + Math.sin(t * 0.5 + i) * 18;
      const y = ((ry * 1920 - t * speed * (0.6 + (i % 4) * 0.25)) % 1920 + 1920) % 1920;
      const r = layerSeed === 2 ? (3.5 + (i % 3) * 2.5) : (1.5 + (i % 3) * 1.1);
      const op = layerSeed === 2
        ? (0.14 + 0.18 * (0.5 + 0.5 * Math.sin(t * 2 + i)))
        : (0.18 + 0.28 * (0.5 + 0.5 * Math.sin(t * 1.6 + i * 1.3)));
      out += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}" fill="${i % 3 === 0 ? "#EAF3E6" : "#7FE35A"}" opacity="${op.toFixed(2)}"/>`;
    }
    return out;
  }

  function renderContinuityRibbon(trans, u, t) {
    if (u <= 0.01 || u >= 0.99) return "";
    const env = Math.sin(u * Math.PI);
    if (trans === "draw_on" || trans === "morph") {
      // Sweeping glowing filament connecting previous visual into the incoming visual
      const yMid = 905 + Math.sin(u * Math.PI * 2 + t) * 42;
      const x0 = lerp(180, 540, easeInOutCubic(u));
      const x1 = lerp(540, 900, easeInOutCubic(u));
      return `
        <path d="M${x0.toFixed(1)} 905 Q540 ${yMid.toFixed(1)} ${x1.toFixed(1)} 905"
              fill="none" stroke="#7FE35A" stroke-width="${(10 * env).toFixed(1)}" stroke-linecap="round" opacity="${(0.75 * env).toFixed(2)}"/>
        <circle cx="${lerp(240, 840, u).toFixed(1)}" cy="${yMid.toFixed(1)}" r="${(12 * env).toFixed(1)}" fill="#EAF3E6" opacity="${(0.85 * env).toFixed(2)}"/>
      `;
    }
    if (trans === "dissolve_glow") {
      return `<ellipse cx="540" cy="905" rx="320" ry="210" fill="#7FE35A" opacity="${(0.055*env).toFixed(3)}"/>`;
    }
    if (trans === "zoom_into") {
      const r = lerp(40, 360, easeOutExpo(u));
      return `<circle cx="540" cy="905" r="${r.toFixed(1)}" fill="none" stroke="#7FE35A" stroke-width="${(6 * env).toFixed(1)}" opacity="${(0.45 * env).toFixed(2)}"/>`;
    }
    return "";
  }

  // Measure real glyph containers before capture. Compact spacing first,
  // then allow wrapping of exceptional long tokens without dropping words.
  // Reset every inline override so random seeks remain deterministic.
  function fitSafeText(el, headline) {
    if (!el) return;
    const maxHeight = headline ? 228 : 110;
    const minFont = headline ? 48 : 30;
    const words = Array.from(el.children);
    el.style.width = "";
    el.style.maxWidth = "";
    for (const word of words) {
      word.style.paddingInline = "";
      word.style.marginInline = "";
      word.style.maxWidth = "";
      word.style.overflowWrap = "";
      word.style.whiteSpace = "";
    }
    let fs = headline ? 88 : 48;
    el.style.fontSize = fs + "px";
    const fits = () => {
      const rect = el.getBoundingClientRect();
      return el.scrollWidth <= el.clientWidth + 2 &&
        rect.width <= (headline ? 936 : 846) + 1 &&
        rect.height <= maxHeight;
    };
    if (fits()) return;
    // Compact word decoration, not the Arabic glyphs.
    el.style.maxWidth = headline ? "936px" : "846px";
    for (const word of words) {
      word.style.paddingInline = headline ? "4px" : "2px";
      word.style.marginInline = "0";
      word.style.maxWidth = "100%";
      word.style.overflowWrap = "anywhere";
      word.style.whiteSpace = "normal";
    }
    while (fs > minFont && !fits()) {
      fs -= 2;
      el.style.fontSize = fs + "px";
    }
  }

  function fitKineticText(el) { fitSafeText(el, true); }
  function fitCaption(el) { fitSafeText(el, false); }

  // Each visual family has an independent staging and motion language.
  // No new narrative claims, text, external assets or random state.
  const VISUAL_FAMILIES = [
    { name: "focus", metaphors: ["brain","neurons","lens_target","lightbulb","eye_vision","mirror","compass"], x: 0, y: -38, scale: 1.02, dx: 0, dy: -22, grow: 0.035, headlineTop: 316 },
    { name: "journey", metaphors: ["road_fork","bridge","maze_solved","map_pin","ladder_stairs","mountain_flag","rocket","door_open"], x: -52, y: 12, scale: 0.94, dx: 90, dy: -48, grow: 0.025, headlineTop: 340 },
    { name: "growth", metaphors: ["seed_tree","money_growth","battery_charge","calendar_streak","weights_strength","trophy","crown"], x: 25, y: 32, scale: 0.95, dx: -20, dy: -85, grow: 0.075, headlineTop: 316 },
    { name: "rhythm", metaphors: ["clock_hourglass","heart_pulse","water_ripples","sleep_moon","storm_to_sun","fire_spark"], x: 0, y: 12, scale: 1.0, dx: 0, dy: 0, grow: 0.045, headlineTop: 356 },
    { name: "contrast", metaphors: ["scale_balance","crowd_individual","dialogue_bubbles","puzzle_join","magnet","chain_break","wall_break","knot_untangle"], x: 48, y: -12, scale: 0.93, dx: -70, dy: 0, grow: 0.0, headlineTop: 328 },
    { name: "editorial", metaphors: ["book_open","gears","vault_lock","shield","phone_distraction","quote_type"], x: -35, y: 48, scale: 0.94, dx: 28, dy: -12, grow: 0.02, headlineTop: 320 },
  ];

  function renderBeat(beat, p, t) {
    const composed = global.RMSceneComposer && !beat.is_cta && beat.metaphor !== "cta_arcs" && beat.metaphor !== "stat_callout"
      ? global.RMSceneComposer.render(beat.composition_id, p, t, beat.composition_cue, beat.art_direction) : "";
    return composed || M.renderMetaphor(beat.metaphor, p, t, beat.params);
  }

  function compositionForBeat(beat, index, progress) {
    const base = baseCompositionForBeat(beat, index, progress);
    if (beat.visual_fit === "compact" && !beat.is_cta &&
        ["memory_decay","active_recall","spaced_review","attention_conflict","recall_comparison","device_security","saving_wallet","historical_records","pendulum_motion","cube_rotation","world_geography"].includes(beat.composition_id || beat.metaphor)) {
      return {...base, scale:base.scale*0.86};
    }
    return base;
  }

  function baseCompositionForBeat(beat, index, progress) {
    if (global.RMCollage.available(beat)) return {name:"editorial", x:0, y:0, scale:1, headlineTop:316};
    if (beat.is_cta || beat.metaphor === "cta_arcs")
      return { name: "cta", x: 0, y: 0, scale: 1, headlineTop: 316 };
    if (beat.metaphor === "stat_callout")
      return { name: "stat", x: 0, y: -10, scale: 1.04, headlineTop: 316 };
    // Narrative layouts are intentionally different from pedestal icons.
    if (beat.composition_id === "attention_conflict")
      return { name:"editorial", x:0, y:-194, scale:0.96, headlineTop:1126 };
    if (beat.composition_id === "recall_comparison")
      return { name:"contrast", x:0, y:15, scale:1.06, headlineTop:316 };
    if (beat.composition_id === "device_security") return {name:"focus",x:0,y:-5,scale:1.03,headlineTop:316};
    if (beat.composition_id === "saving_wallet") return {name:"growth",x:0,y:-30,scale:1.02,headlineTop:350};
    if (beat.composition_id === "historical_records") return {name:"editorial",x:0,y:-20,scale:1.02,headlineTop:316};
    if (beat.composition_id === "pendulum_motion") return {name:"rhythm",x:0,y:-15,scale:1.04,headlineTop:316};
    if (beat.composition_id === "cube_rotation") return {name:"focus",x:0,y:-5,scale:1.04,headlineTop:330};
    if (beat.composition_id === "world_geography") return {name:"editorial",x:0,y:12,scale:1.06,headlineTop:390};
    const narrative = {
      memory_decay: {name:"editorial", x:0, y:12, scale:1.05, headlineTop:316},
      active_recall: {name:"contrast", x:0, y:32, scale:1.08, headlineTop:316},
      spaced_review: {name:"journey", x:-28, y:22, scale:1.04, headlineTop:330},
    }[beat.metaphor];
    if (narrative) return narrative;
    const f = VISUAL_FAMILIES.find((family) => family.metaphors.includes(beat.metaphor)) ||
      VISUAL_FAMILIES[index % VISUAL_FAMILIES.length];
    const u = easeInOutCubic(clamp(progress, 0, 1));
    // Rhythm breathes; growth rises; journey travels across the frame.
    const pulse = f.name === "rhythm" ? Math.sin(progress * Math.PI * 2) * 0.018 : 0;
    return {
      name: f.name,
      x: f.x + f.dx * (u - 0.5),
      y: f.y + f.dy * (u - 0.5),
      scale: f.scale + f.grow * u + pulse + (index === 0 ? 0.025 : 0),
      headlineTop: f.headlineTop,
    };
  }

  // A family-specific light rig is evaluated from timeline time, not CSS
  // animations, so parallel render workers and random seeks agree exactly.
  const LIGHT_RIGS = {
    focus: [540, 860, 420, 480, 0.19],
    journey: [760, 760, 500, 620, 0.17],
    growth: [380, 1040, 460, 570, 0.18],
    rhythm: [540, 940, 500, 400, 0.16],
    contrast: [810, 900, 430, 510, 0.18],
    editorial: [280, 760, 480, 560, 0.15],
    stat: [540, 850, 400, 410, 0.16],
    cta: [540, 920, 420, 460, 0.14],
  };

  function lightRig(composition, p) {
    const [x, y, rx, ry, alpha] = LIGHT_RIGS[composition.name] || LIGHT_RIGS.focus;
    return [x + composition.x * 0.35, y + composition.y * 0.4,
      rx, ry, alpha + Math.sin(Math.PI * p) * 0.025];
  }

  // Secondary scenery is illustrative, never a quantitative chart or new claim.
  // It lives behind the hero and is rebuilt exclusively from setT(t).
  function renderSemanticScenery(family, p) {
    const u = easeInOutCubic(clamp(p, 0, 1));
    const green = "#7FE35A";
    const line = (d, opacity = 0.18) => `<path d="${d}" fill="none" stroke="${green}" stroke-width="2.5" stroke-linecap="round" opacity="${opacity}"/>`;
    const dot = (x, y, r = 5) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${green}" opacity=".35"/>`;
    let art = "";
    switch (family) {
      case "focus":
        art = [290, 370, 450].map(r => `<circle cx="540" cy="920" r="${r - 18 * u}" fill="none" stroke="${green}" stroke-width="2" opacity=".12"/>`).join("");
        art += line("M100 920 H250 M830 920 H980") + dot(100, 920) + dot(980, 920);
        break;
      case "journey":
        art = line("M90 1290 Q350 1230 540 920 T990 580", .25) +
          line("M80 1350 Q350 1290 580 970 T1000 640", .13);
        art += dot(100 + 850 * u, 1290 - 700 * u, 8);
        break;
      case "growth":
        art = line("M110 1270 Q290 1220 410 950 T940 620", .22) +
          line("M90 1300 Q280 1250 400 980 T970 650", .12);
        art += [0, 1, 2].map(i => `<circle cx="${180 + 350 * i}" cy="${1250 - 210 * i - 30 * u}" r="${12 + 6 * u}" fill="none" stroke="${green}" opacity=".25"/>`).join("");
        break;
      case "rhythm":
        art = [0, 1, 2].map(i => `<ellipse cx="540" cy="920" rx="${280 + 75 * i + 25 * u}" ry="${190 + 55 * i + 20 * u}" fill="none" stroke="${green}" opacity=".13" stroke-width="2"/>`).join("");
        break;
      case "contrast":
        art = line("M85 620 H230 V750 M995 620 H850 V750", .23) +
          line("M85 1240 H230 V1110 M995 1240 H850 V1110", .23) +
          line("M540 590 V1290", .10);
        break;
      case "editorial":
        art = line("M105 645 H320 M105 645 V1200 M975 1240 H760 M975 1240 V685", .22) +
          line("M130 1260 H370 M710 610 H950", .14);
        break;
      default:
        return "";
    }
    return `<g data-family="${family}" aria-hidden="true">${art}</g>`;
  }

  function initWorld(cfg) {
    const beats = buildBeatsFallback(cfg);
    const totalDur = Math.max(
      1.0,
      Number(cfg.dur || 0),
      beats.length ? Number(beats[beats.length - 1].end || 0) : 0
    );
    const endT = beats.length ? Number(beats[beats.length - 1].start || Math.max(0, totalDur - 2.5)) : Math.max(0, totalDur - 2.5);
    const captions = buildCaptionsFromConfig(cfg, totalDur);
    const ttsWords = wordTimeline(cfg);
    const headlineTimings = beats.map((beat) => headlineTiming(beat, ttsWords));

    const stage = document.getElementById("v4-stage");
    const plate = document.getElementById("v4-photo");
    const photoNodes = new Map(Array.from(plate.querySelectorAll("img"), el=>[el.dataset.asset,el]));
    let visiblePhoto = null;
    const bgLayer = document.getElementById("v4-bg-layer");
    const fgLayer = document.getElementById("v4-fg-layer");
    const bgParticles = document.getElementById("v4-bg-particles");
    const fgParticles = document.getElementById("v4-fg-particles");
    const cameraEl = document.getElementById("v4-camera");
    const ribbonSvg = document.getElementById("v4-continuity-svg");
    const slotPrev = document.getElementById("v4-slot-prev");
    const slotCurr = document.getElementById("v4-slot-curr");
    const kineticEl = document.getElementById("v4-kinetic-text");
    const kineticWrap = document.getElementById("v4-kinetic-wrap");
    const captionPill = document.getElementById("v4-caption-pill");
    const captionEl = document.getElementById("v4-caption-text");

    const editorial = global.RMEditorial.create(document.getElementById("rm-editorial"));
    let lastHeadlineKey = "";
    let outgoingBeat = null;
    let lastIllustration = "";
    let lastCaptionText = "";
    let lastActiveWord = -1;
    let currentBeatIdx = 0;

    function findBeatIndex(t) {
      for (let i = 0; i < beats.length; i++) {
        if (t < beats[i].end || i === beats.length - 1) return i;
      }
      return Math.max(0, beats.length - 1);
    }

    function computeCamera(beat, p, t) {
      const keys = beat.art_direction?.camera_keys;
      if (keys && global.RMCollage.available(beat)) {
        let i = 1;
        while (i < keys.length - 1 && t > keys[i][0]) i++;
        const a = keys[i-1], b = keys[i];
        const u = easeInOutCubic(clamp((t-a[0]) / Math.max(.001,b[0]-a[0]),0,1));
        return {x:lerp(a[1],b[1],u), y:0, zoom:lerp(a[2],b[2],u), rot:0};
      }
      const cam = beat.camera || {};
      const move = cam.move || "push_in";
      const targetZoom = Number(cam.zoom || 1.10);
      const px = Number(cam.pan_x || 0);
      const py = Number(cam.pan_y || -10);
      const tilt = Number(cam.tilt || 0);
      const u = easeInOutCubic(p);

      // Subtle continuous breathing drift so the stage is NEVER frozen
      const driftX = Math.sin(t * 0.85) * 6;
      const driftY = Math.cos(t * 0.72) * 5;

      let zoom = lerp(1.0, targetZoom, u);
      let x = lerp(-px * 0.4, px * 0.6, u) + driftX;
      let y = lerp(-py * 0.4, py * 0.6, u) + driftY;
      let rot = lerp(-tilt * 0.5, tilt * 0.5, u);

      if (move === "pull_back") {
        zoom = lerp(targetZoom + 0.06, 1.0, u);
      } else if (move === "zoom_into_center") {
        zoom = lerp(0.96, targetZoom + 0.06, easeOutExpo(p));
      } else if (move === "rise_up") {
        y = lerp(22, -22, u) + driftY;
      } else if (move === "settle") {
        zoom = lerp(1.06, 1.0, easeOutExpo(p));
        x = driftX * 0.35;
        y = driftY * 0.35;
        rot = 0;
      }
      return { x, y, zoom, rot };
    }

    function setT(tRaw) {
      const t = clamp(Number(tRaw || 0), 0, totalDur);
      const bi = findBeatIndex(t);
      currentBeatIdx = bi;
      const beat = beats[bi];
      const prevBeat = bi > 0 ? beats[bi - 1] : null;
      const dur = Math.max(0.3, beat.end - beat.start);
      const p = clamp((t - beat.start) / dur, 0, 1);
      const composition = compositionForBeat(beat, bi, p);
      const editorialActive = editorial.render(beat,p);
      stage.dataset.editorial = editorialActive ? "on" : "off";
      stage.dataset.composition = editorialActive ? "editorial:"+beat.scene_design.kind : composition.name;
      stage.classList.toggle("paper-shot", global.RMCollage.available(beat));
      const ad = beat.art_direction || {};
      const cuts = ad.shot_starts || [beat.start];
      const shot = Math.max(0, cuts.filter(at=>at<=t).length-1);
      const progress = clamp((t-cuts[shot])/Math.max(.01,(cuts[shot+1] ?? beat.end)-cuts[shot]),0,1);
      stage.dataset.polarity = ad.polarity || "ink";
      stage.dataset.detail = String(shot%2);
      const selected = (shot%2 && beat.alternate_photo) || beat.photo;
      const photo = photoNodes.get(ad.shot_assets?.[shot] || selected?.id);
      stage.dataset.photo = photo ? "on" : "off";
      plate.hidden = !photo;
      if (photo !== visiblePhoto) {
        if (visiblePhoto) visiblePhoto.style.display = "none";
        visiblePhoto = photo;
      }
      if (photo) {
        const reverse = (bi+shot)%2;
        const pan = (reverse ? 1-progress : progress);
        photo.style.display = "block";
        photo.style.objectPosition = (36+28*pan)+"% 47%";
        const scale = (shot%2 && !beat.alternate_photo ? 1.24 : 1.01)+.085*pan;
        photo.style.transform = "scale("+scale.toFixed(4)+")";
        plate.dataset.scope = selected.scope || "";
        plate.dataset.fit = beat.visual_fit || "";
      }
      const art = global.RMCollage.available(beat) && ad.layers ? ad.style : "";
      stage.dataset.art = art;
      kineticWrap.style.top = (art ? ad.heading.top : composition.headlineTop) + "px";
      // Lower headlines share the vertical band with platform action buttons.
      kineticWrap.style.right = composition.headlineTop >= 1000 ? "128px" : "66px";
      // Editorial alignment is semantic, while keeping the entire line in the
      // existing horizontal and vertical mobile-safe region.
      const align = art ? ad.heading.align : composition.name === "journey" || composition.name === "editorial"
        ? "right" : composition.name === "contrast" ? "left" : "center";
      kineticWrap.style.justifyContent = align === "right" ? "flex-start"
        : align === "left" ? "flex-end" : "center";
      kineticWrap.style.textAlign = align;
      kineticEl.style.textAlign = align;


      // Transition window: first 0.48s of beat (seamless continuity, never a harsh cut/swipe)
      const trans = ad.transition === "match_cut" ? "match_cut" : beat.transition || "morph";
      // A short match cut and a longer reveal have distinct timing.
      const transitionLimit = {match_cut:0.24,slam_in:0.30,morph:0.44,
        draw_on:0.48,zoom_into:0.46,pull_back:0.46,dissolve_glow:0.52};
      const transDur = bi === 0 ? Math.min(0.40,dur*0.5)
        : Math.min(transitionLimit[trans] || 0.44,dur*0.32);
      const tu = ad.transition === "match_cut" ? 1 : clamp((t - beat.start) / Math.max(0.06, transDur), 0, 1);

      // 1. Virtual 2.5D camera + 3-layer parallax
      const targetCam = computeCamera(beat, p, t);
      if (shot%2 && !photo) {
        targetCam.zoom *= 1.10;
        targetCam.x += 28;
      }
      const previousCam = prevBeat ? computeCamera(prevBeat, 1, t) : targetCam;
      const cameraMix = prevBeat ? easeInOutCubic(tu) : 1;
      const cam = {
        x: lerp(previousCam.x, targetCam.x, cameraMix),
        y: lerp(previousCam.y, targetCam.y, cameraMix),
        zoom: lerp(previousCam.zoom, targetCam.zoom, cameraMix),
        rot: lerp(previousCam.rot, targetCam.rot, cameraMix),
      };
      cameraEl.style.transform = `translate3d(${cam.x.toFixed(1)}px, ${cam.y.toFixed(1)}px, 0) scale(${cam.zoom.toFixed(4)}) rotate(${cam.rot.toFixed(2)}deg)`;
      bgLayer.style.transform = `translate3d(${(cam.x * 0.25).toFixed(1)}px, ${(cam.y * 0.25).toFixed(1)}px, 0) scale(${(1 + (cam.zoom - 1) * 0.28).toFixed(4)})`;
      fgLayer.style.transform = `translate3d(${(cam.x * 1.45).toFixed(1)}px, ${(cam.y * 1.45).toFixed(1)}px, 0)`;

      bgParticles.innerHTML = renderParticlesSvg(t, 1, 14, 18);
      fgParticles.innerHTML = renderParticlesSvg(t, 2, 7, 36);

      // 2. Continuity ribbon + outgoing/incoming illustrated metaphors
      const sceneryMix = prevBeat ? easeInOutCubic(tu) : 1;
      const incomingLight = lightRig(composition, p);
      const previousLight = prevBeat
        ? lightRig(compositionForBeat(prevBeat, bi - 1, 1), 1) : incomingLight;
      const [lx, ly, rx, ry, alpha] = incomingLight.map((v, i) =>
        lerp(previousLight[i], v, sceneryMix));
      bgLayer.style.backgroundImage =
        `radial-gradient(ellipse ${rx.toFixed(0)}px ${ry.toFixed(0)}px at ${(lx + 80).toFixed(1)}px ${(ly + 80).toFixed(1)}px, rgba(94, 201, 59, ${alpha.toFixed(3)}) 0%, rgba(21, 49, 27, 0.09) 55%, transparent 100%)`;

      const incomingScenery = renderSemanticScenery(composition.name, p);
      const outgoingScenery = prevBeat && sceneryMix < 0.999
        ? renderSemanticScenery(compositionForBeat(prevBeat, bi - 1, 1).name, 1) : "";
      ribbonSvg.innerHTML =
        (outgoingScenery ? `<g opacity="${(1 - sceneryMix).toFixed(3)}">${outgoingScenery}</g>` : "") +
        (incomingScenery ? `<g opacity="${sceneryMix.toFixed(3)}">${incomingScenery}</g>` : "") +
        (prevBeat ? renderContinuityRibbon(trans, tu, t) : "");

      const crossfade = easeInOutCubic(tu);
      if (prevBeat && tu < 1 && !editorialActive && !prevBeat.scene_design) {
        // The outgoing illustration is frozen at its final pose throughout the blend.
        if (outgoingBeat !== prevBeat) {
          outgoingBeat = prevBeat;
          if (!global.RMCollage.paint(slotPrev, prevBeat, prevBeat.end)) {
            const outSvg = `<svg viewBox="0 0 640 640">${M.sharedDefs()}${renderBeat(prevBeat, 1.0, prevBeat.end)}</svg>`;
            slotPrev.innerHTML = scopedSvg(outSvg, "v4-prev-");
            const steps = prevBeat.art_direction?.["data.map_focus"];
            if (steps) global.RMSceneComposer.focusMap(slotPrev, steps, prevBeat.end);
          }
        }
        slotPrev.style.display = "block";
        let outScale = 1, outOp = 1 - crossfade, outY = 0;
        if (trans === "zoom_into") {
          outScale = lerp(1.0, 1.35, crossfade);
        } else if (trans === "pull_back") {
          outScale = lerp(1.0, 0.82, crossfade);
        } else if (trans === "morph" || trans === "draw_on") {
          outScale = lerp(1.0, 0.88, easeInOutCubic(tu));
        }
        slotPrev.style.opacity = outOp.toFixed(3);
        const previousComposition = compositionForBeat(prevBeat, bi - 1, 1);
        slotPrev.style.transform = `translate3d(${previousComposition.x}px, ${(outY + previousComposition.y).toFixed(1)}px, 0) scale(${(outScale * previousComposition.scale).toFixed(4)})`;
      } else {
        slotPrev.style.display = "none";
        if (outgoingBeat) slotPrev.replaceChildren();
        outgoingBeat = null;
      }

      // Incoming / active metaphor
      if (editorialActive || photo) {
        slotCurr.replaceChildren();
        lastIllustration = "";
      } else if (global.RMCollage.paint(slotCurr, beat, t)) {
        lastIllustration = "";
      } else {
        const currSvg = `<svg viewBox="0 0 640 640">${M.sharedDefs()}${renderBeat(beat, p, t)}</svg>`;
        // A settled composition can contain thousands of map coordinates.
        // Keep its DOM intact while the camera and captions continue to move.
        if (currSvg !== lastIllustration) {
          slotCurr.innerHTML = scopedSvg(currSvg, "v4-curr-");
          lastIllustration = currSvg;
        }
        if (ad["data.map_focus"]) global.RMSceneComposer.focusMap(slotCurr, ad["data.map_focus"], t);
      }
      let inScale = 1, inOp = 1, inY = 0;
      if (bi === 0) {
        const slam = springOut(tu);
        inScale = lerp(0.84, 1.0, slam);
        inOp = clamp(tu * 3.5, 0.72, 1); // Frame 0 always has crisp visible hook!
      } else if (trans === "zoom_into") {
        inScale = lerp(0.72, 1.0, easeOutExpo(tu));
        inOp = smoothStep(0.10, 0.80, tu);
      } else if (trans === "pull_back") {
        inScale = lerp(1.18, 1.0, easeOutExpo(tu));
        inOp = easeInOutCubic(tu);
      } else if (trans === "draw_on" || trans === "morph") {
        inScale = lerp(0.90, 1.0, springOut(tu));
        inOp = smoothStep(0.05, 0.75, tu);
      } else {
        inScale = lerp(0.92, 1.0, springOut(tu));
        inOp = easeInOutCubic(tu);
      }
      // Complementary fades prevent an unintended dark interval or full-opacity
      // double exposure, irrespective of the semantic transition family.
      if (prevBeat) inOp = prevBeat.scene_design ? 1 : crossfade;
      slotCurr.style.opacity = inOp.toFixed(3);
      slotCurr.style.transform = `translate3d(${composition.x}px, ${(inY + composition.y).toFixed(1)}px, 0) scale(${(inScale * composition.scale).toFixed(4)})`;

      global.RMCollage.transition(stage, slotPrev, slotCurr, beat, prevBeat ? tu : 1);

      // 3. Integrated Kinetic Headline with Corner-Dot Tracking Box
      const hWords = String(beat.headline || "").trim().split(/\s+/).filter(Boolean);
      const emphSet = new Set((beat.emphasis || []).map((w) => String(w).trim()));
      const timing = headlineTimings[bi];
      let trackedIdx = hWords.length ? Math.min(hWords.length - 1, Math.floor(p * hWords.length)) : -1;
      if (timing) {
        trackedIdx = timing.findIndex((w) => t >= w.start && t < w.end);
      }
      const hKey = bi + "|" + trackedIdx;
      if (hKey !== lastHeadlineKey) {
        lastHeadlineKey = hKey;
        kineticEl.innerHTML = hWords.map((w, idx) => {
          const cls = ["v4-kword"];
          if (idx === trackedIdx) cls.push("tracked");
          else if (emphSet.has(w)) cls.push("emph");
          return `<span class="${cls.join(" ")}">${formatTokenHtml(w)}</span>`;
        }).join(" ");
        fitKineticText(kineticEl);
      }
      const kOp = bi === 0 ? 1 : clamp(tu * 2.4, 0.25, 1);
      const kY = bi === 0 ? lerp(10, 0, easeOutExpo(tu)) : lerp(18, 0, easeOutExpo(tu));
      kineticEl.style.opacity = kOp.toFixed(3);
      kineticEl.style.transform = `translate3d(0, ${kY.toFixed(1)}px, 0)`;

      // 4. Clean Word-Synced Bottom Captions
      const word = photo && ttsWords[spokenIndex(ttsWords, t, 0)];
      const activeCap = word ? {text:word.text || word.word, words:[word]} :
        photo && ttsWords.length ? null : captions[spokenIndex(captions, t, 0.04)];
      // Do not display a stale caption during genuine gaps in speech.
      if (activeCap && activeCap.text) {
        captionPill.style.visibility = "visible";
        const cWords = activeCap.text.split(/\s+/).filter(Boolean);
        let activeW = -1;
        const hasWordTiming = activeCap.words && activeCap.words.length === cWords.length &&
          activeCap.words.every(w => w && w.start != null && w.end != null &&
            Number.isFinite(Number(w.start)) && Number.isFinite(Number(w.end)) && Number(w.end) > Number(w.start));
        if (hasWordTiming) {
          activeW = spokenIndex(activeCap.words, t, 0.03);
        }
        if (activeW < 0 && !hasWordTiming && cWords.length) {
          const cp = clamp((t - activeCap.start) / Math.max(0.2, activeCap.end - activeCap.start), 0, 0.999);
          activeW = Math.floor(cp * cWords.length);
        }
        // Highlighting changes paint only. Measure once per phrase.
        if (lastCaptionText !== activeCap.text) {
          lastCaptionText = activeCap.text;
          lastActiveWord = -1;
          captionEl.innerHTML = cWords.map(w =>
            `<span class="v4-cword">${formatTokenHtml(w)}</span>`
          ).join(" ");
          fitCaption(captionEl);
        }
        if (activeW !== lastActiveWord) {
          captionEl.children[lastActiveWord]?.classList.remove("active");
          captionEl.children[activeW]?.classList.add("active");
          lastActiveWord = activeW;
        }
      } else {
        captionPill.style.visibility = "hidden";
      }
    }

    function smoothStep(e0, e1, x) {
      const u = clamp((x - e0) / Math.max(1e-5, e1 - e0), 0, 1);
      return u * u * (3 - 2 * u);
    }

    function getLayoutBoxes() {
      const boxes = [];
      const add = (id, el) => {
        if (!el) return;
        const txt = (el.innerText || el.textContent || "").trim();
        if (!txt) return;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return;
        const cs = getComputedStyle(el);
        boxes.push({
          id,
          label: id,
          text: txt,
          x: Math.round(r.left),
          y: Math.round(r.top),
          w: Math.round(r.width),
          h: Math.round(r.height),
          fontSize: parseFloat(cs.fontSize) || 0,
        });
      };
      if (editorial.isActive()) boxes.push(...editorial.boxes());
      else add("headline", kineticEl);
      if (captionPill.style.visibility !== "hidden") add("caption", captionEl);
      return boxes;
    }

    function getStageCoverage() {
      // Combined visual presence of active/transitioning metaphors + kinetic headline + caption pill
      const safeArea = 960 * 1240;
      if (visiblePhoto) {
        const r = visiblePhoto.parentElement.getBoundingClientRect();
        const width = Math.max(0, Math.min(1020,r.right)-Math.max(60,r.left));
        const height = Math.max(0, Math.min(1552,r.bottom)-Math.max(312,r.top));
        return visiblePhoto.naturalWidth ? Number((width*height/safeArea).toFixed(3)) : 0;
      }
      if (editorial.isActive()) {
        const cr=captionPill.style.visibility!=="hidden"?captionPill.getBoundingClientRect():{width:0,height:0};
        return Number(Math.min(1,editorial.coverage()+cr.width*cr.height/safeArea).toFixed(3));
      }
      const mRect = slotCurr.getBoundingClientRect();
      const pRect = slotPrev.style.display !== "none" ? slotPrev.getBoundingClientRect() : { width: 0, height: 0 };
      const heroArea = Math.max(mRect.width * mRect.height, pRect.width * pRect.height);
      const kRect = kineticEl.getBoundingClientRect();
      const cRect = captionPill.style.visibility !== "hidden" ? captionPill.getBoundingClientRect() : { width: 0, height: 0 };
      const visArea = heroArea + (kRect.width * kRect.height) + (cRect.width * cRect.height);
      return Number(clamp(visArea / safeArea, 0, 1).toFixed(3));
    }

    function getTextSafetyBoxes() {
      const boxes = [];
      [
        { kind: "headline", el: kineticEl },
        { kind: "caption", el: captionEl },
      ].forEach(({ kind, el }) => {
        if (!el || (kind === "caption" && captionPill.style.visibility === "hidden")) return;
        const txt = (el.innerText || el.textContent || "").trim();
        if (!txt) return;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) return;
        const clipped = (el.scrollWidth > el.clientWidth + 4) || (r.left < 60) || (r.right > 1020);
        boxes.push({
          kind,
          text: txt.slice(0, 60),
          x: Math.round(r.left),
          y: Math.round(r.top),
          w: Math.round(r.width),
          h: Math.round(r.height),
          clipped,
        });
      });
      if (editorial.isActive()) {
        return {top:312,bottom:1565,boxes:[...editorial.boxes().map(b=>({...b,kind:b.label})),...boxes.filter(b=>b.kind==="caption")]};
      }
      return { top: 312, bottom: 1565, boxes };
    }

    // Initialize at t=0 and publish global hooks
    setT(0);
    global.TIMING = { dur: totalDur, endT };
    global.EVENTS = buildV4Events(beats, totalDur);
    global.setT = setT;
    global.getLayoutBoxes = getLayoutBoxes;
    global.getStageCoverage = getStageCoverage;
    global.getTextSafetyBoxes = getTextSafetyBoxes;
    global.__V4_BEATS__ = beats;
    return { setT, totalDur, endT, beats };
  }

  global.V4World = { initWorld, buildV4Events };
})(window);

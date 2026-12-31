/* Readers Mix — concept motion-graphics layer (default visual language for pro styles).
 * Builds DOM for 11 meaning-driven concepts and animates them deterministically from t.
 * Icons come from window.RMIcons (templates/icons.js, Lucide ISC).
 * All colour lives in pro.html CSS (brand-locked palette); this file only moves pixels.
 */
(function (global) {
  "use strict";

  const CONCEPTS = [
    "hook_collision", "phone_mockup", "counter_flip", "steps_podium", "glass_cards",
    "stamp_wrong", "progress_ring", "checklist", "compare_split", "cta_follow", "icon_glyph",
  ];
  const CONCEPT_SET = new Set(CONCEPTS);

  const I = global.RMIcons || {};

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function eoc(x) { x = clamp01(x); return 1 - Math.pow(1 - x, 3); }
  function eob(x) {
    const c1 = 1.70158, c3 = c1 + 1;
    x = clamp01(x) - 1;
    return 1 + c3 * x * x * x + c1 * x * x;
  }
  function pct(a, b, t) { return clamp01((t - a) / Math.max(0.0001, b - a)); }

  function norm(s) {
    return String(s || "")
      .replace(/[\u0610-\u061A\u064B-\u065F\u0670]/g, "")
      .replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه")
      .replace(/[؟?!.,،؛:«»"'()\-–—]/g, " ").replace(/\s+/g, " ").trim().toLowerCase();
  }

  function icon(name, cls) {
    const body = I[name] || I.sparkles || "";
    return '<svg class="cx-ico' + (cls ? " " + cls : "") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
      'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + "</svg>";
  }

  function firstNumber(text) {
    const m = String(text || "").match(/[0-9\u0660-\u0669]+(?:[.,][0-9]+)?/);
    if (!m) return null;
    const map = "٠١٢٣٤٥٦٧٨٩";
    let s = m[0].replace(/[\u0660-\u0669]/g, (d) => String(map.indexOf(d))).replace(",", ".");
    const v = parseFloat(s);
    return isFinite(v) ? v : null;
  }

  // -------- topic icon resolution (bundled Lucide paths only) --------
  const MOTIF_ICONS = {
    brain: "brain", memory: "brain", book: "book-open", clock: "timer", money: "wallet",
    heart: "heart", chip: "cpu", chart: "trending-up", target: "target", lightbulb: "lightbulb",
    eye: "eye", moon: "moon", sun: "sunrise", key: "key-round", lock: "lock", ladder: "list-ordered",
    mountain: "mountain", path: "route", hourglass: "hourglass", calendar: "calendar",
    pen: "pen-line", speech: "message-circle", people: "users", scale: "scale", flame: "flame",
    leaf: "leaf", globe: "globe", rocket: "rocket", shield: "shield", puzzle: "puzzle",
    headphones: "headphones", microphone: "mic", star: "star", compass: "compass",
    battery: "battery-medium", checklist: "list-checks", steps: "list-ordered",
  };
  const EMOJI_ICONS = [
    [/📚|📖|📕|📗|📘|📙/, "book-open"], [/🧠/, "brain"], [/🗣|💬|🎤|🎙/, "mic"],
    [/✍|📝|📄|🖊|🖋|📔|📓/, "pen-line"], [/⏰|⏱|⌛|⏳/, "timer"], [/🎯/, "target"],
    [/🚀/, "rocket"], [/💡/, "lightbulb"], [/❤|💚|💙|💛/, "heart"], [/🔥/, "flame"],
    [/🌙|🌜|🌛/, "moon"], [/☀|🌅|🌄/, "sunrise"], [/📈|📊|💹/, "trending-up"],
    [/🔒|🔐/, "lock"], [/🔑|🗝/, "key-round"], [/🧩/, "puzzle"], [/🎧|🎵|🎶|🎼/, "headphones"],
    [/🏆|🥇|⭐|🌟/, "star"], [/🧭/, "compass"], [/⚡|✨|💥/, "sparkles"],
    [/📱|💻|🖥/, "smartphone"], [/☕|🍵/, "coffee"], [/📅|🗓|📆/, "calendar"],
    [/🛡/, "shield"], [/⚖/, "scale"], [/👥|🧑|👤/, "users"], [/💰|💵|💸|🪙/, "wallet"],
    [/🏃|🚶|💪|🏋/, "activity"], [/🎓|📚/, "graduation-cap"], [/🔍|🔎/, "search"],
    [/❤️‍🩹|🩺|🫀/, "heart-pulse"], [/🌱|🌿|🍃/, "leaf"], [/⏳|🔄|♻/, "repeat"],
  ];
  const KEYWORD_ICONS = [
    [/قرا|كتاب|كتب|صفح|فصل|مطالع|تلخيص|ملخص/, "book-open"],
    [/ذاكر|دماغ|عقل|نسيان|تنس|حفظ|تذكر|ذهن/, "brain"],
    [/وقت|دقيق|ساع|يوم|أيام|ليلة|صباح|سرع|بطء/, "timer"],
    [/هدف|تركيز|انتباه|تشتت|إنجاز/, "target"],
    [/مال|توفير|مصروف|راتب|استثمار|دخل|ريال|دولار/, "wallet"],
    [/نوم|نائم|النوم|أرق/, "moon"],
    [/عادة|عادات|تكرار|استمرار|روتين|استمر/, "repeat"],
    [/رياض|تمرين|مشي|جري|حركة|لياقة/, "activity"],
    [/هاتف|تطبيق|شاشة|موبايل|جوال|تصفح/, "smartphone"],
    [/أكل|طعام|قهوة|شاي|ماء|غذاء/, "coffee"],
    [/صحة|قلب|نبض|طاقة|توتر/, "heart"],
    [/تعلم|درس|مدرس|جامعة|دراسة|امتحان/, "graduation-cap"],
    [/سفر|رحلة|طريق|مسار/, "route"],
    [/خطة|تخطيط|استراتيج|تنظيم|ترتيب/, "compass"],
    [/علاقة|أصدقاء|ناس|مجتمع|تواصل/, "users"],
    [/حماية|أمان|خطر|حصانة/, "shield"],
    [/تفكير|فكرة|أفكار|إبداع/, "lightbulb"],
    [/نجاح|تميز|إنجاز|فوز/, "star"],
  ];

  function iconFor(sc, plan) {
    const motif = String(sc._motif || "").toLowerCase();
    if (MOTIF_ICONS[motif] && I[MOTIF_ICONS[motif]]) return MOTIF_ICONS[motif];
    const em = String(sc.icon || "");
    if (em) {
      for (const pair of EMOJI_ICONS) if (pair[0].test(em) && I[pair[1]]) return pair[1];
    }
    const text = [sc.badge, sc.title, sc.subtitle, sc.bad_label, sc.good_label, sc.narr].filter(Boolean).join(" ");
    for (const pair of KEYWORD_ICONS) if (pair[0].test(text) && I[pair[1]]) return pair[1];
    if (I[sc.type === "stat" ? "trending-up" : "lightbulb"]) return sc.type === "stat" ? "trending-up" : "lightbulb";
    return "sparkles";
  }

  function secondaryIcons(sc, mainIcon) {
    const text = [sc.badge, sc.title, sc.subtitle, (sc.items || []).join(" "), sc.narr].filter(Boolean).join(" ");
    const out = [];
    for (const pair of KEYWORD_ICONS) {
      if (pair[0].test(text) && pair[1] !== mainIcon && !out.includes(pair[1]) && I[pair[1]]) out.push(pair[1]);
      if (out.length >= 3) break;
    }
    for (const fb of ["sparkles", "zap", "target", "star"]) {
      if (out.length >= 3) break;
      if (fb !== mainIcon && !out.includes(fb)) out.push(fb);
    }
    return out;
  }

  function stepInfo(sc, plan, item) {
    const badge = String(sc.badge || "");
    const m = badge.match(/[0-9\u0660-\u0669]+/);
    let step = plan && plan.concept_meta && plan.concept_meta.step;
    if (step == null && m) step = firstNumber(m[0]);
    if (step == null) step = (item && item.index != null ? item.index : 0) + 1;
    step = Math.max(1, Math.min(4, Math.round(step || 1)));
    return step;
  }

  // -------- shared copy blocks --------
  function highlightWords(plan, sc) {
    const toks = new Set();
    const emph = [];
    if (plan && Array.isArray(plan.emphasis)) plan.emphasis.forEach((x) => emph.push(x));
    if (Array.isArray(sc.highlight)) sc.highlight.forEach((x) => emph.push(x));
    else if (sc.highlight) emph.push(sc.highlight);
    emph.forEach((ph) => String(ph || "").split(/\s+/).forEach((w) => { const n = norm(w); if (n) toks.add(n); }));
    return toks;
  }

  function titleHTML(sc, plan) {
    const title = String(sc.title || "").trim();
    if (!title) return "";
    const toks = highlightWords(plan, sc);
    const words = title.split(/\s+/).filter(Boolean);
    const inner = words.map((w, i) => {
      const hl = toks.has(norm(w));
      return '<span class="cx-w' + (hl ? " hl" : "") + '" data-cxw="' + i + '">' + esc(w) + "</span>";
    }).join(" ");
    const len = title.length;
    const sz = len > 48 ? " len-xs" : (len > 34 ? " len-s" : (len > 20 ? " len-m" : " len-l"));
    return '<div class="cx-title headline' + sz + '" data-qc="title">' + inner + "</div>";
  }
  function badgeHTML(sc) {
    return sc.badge ? '<div class="badge cx-badge" data-qc="badge">' + esc(sc.badge) + "</div>" : "";
  }
  function subHTML(sc, cls) {
    if (!sc.subtitle) return "";
    return '<div class="subtitle cx-sub' + (cls ? " " + cls : "") + '" data-qc="subtitle">' + esc(sc.subtitle) + "</div>";
  }
  function starsHTML(n, cls) {
    let s = "";
    for (let i = 0; i < n; i++) s += '<i class="' + (cls || "cx-spark") + '"></i>';
    return s;
  }
  function focusWords(plan, sc, max) {
    const out = [];
    const push = (v) => { const t = String(v || "").trim(); if (t && !out.includes(t)) out.push(t); };
    if (plan && Array.isArray(plan.emphasis)) plan.emphasis.forEach(push);
    const title = String(sc.title || "").trim();
    if (!out.length) {
      title.split(/\s+/).filter((w) => w.length >= 4).slice(0, max || 3).forEach(push);
    }
    if (sc.badge) push(sc.badge);
    return out.slice(0, max || 3);
  }

  // -------- concept HTML builders --------
  const BUILD = {};

  function copyTop(sc, plan, withBadge) {
    return '<div class="cx-copy cx-copy-top">' +
      (withBadge ? badgeHTML(sc) : "") +
      titleHTML(sc, plan) +
      "</div>";
  }

  BUILD.hook_collision = function (sc, plan, item, m) {
    const claim = sc.subtitle || (plan.emphasis && plan.emphasis[0]) || sc.badge || "الفرق واضح";
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-arena">' +
        '<div class="cx-arena-glow"></div>' +
        '<div class="cx-arena-ring r1" data-cx="ar1"></div>' +
        '<div class="cx-arena-ring r2" data-cx="ar2"></div>' +
        '<div class="cx-clash-tile cx-problem" data-cx="tileA">' +
          '<div class="cx-tile-ico">' + icon("circle-x") + "</div>" +
          '<div class="cx-tile-big">؟</div>' +
          '<div class="cx-tile-tag">' + esc(sc.badge || "المشكلة") + "</div>" +
        "</div>" +
        '<div class="cx-clash-tile cx-solution" data-cx="tileB">' +
          '<div class="cx-tile-ico">' + icon(m.icon) + "</div>" +
          '<div class="cx-tile-tag">' + esc((plan.emphasis && plan.emphasis[0]) || "الحل") + "</div>" +
        "</div>" +
        '<div class="cx-vs" data-cx="vs">VS</div>' +
        '<div class="cx-shock" data-cx="shock"></div>' +
        '<div class="cx-sparks" data-cx="sparks">' + starsHTML(10, "cx-spark") + "</div>" +
        '<div class="cx-claim" data-cx="claim"><span class="cx-claim-ico">' + icon("circle-check") + "</span>" +
          '<span data-qc="subtitle">' + esc(claim) + "</span></div>" +
      "</div>";
  };

  BUILD.phone_mockup = function (sc, plan, item, m) {
    const words = focusWords(plan, sc, 3);
    const chipA = words[0] || sc.badge || "";
    const chipB = words[1] || "";
    const bars = [0.5, 0.85, 0.65, 1.0, 0.45, 0.8, 0.6, 0.95, 0.5, 0.75, 0.9, 0.55];
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-phone-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-phone" data-cx="phone">' +
          '<div class="cx-phone-notch"></div>' +
          '<div class="cx-phone-screen">' +
            '<div class="cx-ph-top"><span class="cx-ph-avatar">' + icon("book-open") + "</span><span>READERS MIX</span><i></i></div>" +
            '<div class="cx-ph-hero">' + icon(m.icon) + "</div>" +
            '<div class="cx-ph-lines"><i data-cx="pline"></i><i data-cx="pline"></i><i data-cx="pline"></i></div>' +
            '<div class="cx-ph-wave">' + bars.map((b) => '<i data-cx="pbar" style="height:' + Math.round(b * 74) + 'px"></i>').join("") + "</div>" +
            '<div class="cx-ph-cta" data-cx="pcta">' + icon("play") + "<span>" + esc(chipA || "ابدأ الآن") + "</span></div>" +
          "</div>" +
        "</div>" +
        (chipA ? '<div class="cx-float-chip c1" data-cx="chip1">' + icon("bell") + "<span>" + esc(chipA) + "</span></div>" : "") +
        (chipB ? '<div class="cx-float-chip c2" data-cx="chip2">' + icon("circle-check") + "<span>" + esc(chipB) + "</span></div>" : "") +
        '<div class="cx-orbit" data-cx="orbit"><i></i><i></i><i></i></div>' +
      "</div>" +
      subHTML(sc);
  };

  BUILD.counter_flip = function (sc, plan, item, m) {
    const words = focusWords(plan, sc, 3);
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-counter-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-counter-ring" data-cx="ring"></div>' +
        '<div class="cx-tickrule" data-cx="rule">' + Array.from({ length: 21 }).map(() => "<i></i>").join("") + "</div>" +
        '<div class="cx-counter" data-cx="counter">' +
          '<span class="cx-num" data-cx="num">0</span>' +
          (m.suffix ? '<span class="cx-suf">' + esc(m.suffix) + "</span>" : "") +
        "</div>" +
        '<div class="cx-counter-tag" data-cx="tag">' + icon(m.icon) + "<span>" + esc(words[0] || sc.badge || "النتيجة") + "</span></div>" +
        '<div class="cx-chip c1" data-cx="chip1">' + icon("trending-up") + "<span>" + esc(words[1] || sc.badge || "") + "</span></div>" +
        '<div class="cx-chip c2" data-cx="chip2">' + icon("zap") + "<span>" + esc(words[2] || (sc.subtitle || "").slice(0, 18)) + "</span></div>" +
      "</div>" +
      subHTML(sc);
  };

  BUILD.steps_podium = function (sc, plan, item, m) {
    const active = m.step;
    let pods = "";
    for (let k = 0; k < 4; k++) {
      pods += '<div class="cx-pod' + (k + 1 === active ? " active" : "") + '" data-cx="pod" data-pod="' + (k + 1) + '">' +
        '<div class="cx-pod-face"><span>' + (k + 1) + "</span></div>" +
        '<div class="cx-pod-base"></div>' +
      "</div>";
    }
    return copyTop(sc, plan, false) +
      '<div class="cx-stage cx-steps-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-step-floor" data-cx="floor"></div>' +
        '<div class="cx-podiums">' + pods + "</div>" +
        '<div class="cx-step-orb" data-cx="orb" style="left:50%">' + icon(m.icon) + "</div>" +
        '<div class="cx-step-chip" data-cx="schip">' + icon("list-ordered") + "<span>" + esc(sc.badge || ("الخطوة " + active)) + "</span></div>" +
      "</div>" +
      subHTML(sc);
  };

  BUILD.glass_cards = function (sc, plan, item, m) {
    const words = focusWords(plan, sc, 3);
    while (words.length < 3) words.push(sc.badge || (sc.subtitle || "").slice(0, 16) || "");
    const icons = [m.icon].concat(secondaryIcons(sc, m.icon));
    const cards = words.map((w, i) => {
      const cls = ["c1", "c2", "c3"][i];
      return '<div class="cx-gcard ' + cls + '" data-gcard="' + i + '" data-cx="gcard">' +
        '<div class="cx-gcard-ico">' + icon(icons[i] || "sparkles") + "</div>" +
        '<div class="cx-gcard-txt">' + esc(String(w || "").slice(0, 22)) + "</div>" +
        '<div class="cx-gcard-shine"></div>' +
      "</div>";
    }).join("");
    const lines = '<svg class="cx-glines" viewBox="0 0 900 440" preserveAspectRatio="none">' +
      '<path data-gline="0" d="M450 116 C 360 132, 232 208, 216 296"/>' +
      '<path data-gline="1" d="M450 116 C 540 132, 668 208, 684 296"/>' +
      '<path data-gline="2" d="M216 296 C 360 348, 540 348, 684 296"/>' +
      "</svg>";
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-cards-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        lines + cards +
        '<div class="cx-card-floor" data-cx="floor"></div>' +
      "</div>" +
      subHTML(sc);
  };

  BUILD.stamp_wrong = function (sc, plan, item, m) {
    const wrong = String(sc.bad || sc.title || sc.badge || "").slice(0, 46);
    const right = String(sc.good || sc.subtitle || sc.badge || "").slice(0, 34);
    const head = sc.title || (sc.bad ? (sc.bad_label || "الطريقة الخاطئة") : "");
    const hsc = head === sc.title ? sc : Object.assign({}, sc, { title: head });
    return copyTop(hsc, plan, true) +
      '<div class="cx-stage cx-stamp-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-paper" data-cx="paper">' +
          '<div class="cx-paper-ico">' + icon(m.icon) + "</div>" +
          '<div class="cx-paper-txt">' + esc(wrong) + "</div>" +
          '<div class="cx-stamp" data-cx="stamp">' +
            '<svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" fill="none" stroke="currentColor" stroke-width="7"/>' +
            '<path d="M38 38 L82 82 M82 38 L38 82" fill="none" stroke="currentColor" stroke-width="9" stroke-linecap="round"/></svg>' +
          "</div>" +
          '<div class="cx-stamp-burst" data-cx="burst">' + starsHTML(8, "cx-spark") + "</div>" +
        "</div>" +
        (right ? '<div class="cx-fix" data-cx="fix"><span class="cx-fix-ico">' + icon("circle-check") + "</span><span>" + esc(right) + "</span></div>" : "") +
        '<div class="cx-shake" data-cx="shake"></div>' +
      "</div>" +
      ((sc.bad || sc.good) && sc.subtitle ? subHTML(sc) : "");
  };

  BUILD.progress_ring = function (sc, plan, item, m) {
    const R = 132, CX = 160, CY = 160, CIRC = (2 * Math.PI * R).toFixed(2);
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-ring-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-ring-wrap" data-cx="ringwrap">' +
          '<svg class="cx-ring-svg" viewBox="0 0 320 320">' +
            '<circle class="cx-ring-track" cx="160" cy="160" r="' + R + '"/>' +
            '<circle class="cx-ring-ticks" cx="160" cy="160" r="152" stroke-dasharray="2 14"/>' +
            '<circle class="cx-ring-glow" cx="160" cy="160" r="' + R + '"/>' +
            '<circle class="cx-ring-arc" data-cx="arc" cx="160" cy="160" r="' + R + '" stroke-dasharray="' + CIRC + '" stroke-dashoffset="' + CIRC + '"/>' +
            '<circle class="cx-ring-dot" data-cx="dot" cx="160" cy="' + (CY - R) + '" r="7"/>' +
          "</svg>" +
          '<div class="cx-ring-center"><span class="cx-ring-num" data-cx="rnum">0</span><span class="cx-ring-suf">' + esc(m.suffix || "%") + "</span></div>" +
        "</div>" +
        '<div class="cx-ring-label" data-cx="rlabel">' + icon(m.icon) + "<span>" + esc((plan.emphasis && plan.emphasis[0]) || sc.badge || "") + "</span></div>" +
        '<div class="cx-chip c1" data-cx="chip1">' + icon("zap") + "<span>" + esc((plan.emphasis && plan.emphasis[1]) || (sc.subtitle || "").slice(0, 20)) + "</span></div>" +
      "</div>" +
      subHTML(sc);
  };

  BUILD.checklist = function (sc, plan, item, m) {
    const items = (Array.isArray(sc.items) ? sc.items : []).slice(0, 4);
    const rows = items.map((it, idx) =>
      '<div class="cx-chk-row" data-chkrow="' + idx + '" data-cx="chkrow">' +
        '<div class="cx-chk-box"><svg viewBox="0 0 24 24"><path data-cx="cpath" d="M5 12.6 L10 17.4 L19 7.2" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>' +
        '<div class="cx-chk-txt" data-qc="chk_' + idx + '">' + esc(it) + "</div>" +
        '<div class="cx-chk-num">0' + (idx + 1) + "</div>" +
      "</div>"
    ).join("");
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-chk-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-chk-progress"><i data-cx="cprog"></i></div>' +
        '<div class="cx-chk-rows">' + rows + "</div>" +
        '<div class="cx-chk-floor" data-cx="floor"></div>' +
      "</div>";
  };

  BUILD.compare_split = function (sc, plan, item, m) {
    const badLabel = sc.bad_label || plan.before_label || "الخطأ الشائع";
    const goodLabel = sc.good_label || plan.after_label || "الطريقة الصحيحة";
    const bad = sc.bad || plan.before_text || plan.before_label || titleOr(sc, "الطريقة الخاطئة");
    const good = sc.good || plan.after_text || plan.after_label || sc.subtitle || titleOr(sc, "الطريقة الصحيحة");
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-cmp-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-cmp-card bad" data-anim="cmp_bad" data-cx="cmpbad">' +
          '<div class="cx-cmp-head"><span class="cx-cmp-ico">' + icon("circle-x") + '</span><span class="cx-cmp-label">' + esc(badLabel) + "</span></div>" +
          '<div class="cx-cmp-text" data-qc="cmp_bad">' + esc(bad) + "</div>" +
          '<div class="cx-cmp-stamp" data-cx="xstamp">' + icon("x") + "</div>" +
          '<div class="cx-cmp-shine"></div>' +
        "</div>" +
        '<div class="cx-cmp-div" data-anim="cmp_vs" data-cx="cmpvs"><span>VS</span></div>' +
        '<div class="cx-cmp-card good" data-anim="cmp_good" data-cx="cmpgood">' +
          '<div class="cx-cmp-head"><span class="cx-cmp-ico">' + icon("circle-check") + '</span><span class="cx-cmp-label">' + esc(goodLabel) + "</span></div>" +
          '<div class="cx-cmp-text" data-qc="cmp_good">' + esc(good) + "</div>" +
          '<div class="cx-cmp-check" data-cx="goodstamp">' + icon("check") + "</div>" +
          '<div class="cx-cmp-shine"></div>' +
        "</div>" +
      "</div>";
  };

  function titleOr(sc, fallback) {
    return String(sc.bad || sc.good || sc.subtitle || (sc.title || "").slice(0, 24) || fallback);
  }

  BUILD.cta_follow = function (sc, plan, item, m) {
    const prompt = String(sc.cta_text || (plan && plan.prompt) || "تابعنا للمزيد").slice(0, 46);
    const chips = focusWords(plan, sc, 3);
    const chipTxt = sc.subtitle || chips[0] || "محتوى أسبوعي";
    return copyTop(sc, plan, false) +
      '<div class="cx-stage cx-follow-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-profile" data-cx="profile">' +
          '<div class="cx-pf-glow" data-cx="pfglow"></div>' +
          '<div class="cx-pf-top">' +
            '<div class="cx-avatar"><img src="../lib/readersmix-logo.svg" alt="Readers Mix"></div>' +
            '<div class="cx-pf-id"><div class="cx-cta-brand" data-qc="cta_brand">READERS MIX</div><div class="cx-cta-handle">@readersmix</div></div>' +
            '<div class="cx-pf-badge">' + icon("badge-check") + "</div>" +
          "</div>" +
          '<div class="cx-pf-bio">' + icon(m.icon) + "<span>" + esc(chipTxt.slice(0, 34)) + "</span></div>" +
          '<div class="cx-follow-row">' +
            '<div class="cx-follow-btn" data-cx="btn" data-qc="cta_btn">' +
              '<span class="cx-follow-a" data-cx="flA">متابعة</span>' +
              '<span class="cx-follow-b" data-cx="flB">' + icon("check") + "<span>تتابع</span></span>" +
            "</div>" +
            '<div class="cx-bell-btn" data-cx="bell">' + icon("bell") + "</div>" +
          "</div>" +
          '<div class="cx-click-ring r1" data-cx="click1"></div>' +
          '<div class="cx-click-ring r2" data-cx="click2"></div>' +
          '<div class="cx-heart h1" data-cx="heart1">' + icon("heart") + "</div>" +
          '<div class="cx-heart h2" data-cx="heart2">' + icon("bookmark") + "</div>" +
          '<div class="cx-cursor" data-cx="cursor">' +
            '<svg viewBox="0 0 24 24"><path d="M5 3 L19 12 L12.2 13.4 L9.5 20 Z" fill="currentColor" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>' +
          "</div>" +
        "</div>" +
        '<div class="cx-cta-prompt" data-cx="prompt" data-qc="cta_prompt">' + icon("message-circle") + "<span>" + esc(prompt) + "</span></div>" +
      "</div>";
  };

  BUILD.icon_glyph = function (sc, plan, item, m) {
    const sats = secondaryIcons(sc, m.icon).slice(0, 3);
    const word = (plan.emphasis && plan.emphasis[0]) || sc.badge || "";
    return copyTop(sc, plan, true) +
      '<div class="cx-stage cx-glyph-stage">' +
        '<div class="cx-halo" data-cx="halo"></div>' +
        '<div class="cx-orbit-wrap" data-cx="orbits">' +
          '<svg viewBox="0 0 460 460">' +
            '<circle class="cx-orbit-ring r1" cx="230" cy="230" r="150"/>' +
            '<circle class="cx-orbit-ring r2" cx="230" cy="230" r="194"/>' +
            '<circle class="cx-orbit-ring r3" cx="230" cy="230" r="224"/>' +
          "</svg>" +
          '<div class="cx-sat s1">' + icon(sats[0] || "sparkles") + "</div>" +
          '<div class="cx-sat s2">' + icon(sats[1] || "zap") + "</div>" +
          '<div class="cx-sat s3">' + icon(sats[2] || "star") + "</div>" +
        "</div>" +
        '<div class="cx-glyph-tile" data-cx="tile">' +
          '<div class="cx-glyph-shine" data-cx="shine"></div>' +
          icon(m.icon, "cx-glyph-ico") +
        "</div>" +
        '<div class="cx-glyph-chip" data-cx="gchip">' + icon("sparkles") + "<span>" + esc(word) + "</span></div>" +
      "</div>" +
      subHTML(sc);
  };

  // -------- build entry --------
  function build(heroEl, sc, plan, item, concept) {
    const c = CONCEPT_SET.has(concept) ? concept : "icon_glyph";
    const m = { icon: iconFor(sc, plan), suffix: "", value: null, step: 1, pct: 0.7 };
    const textAll = [sc.title, sc.badge, sc.subtitle, sc.narr].filter(Boolean).join(" ");

    if (c === "counter_flip" || c === "progress_ring") {
      let v = sc.value != null && isFinite(Number(sc.value)) ? Number(sc.value) : firstNumber(textAll);
      if (v == null) v = c === "counter_flip" ? 3 : 70;
      m.value = v;
      let suff = String(sc.suffix || "").trim();
      if (!suff && /%/.test(textAll)) suff = "%";
      m.suffix = suff;
      if (c === "progress_ring") {
        if (sc.ring_pct != null && isFinite(Number(sc.ring_pct))) m.pct = clamp01(Number(sc.ring_pct));
        else if (v <= 100 && /%/.test(suff)) m.pct = v / 100;
        else m.pct = clamp01(v > 10 ? v / (Math.pow(10, Math.ceil(Math.log10(Math.max(10, v))))) : v);
        if (m.pct <= 0.02) m.pct = 0.7;
      }
    }
    if (c === "steps_podium") m.step = stepInfo(sc, plan, item);
    if (c === "checklist" && (!Array.isArray(sc.items) || !sc.items.length) && sc.title) {
      sc = Object.assign({}, sc, { items: [sc.title] });
    }
    if (c === "checklist" && !Array.isArray(sc.items)) sc = Object.assign({}, sc, { items: [sc.badge || "ابدأ"] });

    const html = '<div class="se-wrap cx-wrap cx-' + c + '" data-concept="' + c + '" data-cx="root">' +
      BUILD[c](sc, plan || {}, item || { index: 0 }, m) + "</div>";
    heroEl.innerHTML = html;

    const root = heroEl.querySelector(".cx-wrap");
    const st = {
      concept: c, meta: m, root: root, el: {},
      titleWords: Array.from(heroEl.querySelectorAll(".cx-w")),
      lastCount: null, pulseAt: -9,
      q: (sel) => Array.from(heroEl.querySelectorAll(sel)),
    };
    root.querySelectorAll("[data-cx]").forEach((n) => {
      const k = n.getAttribute("data-cx");
      if (k && k !== "root") {
        if (st.el[k]) { if (!Array.isArray(st.el[k])) st.el[k] = [st.el[k]]; st.el[k].push(n); }
        else st.el[k] = n;
      }
    });
    return st;
  }


  function one(st, k) {
    const v = st.el[k];
    if (!v) return null;
    return Array.isArray(v) ? v[0] : v;
  }
  function many(st, k) {
    const v = st.el[k];
    if (!v) return [];
    return Array.isArray(v) ? v : [v];
  }
  function setXY(el, x, y, op) {
    if (!el) return;
    el.style.transform = "translate3d(" + (x || 0).toFixed(1) + "px," + (y || 0).toFixed(1) + "px,0)";
    if (op != null) el.style.opacity = clamp01(op).toFixed(3);
  }
  function pulseAt(beats, t) {
    let p = 0;
    if (!Array.isArray(beats)) return 0;
    for (let i = 0; i < beats.length; i++) {
      const dt = t - Number(beats[i] || 0);
      if (dt >= 0 && dt < 0.5) p = Math.max(p, Math.exp(-dt * 7));
    }
    return p;
  }

  function tick(st, sc, plan, item, localT, speakLocal, speakSpan) {
    if (!st || !st.root) return;
    plan = plan || {};
    sc = sc || {};
    const c = st.concept, m = st.meta;
    const dur = (item && item.dur) || 3.4;
    const spk = Math.max(0.6, speakSpan || 3.2);

    // -------- shared title / badge / subtitle motion --------
    st.titleWords.forEach((el, i) => {
      const t0 = 0.02 + i * 0.052;
      const raw = pct(t0, t0 + 0.28, localT);
      const b = eob(raw);
      el.style.opacity = (i === 0 ? 1 : clamp01(raw / 0.45)).toFixed(3);
      el.style.transform = "translateY(" + ((1 - b) * 44).toFixed(1) + "px) scale(" + (0.86 + 0.14 * b).toFixed(3) + ")";
    });
    const badgeEl = st.root.querySelector(".cx-badge");
    if (badgeEl) {
      const a = eob(pct(-0.04, 0.22, localT));
      badgeEl.style.opacity = clamp01((localT + 0.08) / 0.14).toFixed(3);
      badgeEl.style.transform = "translateY(" + ((1 - a) * 16).toFixed(1) + "px)";
    }
    st.root.querySelectorAll(".cx-sub").forEach((el) => {
      const a = eoc(pct(0.44, 0.76, localT));
      el.style.opacity = a.toFixed(3);
      el.style.transform = "translateY(" + ((1 - a) * 14).toFixed(1) + "px)";
    });

    if (c === "hook_collision") {
      const CL = 0.44;
      const chase = eoc(pct(0.02, CL, localT));
      const after = eoc(pct(CL, CL + 0.46, localT));
      const settle = eoc(pct(CL, CL + 0.9, localT));
      const tileA = one(st, "tileA"), tileB = one(st, "tileB");
      const ax = 336 - 150 * chase - 14 * settle;
      const bx = -336 + 150 * chase + 14 * settle;
      const rot = (1 - chase) * 9 - after * 5 + Math.sin(localT * 1.7) * 1.2;
      const dt = localT - CL;
      const recoil = dt >= 0 && dt < 0.5 ? Math.sin(dt * 34) * 15 * Math.exp(-dt * 7) : 0;
      if (tileA) {
        tileA.style.opacity = clamp01(pct(0, 0.12, localT)).toFixed(3);
        tileA.style.transform = "translate3d(" + (ax + recoil).toFixed(1) + "px," + (Math.sin(localT * 2.1) * 5 + (1 - chase) * -14).toFixed(1) + "px,0) rotate(" + rot.toFixed(2) + "deg) scale(" + (0.86 + 0.14 * eob(pct(0, 0.3, localT))).toFixed(3) + ")";
      }
      if (tileB) {
        tileB.style.opacity = clamp01(pct(0.04, 0.16, localT)).toFixed(3);
        tileB.style.transform = "translate3d(" + (bx - recoil).toFixed(1) + "px," + (Math.sin(localT * 2.1 + 1.5) * 5 + (1 - chase) * 14).toFixed(1) + "px,0) rotate(" + (-rot).toFixed(2) + "deg) scale(" + (0.86 + 0.14 * eob(pct(0.04, 0.34, localT))).toFixed(3) + ")";
      }
      const shock = one(st, "shock");
      if (shock) {
        if (dt >= -0.02 && dt < 0.5) {
          const q = pct(0, 0.5, dt);
          shock.style.opacity = ((1 - q) * 0.95).toFixed(3);
          shock.style.transform = "translate(-50%,-50%) scale(" + (0.18 + 2.9 * eoc(q)).toFixed(3) + ")";
        } else shock.style.opacity = "0";
      }
      const sparks = many(st, "sparks").length ? many(st, "sparks")[0].children : [];
      for (let i = 0; i < sparks.length; i++) {
        const sp = sparks[i];
        if (dt >= 0 && dt < 0.55) {
          const q = eoc(pct(0, 0.5, dt));
          const ang = (i / Math.max(1, sparks.length)) * Math.PI * 2 + 0.25;
          const dist = 58 + q * (128 + (i % 3) * 26);
          sp.style.opacity = ((1 - pct(0.08, 0.55, dt)) * 0.95).toFixed(3);
          sp.style.transform = "translate3d(" + (Math.cos(ang) * dist).toFixed(1) + "px," + (Math.sin(ang) * dist * 0.72).toFixed(1) + "px,0) scale(" + (0.5 + 0.9 * (1 - q)).toFixed(3) + ")";
        } else sp.style.opacity = "0";
      }
      const vs = one(st, "vs");
      if (vs) {
        const vp = eob(pct(CL - 0.06, CL + 0.12, localT));
        vs.style.opacity = (clamp01(pct(0.08, 0.3, localT)) * (1 - pct(CL + 0.3, CL + 0.7, localT) * 0.75)).toFixed(3);
        vs.style.transform = "translate(-50%,-50%) scale(" + (0.3 + 0.7 * vp + 0.05 * Math.sin(localT * 6) * after).toFixed(3) + ") rotate(" + ((1 - chase) * -14 + Math.sin(localT * 3.1) * 2).toFixed(1) + "deg)";
      }
      const claim = one(st, "claim");
      if (claim) {
        const cp = pct(CL + 0.24, CL + 0.56, localT);
        const cb = eob(cp);
        claim.style.opacity = clamp01(cp * 1.4).toFixed(3);
        claim.style.transform = "translateY(" + ((1 - cb) * 30).toFixed(1) + "px) scale(" + (0.82 + 0.18 * cb + 0.015 * Math.sin(localT * 4) * pct(CL + 0.5, CL + 0.8, localT)).toFixed(3) + ")";
      }
      const stage = st.root.querySelector(".cx-stage");
      if (stage) {
        if (dt >= 0 && dt < 0.5) {
          const amp = 15 * Math.exp(-dt * 9);
          stage.style.transform = "translate3d(" + (Math.sin(dt * 82) * amp).toFixed(1) + "px," + (Math.cos(dt * 67) * amp * 0.55).toFixed(1) + "px,0)";
        } else stage.style.transform = "translate3d(0,0,0)";
      }
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.55 + 0.25 * Math.sin(localT * 2.4) + (dt >= 0 && dt < 0.5 ? 0.5 * Math.exp(-dt * 6) : 0)).toFixed(3);
    }

    else if (c === "phone_mockup") {
      const p0 = eoc(pct(0, 0.58, localT));
      const phone = one(st, "phone");
      if (phone) {
        const rotY = (1 - p0) * 30 - 8 * eoc(pct(0.05, 0.7, localT)) + Math.sin(localT * 1.4) * 2.5;
        const rotX = 4 + Math.sin(localT * 1.1) * 1.5;
        const y = (1 - eob(pct(0, 0.5, localT))) * 150 + Math.sin(localT * 1.9) * 8;
        phone.style.opacity = clamp01(localT / 0.12).toFixed(3);
        phone.style.transform = "perspective(900px) translate3d(0," + y.toFixed(1) + "px,0) rotateY(" + rotY.toFixed(2) + "deg) rotateX(" + rotX.toFixed(2) + "deg) scale(" + (0.8 + 0.2 * eob(pct(0, 0.48, localT))).toFixed(3) + ")";
      }
      const lines = st.root.querySelectorAll(".cx-ph-lines i");
      const widths = [0.86, 0.62, 0.78];
      lines.forEach((ln, i) => { ln.style.width = (widths[i] * 100 * eoc(pct(0.25 + i * 0.1, 0.62 + i * 0.1, localT))).toFixed(1) + "%"; });
      const amp = (speakLocal > -0.15 && speakLocal < spk + 0.35) ? 1 : 0.5;
      st.root.querySelectorAll("[data-cx=pbar]").forEach((bar, i) => {
        const h = 0.3 + 0.7 * (0.5 + 0.5 * Math.sin(localT * 7.2 + i * 0.95)) * amp;
        bar.style.transform = "scaleY(" + h.toFixed(3) + ")";
      });
      const pcta = one(st, "pcta");
      if (pcta) pcta.style.transform = "scale(" + (1 + 0.035 * Math.sin(localT * 5.2)).toFixed(3) + ")";
      [["chip1", 0.5, 13, 12], ["chip2", 0.82, -15, 70]].forEach((cfg) => {
        const el = one(st, cfg[0]);
        if (!el) return;
        const q = eob(pct(cfg[1], cfg[1] + 0.32, localT));
        el.style.opacity = clamp01((localT - cfg[1]) / 0.14).toFixed(3);
        el.style.transform = "translate3d(" + ((1 - q) * cfg[2] * 3).toFixed(1) + "px," + ((1 - q) * 26 + Math.sin(localT * 2.3 + cfg[1] * 4) * 6).toFixed(1) + "px,0) rotate(" + ((1 - q) * cfg[2] + Math.sin(localT * 1.6 + cfg[1]) * 2).toFixed(2) + "deg) scale(" + (0.8 + 0.2 * q).toFixed(3) + ")";
      });
      const orbit = one(st, "orbit");
      if (orbit) {
        const dots = orbit.children;
        for (let i = 0; i < dots.length; i++) {
          const a = (localT * 55 + i * 120 + 30) * Math.PI / 180;
          const rx = 258, ry = 214;
          dots[i].style.transform = "translate3d(" + (Math.cos(a) * rx).toFixed(1) + "px," + (Math.sin(a) * ry).toFixed(1) + "px,0) scale(" + (0.8 + 0.3 * Math.sin(localT * 3 + i)).toFixed(3) + ")";
          dots[i].style.opacity = (0.45 + 0.35 * Math.sin(localT * 2.4 + i * 2)).toFixed(3);
        }
      }
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.6 + 0.25 * Math.sin(localT * 2.2)).toFixed(3);
    }

    else if (c === "counter_flip") {
      const target = Number(m.value != null ? m.value : 3);
      const isInt = Math.abs(target - Math.round(target)) < 0.001;
      const cp = eoc(pct(0.10, 0.96, localT));
      const cur = target * cp;
      const str = isInt ? String(Math.round(cur)) : cur.toFixed(1);
      const num = one(st, "num");
      if (num) {
        if (num.textContent !== str) {
          num.textContent = str;
          st.lastCount = localT;
          num.__prev = str;
        }
        const dt = localT - (st.lastCount == null ? -9 : st.lastCount);
        const bump = dt >= 0 ? Math.exp(-dt * 16) : 0;
        const finished = localT > 0.96 ? Math.exp(-(localT - 0.96) * 6) : 0;
        num.style.transform = "scale(" + (1 + 0.085 * bump + 0.05 * finished).toFixed(3) + ")";
        num.style.opacity = clamp01((localT - 0.02) / 0.16).toFixed(3);
      }
      const counter = one(st, "counter");
      if (counter) {
        const ce = eob(pct(0.02, 0.38, localT));
        counter.style.transform = "translateY(" + ((1 - ce) * 40).toFixed(1) + "px) scale(" + (0.78 + 0.22 * ce).toFixed(3) + ")";
      }
      const ring = one(st, "ring");
      if (ring) {
        ring.style.opacity = (0.55 + 0.25 * Math.sin(localT * 2.6)).toFixed(3);
        ring.style.transform = "translate(-50%,-50%) rotate(" + (localT * 38).toFixed(1) + "deg) scale(" + (0.92 + 0.1 * cp + 0.04 * Math.sin(localT * 3)).toFixed(3) + ")";
      }
      const rule = one(st, "rule");
      if (rule) {
        rule.style.opacity = (0.5 * eoc(pct(0.1, 0.4, localT))).toFixed(3);
        rule.style.transform = "translateX(" + (70 - cp * 140).toFixed(1) + "px)";
      }
      [["tag", 0.26, 0], ["chip1", 0.98, 14], ["chip2", 1.12, -12]].forEach((cfg) => {
        const el = one(st, cfg[0]);
        if (!el) return;
        const q = eob(pct(cfg[1], cfg[1] + 0.3, localT));
        el.style.opacity = clamp01((localT - cfg[1]) / 0.14).toFixed(3);
        el.style.transform = "translateY(" + ((1 - q) * 22 + Math.sin(localT * 2.1 + cfg[1] * 3) * 4).toFixed(1) + "px) rotate(" + ((1 - q) * cfg[2] + (el.classList.contains("cx-chip") ? (cfg[0] === "chip1" ? -5 : 5) : 0)).toFixed(2) + "deg) scale(" + (0.82 + 0.18 * q).toFixed(3) + ")";
      });
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.55 + 0.28 * cp + 0.06 * Math.sin(localT * 3)).toFixed(3);
    }

    else if (c === "steps_podium") {
      const active = Math.max(1, Math.min(4, m.step || 1));
      const heights = [112, 176, 250, 326];
      const pods = many(st, "pod");
      pods.forEach((pod, i) => {
        const k = i + 1;
        const delay = 0.04 + i * 0.075;
        const q = eob(pct(delay, delay + 0.42, localT));
        const isA = k === active;
        const y = (1 - q) * 74;
        const baseScale = isA ? (1 + 0.035 * Math.sin(localT * 4.5) * pct(0.4, 0.8, localT)) : 0.96;
        pod.style.opacity = clamp01((localT - delay) / 0.12).toFixed(3);
        pod.style.transform = "translateY(" + y.toFixed(1) + "px) scale(" + (baseScale * (0.88 + 0.12 * q)).toFixed(3) + ")";
      });
      const orb = one(st, "orb");
      if (orb) {
        const h = heights[active - 1];
        const delay = 0.12 + (active - 1) * 0.075;
        const q = eob(pct(delay, delay + 0.46, localT));
        const floatY = Math.sin(localT * 2.4) * 7;
        orb.style.left = (171 + 186 * (active - 1)) + "px";
        orb.style.bottom = (34 + h + 22 + floatY).toFixed(1) + "px";
        orb.style.opacity = clamp01((localT - delay) / 0.14).toFixed(3);
        orb.style.transform = "translateX(-50%) scale(" + (0.4 + 0.6 * q + 0.04 * Math.sin(localT * 4.2)).toFixed(3) + ") rotate(" + (Math.sin(localT * 1.8) * 6).toFixed(1) + "deg)";
      }
      const schip = one(st, "schip");
      if (schip) {
        const q = eob(pct(0.5, 0.82, localT));
        schip.style.opacity = clamp01((localT - 0.5) / 0.14).toFixed(3);
        schip.style.transform = "translateY(" + ((1 - q) * 18).toFixed(1) + "px) rotate(-3deg)";
      }
      const floor = one(st, "floor");
      if (floor) floor.style.opacity = (0.5 + 0.25 * pct(0.1, 0.8, localT) + 0.06 * Math.sin(localT * 3)).toFixed(3);
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.5 + 0.25 * Math.sin(localT * 2.2)).toFixed(3);
    }

    else if (c === "glass_cards") {
      const cards = many(st, "gcard");
      cards.forEach((card, i) => {
        const t0 = 0.06 + i * 0.16;
        const q = eob(pct(t0, t0 + 0.42, localT));
        const fy = Math.sin(localT * 1.7 + i * 2.1) * 7;
        const fx = Math.sin(localT * 1.15 + i * 2.6) * 5;
        const rot = (i === 1 ? -2.4 : 2.4) * (1 - q) + Math.sin(localT * 1.3 + i) * 1.2;
        card.style.opacity = clamp01((localT - t0) / 0.14).toFixed(3);
        card.style.transform = "translate3d(" + (fx + (i === 2 ? (1 - q) * -30 : i === 1 ? (1 - q) * 30 : 0)).toFixed(1) + "px," + ((1 - q) * 56 + fy).toFixed(1) + "px,0) rotate(" + rot.toFixed(2) + "deg) scale(" + (0.84 + 0.16 * q).toFixed(3) + ")";
        const sh = card.querySelector(".cx-gcard-shine");
        if (sh) {
          const loop = ((localT * 0.55 + i * 0.37) % 1);
          sh.style.transform = "translateX(" + (-160 + loop * 320).toFixed(1) + "px) skewX(-18deg)";
          sh.style.opacity = (0.22 * pct(0.25, 0.5, localT)).toFixed(3);
        }
      });
      st.root.querySelectorAll("[data-gline]").forEach((path, i) => {
        if (!path.__L) { try { path.__L = path.getTotalLength(); path.style.strokeDasharray = path.__L; } catch (e) { path.__L = 300; } }
        const t0 = 0.3 + i * 0.12;
        const q = eoc(pct(t0, t0 + 0.42, localT));
        path.style.strokeDashoffset = (path.__L * (1 - q)).toFixed(1);
        path.style.opacity = (0.75 * q).toFixed(3);
      });
      const floor = one(st, "floor");
      if (floor) floor.style.opacity = (0.45 + 0.25 * Math.sin(localT * 2.3)).toFixed(3);
      const halo = one(st, "halo");
      if (halo) {
        const pk = pulseAt(plan.pacing_beats, localT);
        halo.style.opacity = (0.52 + 0.2 * Math.sin(localT * 2) + 0.25 * pk).toFixed(3);
        halo.style.transform = "translate(-50%,-50%) scale(" + (1 + 0.1 * pk).toFixed(3) + ")";
      }
    }

    else if (c === "stamp_wrong") {
      const paper = one(st, "paper");
      const stampT = Math.min(1.3, Math.max(0.5, spk * 0.5)) + 0.06;
      const dt = localT - stampT;
      const pe = eob(pct(0.02, 0.38, localT));
      let shakeX = 0, shakeY = 0;
      if (dt >= 0 && dt < 0.45) {
        const amp = 16 * Math.exp(-dt * 10);
        shakeX = Math.sin(dt * 86) * amp;
        shakeY = Math.cos(dt * 71) * amp * 0.55;
      }
      const tilt = -3 + Math.sin(localT * 1.4) * 0.9 + (dt >= 0 && dt < 0.3 ? Math.sin(dt * 70) * 2.4 * Math.exp(-dt * 8) : 0);
      if (paper) {
        paper.style.opacity = clamp01((localT + 0.02) / 0.14).toFixed(3);
        paper.style.transform = "translate3d(" + ((1 - pe) * 40 + shakeX).toFixed(1) + "px," + ((1 - pe) * 50 + shakeY + Math.sin(localT * 1.9) * 4).toFixed(1) + "px,0) rotate(" + tilt.toFixed(2) + "deg) scale(" + (0.84 + 0.16 * pe).toFixed(3) + ")";
      }
      const stamp = one(st, "stamp");
      if (stamp) {
        if (dt >= 0) {
          const q = eoc(pct(0, 0.2, dt));
          const sc2 = 1 + 1.5 * Math.exp(-dt * 16) + 0.04 * Math.exp(-dt * 5) * Math.sin(dt * 38);
          stamp.style.opacity = clamp01(dt / 0.06).toFixed(3);
          stamp.style.transform = "translate(-50%,-50%) rotate(" + (-12 + 5 * (1 - q) + Math.sin(dt * 6) * 0.8 * Math.exp(-dt * 4)).toFixed(2) + "deg) scale(" + ((2.0 - 1.0 * q) * sc2).toFixed(3) + ")";
          st.pulseAt = stampT;
        } else {
          stamp.style.opacity = "0";
          stamp.style.transform = "translate(-50%,-50%) rotate(-12deg) scale(1.9)";
        }
      }
      const sparks = one(st, "sparks") ? one(st, "sparks").children : (one(st, "burst") ? one(st, "burst").children : []);
      for (let i = 0; i < sparks.length; i++) {
        const sp = sparks[i];
        if (dt >= 0 && dt < 0.55) {
          const q = eoc(pct(0, 0.5, dt));
          const ang = (i / Math.max(1, sparks.length)) * Math.PI * 2 + 0.4;
          const dist = 50 + q * (150 + (i % 3) * 22);
          sp.style.opacity = ((1 - pct(0.1, 0.55, dt)) * 0.95).toFixed(3);
          sp.style.transform = "translate3d(" + (Math.cos(ang) * dist).toFixed(1) + "px," + (Math.sin(ang) * dist * 0.78).toFixed(1) + "px,0) scale(" + (0.5 + 0.8 * (1 - q)).toFixed(3) + ")";
        } else sp.style.opacity = "0";
      }
      const fix = one(st, "fix");
      if (fix) {
        const fq = eob(pct(0.2, 0.52, dt));
        fix.style.opacity = (dt >= 0.2 ? clamp01((dt - 0.2) / 0.12) : 0).toFixed(3);
        fix.style.transform = "translate3d(0," + ((1 - fq) * 30).toFixed(1) + "px,0) scale(" + (0.8 + 0.2 * fq + (dt > 0.5 ? 0.015 * Math.sin(localT * 4.5) : 0)).toFixed(3) + ")";
      }
      const halo = one(st, "halo");
      if (halo) {
        const dim = dt >= 0 ? (1 - 0.35 * Math.exp(-dt * 3)) : 1;
        halo.style.opacity = ((0.55 + 0.22 * Math.sin(localT * 2.3) + (dt >= 0 && dt < 0.5 ? 0.45 * Math.exp(-dt * 6) : 0)) * dim).toFixed(3);
      }
    }

    else if (c === "progress_ring") {
      const R = 132, CIRC = 2 * Math.PI * R;
      const pctv = clamp01(m.pct || 0.7);
      const cp = eoc(pct(0.12, 1.0, localT));
      const arc = one(st, "arc");
      if (arc) arc.style.strokeDashoffset = (CIRC * (1 - pctv * cp)).toFixed(2);
      const dot = one(st, "dot");
      if (dot) {
        const ang = (-90 + 360 * pctv * cp) * Math.PI / 180;
        dot.setAttribute("cx", (160 + R * Math.cos(ang)).toFixed(2));
        dot.setAttribute("cy", (160 + R * Math.sin(ang)).toFixed(2));
        dot.style.opacity = (clamp01(pct(0.06, 0.2, localT)) * (0.4 + 0.6 * cp)).toFixed(3);
      }
      const rnum = one(st, "rnum");
      if (rnum) {
        const usePct = m.suffix === "%";
        const whole = Math.abs((m.value || 0) - Math.round(m.value || 0)) < 1e-6;
        const val = usePct ? Math.round(pctv * 100 * cp) : (whole ? Math.round((m.value || 0) * cp) : Math.round((m.value || 0) * cp * 10) / 10);
        const str = String(val);
        if (rnum.textContent !== str) { rnum.textContent = str; st.lastCount = localT; }
        const dtc = localT - (st.lastCount == null ? -9 : st.lastCount);
        rnum.style.transform = "scale(" + (1 + 0.05 * (dtc >= 0 ? Math.exp(-dtc * 16) : 0) + 0.04 * (localT > 1.0 ? Math.exp(-(localT - 1.0) * 6) : 0)).toFixed(3) + ")";
      }
      const wrap = one(st, "ringwrap");
      if (wrap) {
        const we = eob(pct(0.02, 0.4, localT));
        wrap.style.transform = "rotate(" + (Math.sin(localT * 1.2) * 2 + localT * 2.5).toFixed(2) + "deg) scale(" + (0.72 + 0.28 * we + 0.02 * Math.sin(localT * 3.2)).toFixed(3) + ")";
        wrap.style.opacity = clamp01(localT / 0.14).toFixed(3);
      }
      const rlabel = one(st, "rlabel");
      if (rlabel) {
        const q = eob(pct(0.5, 0.84, localT));
        rlabel.style.opacity = clamp01((localT - 0.5) / 0.14).toFixed(3);
        rlabel.style.transform = "translateY(" + ((1 - q) * 20).toFixed(1) + "px) scale(" + (0.84 + 0.16 * q).toFixed(3) + ")";
      }
      const chip1 = one(st, "chip1");
      if (chip1) {
        const q = eob(pct(0.82, 1.14, localT));
        chip1.style.opacity = clamp01((localT - 0.82) / 0.14).toFixed(3);
        chip1.style.transform = "translateY(" + ((1 - q) * 18 + Math.sin(localT * 2.2) * 4).toFixed(1) + "px) rotate(5deg) scale(" + (0.84 + 0.16 * q).toFixed(3) + ")";
      }
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.5 + 0.22 * cp + 0.06 * Math.sin(localT * 3)).toFixed(3);
      st.root.classList.toggle("cx-ring-done", localT >= 1.0);
    }

    else if (c === "checklist") {
      const rows = many(st, "chkrow");
      const n = Math.max(1, rows.length);
      let doneFrac = 0;
      rows.forEach((row, idx) => {
        const revT = (idx * spk) / n;
        const raw = pct(revT, revT + 0.24, speakLocal);
        const a = eob(raw);
        const op = clamp01((speakLocal - revT) / 0.12);
        const done = speakLocal >= revT + 0.12;
        row.style.opacity = op.toFixed(3);
        row.style.transform = "translate3d(" + ((1 - a) * 70).toFixed(1) + "px," + (Math.sin(localT * 1.6 + idx * 1.4) * 2.5 * op).toFixed(1) + "px,0) scale(" + (0.92 + 0.08 * a).toFixed(3) + ")";
        row.classList.toggle("done", done);
        const path = row.querySelector("[data-cx=cpath]");
        if (path) {
          if (!path.__L) { try { path.__L = path.getTotalLength(); path.style.strokeDasharray = path.__L; } catch (e) { path.__L = 22; } }
          path.style.strokeDashoffset = (path.__L * (1 - eoc(pct(revT + 0.08, revT + 0.32, speakLocal)))).toFixed(2);
        }
        doneFrac += pct(revT + 0.14, revT + 0.32, speakLocal);
      });
      doneFrac /= n;
      const cprog = one(st, "cprog");
      if (cprog) cprog.style.width = (doneFrac * 100).toFixed(1) + "%";
      const floor = one(st, "floor");
      if (floor) floor.style.opacity = (0.4 + 0.3 * doneFrac + 0.06 * Math.sin(localT * 2.6)).toFixed(3);
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.48 + 0.25 * doneFrac + 0.06 * Math.sin(localT * 2.1)).toFixed(3);
    }

    else if (c === "compare_split") {
      const beat2 = Math.max(0.42, spk * 0.40);
      const bad = st.root.querySelector("[data-anim=cmp_bad]");
      const vs = st.root.querySelector("[data-anim=cmp_vs]");
      const good = st.root.querySelector("[data-anim=cmp_good]");
      const a1 = eoc(clamp01(localT / 0.24));
      const two = speakLocal - beat2;
      // Bad card returns to its slot first; the good card only fades in once it has cleared.
      const duo = eoc(clamp01((two + 0.04) / 0.18));
      const a2 = eob(clamp01((two - 0.10) / 0.22));
      if (bad) {
        const bx = (1 - a1) * 70 - 227 * (1 - duo);
        bad.style.opacity = a1.toFixed(3);
        bad.style.transform = "translate3d(" + bx.toFixed(1) + "px," + (Math.sin(localT * 1.7) * 3 * a1).toFixed(1) + "px,0) scale(" + (0.94 + 0.06 * a1).toFixed(3) + ")";
      }
      if (vs) {
        vs.style.opacity = clamp01((two - 0.08) / 0.16).toFixed(3);
        vs.style.transform = "translate(-50%,-50%) scale(" + (0.4 + 0.6 * clamp01(a2)).toFixed(3) + ") rotate(" + (Math.sin(localT * 3.2) * 5).toFixed(1) + "deg)";
      }
      if (good) {
        good.style.opacity = clamp01((two - 0.10) / 0.14).toFixed(3);
        good.style.transform = "translate3d(" + ((1 - a2) * -54).toFixed(1) + "px," + (Math.sin(localT * 1.7 + 1.2) * 3 * a2).toFixed(1) + "px,0) scale(" + (0.94 + 0.06 * clamp01(a2)).toFixed(3) + ")";
      }
      const xs = one(st, "xstamp");
      if (xs) {
        const d = speakLocal - (beat2 - 0.04);
        if (d >= 0) {
          const q = eoc(pct(0, 0.2, d));
          xs.style.opacity = clamp01(d / 0.07).toFixed(3);
          xs.style.transform = "rotate(" + (-10 + 4 * (1 - q)).toFixed(2) + "deg) scale(" + ((2.0 - 1.0 * q) * (1 + 0.35 * Math.exp(-d * 15))).toFixed(3) + ")";
        } else xs.style.opacity = "0";
      }
      const gs = one(st, "goodstamp");
      if (gs) {
        const d = speakLocal - (beat2 + 0.18);
        if (d >= 0) {
          const q = eob(pct(0, 0.26, d));
          gs.style.opacity = clamp01(d / 0.09).toFixed(3);
          gs.style.transform = "rotate(" + (8 - 8 * q).toFixed(2) + "deg) scale(" + (0.4 + 0.6 * q).toFixed(3) + ")";
        } else gs.style.opacity = "0";
      }
      const halo = one(st, "halo");
      if (halo) {
        const shift = clamp01((speakLocal - beat2 + 0.1) / 0.3);
        halo.style.opacity = (0.45 + 0.25 * shift + 0.08 * Math.sin(localT * 2.6)).toFixed(3);
      }
      st.pulseAt = (item && item.start != null ? item.speakStart - item.start : 0.08) + beat2;
    }

    else if (c === "cta_follow") {
      const CLICK = 0.62;
      const prof = one(st, "profile");
      const pe = eob(pct(0.02, 0.42, localT));
      if (prof) {
        prof.style.opacity = clamp01((localT + 0.04) / 0.14).toFixed(3);
        prof.style.transform = "translate3d(0," + ((1 - pe) * 44 + Math.sin(localT * 1.9) * 4).toFixed(1) + "px,0) scale(" + (0.82 + 0.18 * pe + 0.008 * Math.sin(localT * 3.2)).toFixed(3) + ")";
      }
      const btn = one(st, "btn");
      const clicked = localT >= CLICK;
      if (btn) {
        btn.classList.toggle("cx-clicked", clicked);
        const press = (localT >= CLICK - 0.03 && localT < CLICK + 0.2) ? Math.sin(pct(CLICK - 0.03, CLICK + 0.2, localT) * Math.PI) : 0;
        const pop = clicked ? Math.exp(-(localT - CLICK) * 7) * Math.sin((localT - CLICK) * 16) : 0;
        btn.style.transform = "scale(" + (1 - 0.075 * press + 0.045 * pop).toFixed(3) + ")";
      }
      const flA = one(st, "flA"), flB = one(st, "flB");
      if (flA) { const q = pct(CLICK + 0.01, CLICK + 0.12, localT); flA.style.opacity = (1 - q).toFixed(3); flA.style.transform = "translateY(" + (-14 * q).toFixed(1) + "px)"; }
      if (flB) { const q = pct(CLICK + 0.09, CLICK + 0.24, localT); flB.style.opacity = q.toFixed(3); flB.style.transform = "translateY(" + ((1 - eob(q)) * 12).toFixed(1) + "px)"; }
      const bell = one(st, "bell");
      if (bell) {
        const d = localT - (CLICK + 0.14);
        const ring = d >= 0 && d < 0.6 ? Math.sin(d * 40) * Math.exp(-d * 7) * 14 : 0;
        bell.style.transform = "rotate(" + ring.toFixed(1) + "deg) scale(" + (1 + (d >= 0 ? 0.12 * Math.exp(-d * 8) : 0)).toFixed(3) + ")";
      }
      const cursor = one(st, "cursor");
      const bc0 = st.btnC || { x: 265, y: 224 };
      const bc = { x: bc0.x + 118, y: bc0.y + 22 };
      if (cursor) {
        const sx = bc0.x + 285, sy = bc0.y + 150;
        const p = eoc(pct(0.12, CLICK, localT));
        const arc = Math.sin(p * Math.PI) * 46;
        const cx2 = sx + (bc.x - sx) * p - arc * 0.35;
        const cy2 = sy + (bc.y - sy) * p - arc;
        const away = eoc(pct(CLICK + 0.42, CLICK + 0.9, localT));
        const press2 = pct(CLICK, CLICK + 0.05, localT) * (1 - pct(CLICK + 0.08, CLICK + 0.2, localT));
        cursor.style.opacity = clamp01((localT - 0.08) / 0.14).toFixed(3);
        cursor.style.transform = "translate3d(" + (cx2 + away * 10).toFixed(1) + "px," + (cy2 - away * 12).toFixed(1) + "px,0) scale(" + (1.15 - 0.22 * press2 - 0.1 * away).toFixed(3) + ")";
      }
      [["click1", 0], ["click2", 0.11]].forEach((cfg) => {
        const el = one(st, cfg[0]);
        if (!el) return;
        const d = localT - (CLICK + cfg[1]);
        if (d >= 0 && d < 0.55) {
          const q = eoc(pct(0, 0.5, d));
          el.style.opacity = ((1 - q) * 0.9).toFixed(3);
          el.style.transform = "translate3d(" + bc.x.toFixed(1) + "px," + bc.y.toFixed(1) + "px,0) translate(-50%,-50%) scale(" + (0.35 + 2.3 * q).toFixed(3) + ")";
        } else el.style.opacity = "0";
      });
      [["heart1", CLICK + 0.10, 1], ["heart2", CLICK + 0.24, -1]].forEach((cfg) => {
        const el = one(st, cfg[0]);
        if (!el) return;
        const d = localT - cfg[1];
        if (d >= 0 && d < 1.0) {
          const q = eoc(pct(0, 0.8, d));
          el.style.opacity = (Math.min(1, d / 0.12) * (1 - pct(0.55, 1.0, d))).toFixed(3);
          el.style.transform = "translate3d(" + (cfg[2] * (12 + q * 26)).toFixed(1) + "px," + (-q * 86 + Math.sin(d * 5) * 8).toFixed(1) + "px,0) rotate(" + (cfg[2] * (8 + q * 14)).toFixed(1) + "deg) scale(" + (0.5 + 0.6 * eob(pct(0, 0.3, d))).toFixed(3) + ")";
        } else el.style.opacity = "0";
      });
      const prompt = one(st, "prompt");
      if (prompt) {
        const q = eob(pct(0.68, 0.98, localT));
        prompt.style.opacity = clamp01((localT - 0.68) / 0.14).toFixed(3);
        prompt.style.transform = "translateY(" + ((1 - q) * 20).toFixed(1) + "px) scale(" + (0.86 + 0.14 * q + 0.012 * Math.sin(localT * 4.5) * q).toFixed(3) + ")";
      }
      const halo = one(st, "halo");
      if (halo) halo.style.opacity = (0.5 + 0.22 * Math.sin(localT * 2.4) + (clicked ? 0.3 * Math.exp(-(localT - CLICK) * 3.5) : 0)).toFixed(3);
      const pfglow = one(st, "pfglow");
      if (pfglow) pfglow.style.opacity = (clicked ? (0.55 + 0.35 * Math.exp(-(localT - CLICK) * 4) * Math.abs(Math.sin((localT - CLICK) * 8))) : 0.18).toFixed(3);
      st.pulseAt = CLICK;
    }

    else if (c === "icon_glyph") {
      const te = eob(pct(0.03, 0.42, localT));
      const tile = one(st, "tile");
      const pk = pulseAt(plan.pacing_beats, localT);
      if (tile) {
        tile.style.opacity = clamp01(localT / 0.14).toFixed(3);
        tile.style.transform = "translate3d(0," + (Math.sin(localT * 2.0) * 9).toFixed(1) + "px,0) rotate(" + (-6 + 6 * te + Math.sin(localT * 1.5) * 3 + 1.5 * pk).toFixed(2) + "deg) scale(" + (0.45 + 0.55 * te + 0.025 * Math.sin(localT * 3.1) + 0.035 * pk).toFixed(3) + ")";
      }
      const orbits = one(st, "orbits");
      if (orbits) {
        orbits.style.transform = "rotate(" + (localT * 14 + Math.sin(localT * 1.2) * 4).toFixed(2) + "deg) scale(" + (0.86 + 0.14 * eoc(pct(0.05, 0.60, localT)) + 0.04 * pk).toFixed(3) + ")";
        orbits.style.opacity = clamp01(localT / 0.2).toFixed(3);
      }
      const sats = st.root.querySelectorAll(".cx-sat");
      const satCfg = [[-58, 150, 0.42], [152, 196, 0.62], [28, 226, 0.8]];
      sats.forEach((sat, i) => {
        const cfg = satCfg[i] || [0, 150, 0.5];
        const a = (cfg[0] - localT * 26 * (i % 2 === 0 ? 1 : -1)) * Math.PI / 180;
        const r = cfg[1];
        const q = eob(pct(cfg[2], cfg[2] + 0.3, localT));
        sat.style.opacity = clamp01((localT - cfg[2]) / 0.14).toFixed(3);
        sat.style.transform = "translate3d(" + (Math.cos(a) * r).toFixed(1) + "px," + (Math.sin(a) * r * 0.86).toFixed(1) + "px,0) rotate(" + (-(localT * 14) - (i % 2 === 0 ? -localT * 26 : localT * 26)).toFixed(1) + "deg) scale(" + (0.5 + 0.5 * q + 0.04 * Math.sin(localT * 3 + i * 2)).toFixed(3) + ")";
      });
      const shine = one(st, "shine");
      if (shine) {
        const loop = (localT * 0.62) % 1;
        shine.style.transform = "translateX(" + (-170 + loop * 340).toFixed(1) + "px) skewX(-18deg)";
        shine.style.opacity = (0.3 * pct(0.2, 0.5, localT)).toFixed(3);
      }
      const gchip = one(st, "gchip");
      if (gchip) {
        const q = eob(pct(0.55, 0.9, localT));
        gchip.style.opacity = clamp01((localT - 0.55) / 0.14).toFixed(3);
        gchip.style.transform = "translateY(" + ((1 - q) * 24).toFixed(1) + "px) rotate(" + ((1 - q) * -4 + Math.sin(localT * 2.3) * 1.2).toFixed(2) + "deg) scale(" + (0.84 + 0.16 * q).toFixed(3) + ")";
      }
      const halo = one(st, "halo");
      if (halo) {
        halo.style.opacity = (0.5 + 0.22 * Math.sin(localT * 2.2) + 0.28 * pk).toFixed(3);
        halo.style.transform = "translate(-50%,-50%) scale(" + (0.94 + 0.1 * te + 0.09 * pk).toFixed(3) + ")";
      }
    }
  }


  global.RMConcepts = {
    CONCEPTS: CONCEPTS,
    has: (c) => CONCEPT_SET.has(c),
    icon: icon,
    iconFor: iconFor,
    stepInfo: stepInfo,
    build: build,
    tick: tick,
  };
})(typeof window !== "undefined" ? window : this);

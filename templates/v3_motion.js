/* Readers Mix v3 Reference-Grade Motion Graphics Engine (deterministic setT)
 * Pure CSS/SVG 3D-ish motion graphics, inline Lucide SVG icons (MIT), brand palette only.
 */
(function () {
  "use strict";

  const ICONS = {
    zap: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
    sparkles: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z"/></svg>',
    smartphone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2" ry="2"/><line x1="12" y1="18" x2="12.01" y2="18"/></svg>',
    layers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
    award: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="6"/><path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11"/></svg>',
    target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>',
    shield: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    trending: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
    message: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    cpu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/></svg>',
    cursor: '<svg viewBox="0 0 32 32" fill="none"><path d="M6 3L25 14.5L16.2 16.8L12.8 26L6 3Z" fill="#EAF3E6" stroke="#050805" stroke-width="2.4" stroke-linejoin="round"/></svg>',
  };

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function easeOutExpo(x) { const c = clamp01(x); return c === 1 ? 1 : 1 - Math.pow(2, -10 * c); }
  function easeOutCubic(x) { const c = clamp01(x); return 1 - Math.pow(1 - c, 3); }
  function easeOutBack(x) {
    const c = clamp01(x), c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(c - 1, 3) + c1 * Math.pow(c - 1, 2);
  }
  function easeInOutQuart(x) {
    const c = clamp01(x);
    return c < 0.5 ? 8 * c * c * c * c : 1 - Math.pow(-2 * c + 2, 4) / 2;
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function normWord(s) {
    return String(s || "")
      .replace(/[\u0610-\u061A\u064B-\u065F\u0670]/g, "")
      .replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه")
      .replace(/[؟?!.,،؛:"'()\[\]]/g, "")
      .toLowerCase().trim();
  }

  function isLatinToken(s) {
    const clean = String(s || "").replace(/[.,!?:;"'()\[\]\-\/+%0-9]/g, "");
    return clean.length > 0 && /^[A-Za-z]+$/.test(clean);
  }

  function normalizeDigits(value) {
    return String(value).replace(/[٠-٩۰-۹]/g, (c) => {
      const n = c.charCodeAt(0);
      return String(n - (n >= 0x06F0 ? 0x06F0 : 0x0660));
    }).replace(/٫/g, ".");
  }

  function extractExactNumber(sc) {
    const value = sc.value;
    const numeric = (v) => typeof v === "number" && Number.isFinite(v);
    if (numeric(value) ||
        (typeof value === "string" && /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$/.test(normalizeDigits(value).trim()))) {
      const normalized = normalizeDigits(value).trim();
      const raw = /^\d+(?:\.\d+)?$/.test(normalized) ? normalized : String(Number(normalized));
      return { num: Number(normalized), raw: raw, suffix: String(sc.suffix || "") };
    }

    const find = (text) => {
      if (!(typeof text === "string" || numeric(text))) return null;
      const m = normalizeDigits(text).match(/(\d+(?:\.\d+)?)\s*(%|٪|بالمئة|ثوانٍ|ثواني|ثانية|دقائق|ساعات|مرات|أضعاف)?/);
      if (!m) return null;
      return {
        num: Number(m[1]),
        raw: m[1],
        suffix: m[2] ? (" " + m[2]) : ""
      };
    };

    const fromValue = find(value);
    if (fromValue) {
      if (!fromValue.suffix) fromValue.suffix = String(sc.suffix || "");
      return fromValue;
    }
    const fields = [
      String(sc.title || "") + " " + String(sc.subtitle || ""),
      sc.badge, sc.narr, sc.text, sc.bad, sc.good
    ];
    if (Array.isArray(sc.items)) fields.push(...sc.items);
    fields.push(sc.cta_text);
    for (const field of fields) {
      const found = find(field);
      if (found) return found;
    }
    return null;
  }

  function resolveArchetype(sc, plan) {
    const arch = plan.archetype ? plan.archetype : "step_tile";
    if ((arch === "counter" || arch === "meter_ring") && !extractExactNumber(sc)) return "flow";
    return arch;
  }

  function buildFlowNodes(sc, plan) {
    if ((!Array.isArray(sc.items) || sc.items.length < 2) && sc.bad && sc.good) {
      return [String(sc.bad), String(sc.good)];
    }
    if (Array.isArray(sc.items) && sc.items.length >= 2) {
      return sc.items.slice(0, 4).map((it) => String(it));
    }
    if (plan && Array.isArray(plan.diagram_nodes) && plan.diagram_nodes.length >= 2) {
      return plan.diagram_nodes.slice(0, 4).map((it) => String(it));
    }
    const out = [];
    if (sc.badge) out.push(String(sc.badge));
    if (sc.subtitle) out.push(String(sc.subtitle));
    const narr = String(sc.narr || "").trim();
    if (narr && out.length < 3) {
      const clauses = narr.split(/[،,.؟!؛]/).map((s) => s.trim()).filter((s) => s.length >= 4);
      for (let i = 0; i < clauses.length && out.length < 3; i++) {
        if (!out.includes(clauses[i])) out.push(clauses[i]);
      }
    }
    if (!out.length && sc.title) out.push(String(sc.title));
    while (out.length < 3) out.push(sc.title || "Readers Mix");
    return out.slice(0, 3);
  }

  function getHeadlineText(sc) {
    if (sc.title && String(sc.title).trim()) return String(sc.title).trim();
    if (sc.type === "compare") {
      return (sc.bad_label || "قبل") + " مقابل " + (sc.good_label || "بعد");
    }
    if (sc.type === "cta") return String(sc.cta_text || "تابعنا للمزيد");
    return String(sc.badge || sc.subtitle || "Readers Mix");
  }

  function buildHeadlineHTML(sc) {
    const raw = getHeadlineText(sc);
    const words = raw.split(/\s+/).filter(Boolean);
    const hls = Array.isArray(sc.highlight) ? sc.highlight : (sc.highlight ? [sc.highlight] : []);
    const hlNorms = hls.map(normWord).filter(Boolean);

    // Group consecutive Latin tokens inside RTL headline so English phrases stay LTR
    const spans = [];
    let i = 0;
    while (i < words.length) {
      if (isLatinToken(words[i])) {
        let run = "";
        while (i < words.length && isLatinToken(words[i])) {
          const w = words[i];
          const nw = normWord(w);
          const isHl = hlNorms.some((h) => h && (nw === h || nw.includes(h)));
          run += '<span class="v3-hw se-hl-pulse' + (isHl ? " is-hl" : "") + '" data-hw="' + i + '" data-norm="' + esc(nw) + '">' +
            '<i class="v3-d tl"></i><i class="v3-d tr"></i><i class="v3-d bl"></i><i class="v3-d br"></i>' +
            '<span class="v3-hw-t">' + esc(w) + "</span></span>";
          i++;
        }
        spans.push('<span class="v3-ltr-run" dir="ltr">' + run + "</span>");
      } else {
        const w = words[i];
        const nw = normWord(w);
        const isHl = hlNorms.some((h) => h && (nw === h || nw.includes(h)));
        spans.push(
          '<span class="v3-hw se-hl-pulse' + (isHl ? " is-hl" : "") + '" data-hw="' + i + '" data-norm="' + esc(nw) + '">' +
          '<i class="v3-d tl"></i><i class="v3-d tr"></i><i class="v3-d bl"></i><i class="v3-d br"></i>' +
          '<span class="v3-hw-t">' + esc(w) + "</span></span>"
        );
        i++;
      }
    }
    const hlen = raw.length <= 18 ? "short" : (raw.length <= 30 ? "med" : "long"); return '<div class="v3-headline" data-qc="title" data-v3-head="1" data-hlen="' + hlen + '">' + spans.join(" ") + "</div>";
  }

  function buildPhotoCard(sc, cls) {
    if (!sc.image) return "";
    return '<div class="v3-photo-frame ' + (cls || "") + '"><img src="' + esc(sc.image) + '" alt=""><div class="v3-photo-gloss"></div></div>';
  }

  function buildArchetypeDOM(item, C) {
    const sc = item.sc;
    const plan = sc._scene_plan || {};
    const arch = resolveArchetype(sc, plan);
    // A statistic scene without a number must not acquire decorative numbers either.
    const noStatNumber = !extractExactNumber(sc) && (
      String(sc.type || "").toLowerCase() === "stat" ||
      Object.prototype.hasOwnProperty.call(sc, "value") ||
      sc.archetype === "counter" || sc.archetype === "meter_ring" ||
      plan.archetype === "counter" || plan.archetype === "meter_ring"
    );
    const ordinal = (k) => noStatNumber ? ICONS.check : "0" + (k + 1);
    const badge = sc.badge ? '<div class="v3-badge" data-qc="badge" data-v3="badge">' + esc(sc.badge) + "</div>" : "";
    const sub = sc.subtitle ? '<div class="v3-sub-card" data-qc="subtitle" data-v3="sub">' + esc(sc.subtitle) + "</div>" : "";
    let body = "";

    if (arch === "collision") {
      const leftTxt = sc.bad || (sc.badge || "الطريقة القديمة");
      const rightTxt = sc.good || (sc.highlight ? String(sc.highlight) : "الطريقة الاحترافية");
      body =
        '<div class="v3-arch v3-arch-collision" data-arch="collision">' +
          '<div class="v3-ring-arena">' +
            '<svg class="v3-ring-ropes" viewBox="0 0 900 520" preserveAspectRatio="none">' +
              '<path d="M 20 140 Q 450 185 880 140" stroke="rgba(127,227,90,0.28)" stroke-width="4" fill="none"/>' +
              '<path d="M 20 260 Q 450 305 880 260" stroke="rgba(127,227,90,0.38)" stroke-width="5" fill="none"/>' +
              '<path d="M 20 380 Q 450 420 880 380" stroke="rgba(127,227,90,0.22)" stroke-width="4" fill="none"/>' +
            '</svg>' +
            '<div class="v3-col-shock" data-v3="col_shock"></div>' +
            '<div class="v3-col-card v3-col-l" data-v3="col_l">' +
              '<div class="v3-col-ic">' + ICONS.shield + "</div>" +
              '<div class="v3-col-lbl" dir="auto">' + esc(leftTxt) + "</div>" +
            "</div>" +
            '<div class="v3-col-card v3-col-r" data-v3="col_r">' +
              '<div class="v3-col-ic accent">' + ICONS.zap + "</div>" +
              '<div class="v3-col-lbl" dir="auto">' + esc(rightTxt) + "</div>" +
            "</div>" +
            '<div class="v3-ko-badge" data-v3="col_ko" dir="ltr"><span>K.O.</span></div>' +
          "</div>" +
          (sc.image ? buildPhotoCard(sc, "v3-photo-strip") : "") +
          sub +
        "</div>";
    } else if (arch === "counter") {
      const numInfo = extractExactNumber(sc);
      const digits = numInfo.raw;
      let tiles = "";
      for (let d = 0; d < digits.length; d++) {
        tiles += '<div class="v3-flap-tile" data-flap="' + d + '"><div class="v3-flap-top"></div><span class="v3-flap-num" data-flap-num="' + d + '"' + (d === 0 ? ' data-qc="stat"' : "") + '>' + esc(digits[d]) + '</span><div class="v3-flap-hinge"></div></div>';
      }
      body =
        '<div class="v3-arch v3-arch-counter" data-arch="counter" data-target="' + esc(numInfo.raw) + '" data-suffix="' + esc(numInfo.suffix) + '">' +
          badge +
          '<div class="v3-counter-deck" data-v3="counter_deck">' +
            '<div class="v3-flap-row" dir="ltr">' + tiles + "</div>" +
            (numInfo.suffix.trim() ? '<div class="v3-counter-suffix">' + esc(numInfo.suffix.trim()) + "</div>" : "") +
          "</div>" +
          sub +
        "</div>";
    } else if (arch === "podium") {
      const items = (Array.isArray(sc.items) && sc.items.length >= 2) ? sc.items.slice(0, 4) : buildFlowNodes(sc, plan);
      let cols = "";
      for (let k = 0; k < items.length; k++) {
        cols +=
          '<div class="v3-pod-col" data-pod="' + k + '">' +
            '<div class="v3-pod-num">' + ordinal(k) + "</div>" +
            '<div class="v3-pod-card">' +
              '<div class="v3-pod-text">' + esc(items[k]) + "</div>" +
            "</div>" +
          "</div>";
      }
      body =
        '<div class="v3-arch v3-arch-podium" data-arch="podium">' +
          badge +
          '<div class="v3-pod-crown" data-v3="pod_crown">' + ICONS.award + "</div>" +
          '<div class="v3-pod-grid">' + cols + "</div>" +
          sub +
        "</div>";
    } else if (arch === "phone") {
      const nodes = buildFlowNodes(sc, plan);
      let bubbles = "";
      for (let k = 0; k < Math.min(3, nodes.length); k++) {
        bubbles +=
          '<div class="v3-ph-bubble" data-ph-b="' + k + '">' +
            '<span class="v3-ph-dot"></span>' +
            '<span class="v3-ph-bt" dir="auto">' + esc(nodes[k]) + "</span>" +
          "</div>";
      }
      body =
        '<div class="v3-arch v3-arch-phone" data-arch="phone">' +
          '<div class="v3-phone-shell" data-v3="phone_shell">' +
            '<div class="v3-phone-notch"></div>' +
            '<div class="v3-phone-status" dir="ltr">' + (noStatNumber ? '<span></span><span></span>' : '<span>9:41</span><span>5G</span>') + '</div>' +
            '<div class="v3-phone-appbar">' +
              '<div class="v3-phone-av"><img src="../lib/readersmix-logo.svg" alt=""></div>' +
              '<div class="v3-phone-meta"><b>@readersmix</b><span>' + esc(sc.badge || "Readers Mix") + "</span></div>" +
              '<div class="v3-phone-live"></div>' +
            "</div>" +
            (sc.image
              ? '<div class="v3-phone-media"><img src="' + esc(sc.image) + '" alt=""></div>'
              : '<div class="v3-phone-wave">' +
                  '<span class="v3-wbar" style="--h:38%"></span><span class="v3-wbar" style="--h:76%"></span>' +
                  '<span class="v3-wbar" style="--h:54%"></span><span class="v3-wbar" style="--h:92%"></span>' +
                  '<span class="v3-wbar" style="--h:64%"></span><span class="v3-wbar" style="--h:82%"></span>' +
                  '<span class="v3-wbar" style="--h:44%"></span>' +
                "</div>") +
            '<div class="v3-phone-bubbles">' + bubbles + "</div>" +
            '<div class="v3-phone-cta" data-v3="phone_btn">' + ICONS.sparkles + "<span>" + esc(sc.highlight || sc.badge || "تطبيق فوري") + "</span></div>" +
            '<div class="v3-phone-home"></div>' +
          "</div>" +
        "</div>";
    } else if (arch === "flow") {
      const nodes = buildFlowNodes(sc, plan);
      const nodeIcons = [ICONS.cpu, ICONS.layers, ICONS.trending, ICONS.target];
      let cardsHtml = "";
      for (let k = 0; k < nodes.length; k++) {
        cardsHtml +=
          '<div class="v3-flow-node" data-flow-n="' + k + '">' +
            '<div class="v3-flow-ic">' + nodeIcons[k % nodeIcons.length] + "</div>" +
            '<div class="v3-flow-txt" dir="auto">' + esc(nodes[k]) + "</div>" +
            '<div class="v3-flow-chk">' + ICONS.check + "</div>" +
          "</div>";
        if (k < nodes.length - 1) {
          cardsHtml +=
            '<div class="v3-flow-conn" data-flow-c="' + k + '">' +
              '<svg viewBox="0 0 80 56"><path d="M 40 2 L 40 54" stroke="#7FE35A" stroke-width="4" stroke-dasharray="56" stroke-dashoffset="56" stroke-linecap="round"/><circle cx="40" cy="28" r="6" fill="#7FE35A"/></svg>' +
            "</div>";
        }
      }
      body =
        '<div class="v3-arch v3-arch-flow" data-arch="flow">' +
          badge +
          '<div class="v3-flow-stack">' + cardsHtml + "</div>" +
        "</div>";
    } else if (arch === "compare_stamp") {
      const badLbl = sc.bad_label || (plan.before_label || "الخطأ الشائع");
      const badTxt = sc.bad || (plan.before_text || sc.subtitle || "الأسلوب التقليدي");
      const goodLbl = sc.good_label || (plan.after_label || "الأكثر احترافية");
      const goodTxt = sc.good || (plan.after_text || sc.title || "الأسلوب الاحترافي");
      body =
        '<div class="v3-arch v3-arch-compare" data-arch="compare_stamp">' +
          badge +
          '<div class="v3-cmp-panel v3-cmp-bad" data-v3="cmp_bad" data-anim="cmp_bad">' +
            '<div class="v3-cmp-head">' +
              '<span class="v3-cmp-lbl">' + esc(badLbl) + "</span>" +
              '<span class="v3-stamp v3-stamp-x" data-v3="stamp_x">' + ICONS.x + "</span>" +
            "</div>" +
            '<div class="v3-cmp-val" dir="auto">' + esc(badTxt) + "</div>" +
          "</div>" +
          '<div class="v3-cmp-vs" data-v3="cmp_vs">VS</div>' +
          '<div class="v3-cmp-panel v3-cmp-good" data-v3="cmp_good" data-anim="cmp_good">' +
            '<div class="v3-cmp-head">' +
              '<span class="v3-cmp-lbl good">' + esc(goodLbl) + "</span>" +
              '<span class="v3-stamp v3-stamp-ok" data-v3="stamp_ok">' + ICONS.check + "</span>" +
            "</div>" +
            '<div class="v3-cmp-val good" dir="auto">' + esc(goodTxt) + "</div>" +
          "</div>" +
        "</div>";
    } else if (arch === "meter_ring") {
      const numInfo = extractExactNumber(sc);
      const pct = clamp01(sc.ring_pct != null ? Number(sc.ring_pct) : (numInfo.num > 1 && numInfo.num <= 100 ? numInfo.num / 100 : 0.78));
      body =
        '<div class="v3-arch v3-arch-meter" data-arch="meter_ring" data-target="' + esc(numInfo.raw) + '" data-suffix="' + esc(numInfo.suffix) + '" data-pct="' + pct.toFixed(3) + '">' +
          badge +
          '<div class="v3-meter-wrap" data-v3="meter_wrap">' +
            '<svg class="v3-meter-svg" viewBox="0 0 380 380">' +
              '<circle cx="190" cy="190" r="154" fill="rgba(7,20,10,0.85)" stroke="rgba(127,227,90,0.16)" stroke-width="22"/>' +
              '<circle cx="190" cy="190" r="154" fill="none" stroke="rgba(127,227,90,0.22)" stroke-width="2" stroke-dasharray="6 10"/>' +
              '<circle id="v3-meter-arc" cx="190" cy="190" r="154" fill="none" stroke="#7FE35A" stroke-width="22" stroke-linecap="round" stroke-dasharray="967.6" stroke-dashoffset="967.6" transform="rotate(-90 190 190)"/>' +
            "</svg>" +
            '<div class="v3-meter-center">' +
              '<div class="v3-meter-val" id="v3-meter-val" data-qc="stat">' + esc(numInfo.raw + numInfo.suffix) + "</div>" +
              '<div class="v3-meter-sub">' + esc(sc.badge || "مؤشر الأداء") + "</div>" +
            "</div>" +
          "</div>" +
          sub +
        "</div>";
    } else if (arch === "checklist") {
      const items = (Array.isArray(sc.items) && sc.items.length) ? sc.items : buildFlowNodes(sc, plan);
      let rows = "";
      for (let k = 0; k < items.length; k++) {
        rows +=
          '<div class="v3-chk-row" data-v3-chk="' + k + '">' +
            '<div class="v3-chk-num">' + ordinal(k) + "</div>" +
            '<div class="v3-chk-txt" dir="auto">' + esc(items[k]) + "</div>" +
            '<div class="v3-chk-box">' + ICONS.check + "</div>" +
          "</div>";
      }
      body =
        '<div class="v3-arch v3-arch-checklist" data-arch="checklist">' +
          '<div class="v3-guide-card" data-v3="guide_card">' +
            '<div class="v3-guide-hdr">' +
              '<span class="v3-guide-ic">' + ICONS.sparkles + "</span>" +
              '<span>' + esc(sc.badge || "الدليل العملي") + "</span>" +
            "</div>" +
            '<div class="v3-chk-list">' + rows + "</div>" +
          "</div>" +
        "</div>";
    } else if (arch === "cta_profile") {
      const promptTxt = sc.subtitle || sc.cta_text || (C && C.question) || "شاركنا رأيك في التعليقات";
      body =
        '<div class="v3-arch v3-arch-cta" data-arch="cta_profile">' +
          '<div class="v3-profile-card" data-v3="cta_card">' +
            '<div class="v3-prof-top">' +
              '<div class="v3-prof-logo"><img src="../lib/readersmix-logo.svg" alt="Readers Mix"></div>' +
              '<div class="v3-prof-info">' +
                '<div class="v3-prof-name">READERS MIX</div>' +
                '<div class="v3-prof-handle">@readersmix</div>' +
              "</div>" +
              '<div class="v3-follow-btn" data-v3="follow_btn">' +
                '<span class="v3-f-txt" data-v3="follow_txt">متابعة</span>' +
                '<span class="v3-f-ripple" data-v3="follow_ripple"></span>' +
              "</div>" +
            "</div>" +
            '<div class="v3-prof-divider"></div>' +
            '<div class="v3-prof-prompt" data-qc="subtitle">' +
              '<span class="v3-prof-msg-ic">' + ICONS.message + "</span>" +
              '<span>' + esc(promptTxt) + "</span>" +
            "</div>" +
            '<div class="v3-prof-tags">' +
              '<span>#ريدرز_ميكس</span><span>#ReadersMix</span>' +
            "</div>" +
            '<div class="v3-cursor" data-v3="cta_cursor">' + ICONS.cursor + "</div>" +
          "</div>" +
        "</div>";
    } else {
      // step_tile (glossy 3D emerald tile + optional photo)
      const stepNum = String(item.index + 1).padStart(2, "0");
      body =
        '<div class="v3-arch v3-arch-steptile" data-arch="step_tile">' +
          '<div class="v3-3d-tile" data-v3="hero_tile">' +
            '<div class="v3-tile-gloss"></div>' +
            '<div class="v3-tile-top-tag">' + esc(sc.badge || (noStatNumber ? "فكرة" : ("خطوة " + stepNum))) + "</div>" +
            (sc.image
              ? '<div class="v3-tile-photo"><img src="' + esc(sc.image) + '" alt=""></div>'
              : '<div class="v3-tile-big-ic">' + ICONS.sparkles + "</div>" +
                (noStatNumber ? "" : '<div class="v3-tile-num">' + stepNum + "</div>")) +
          "</div>" +
          sub +
        "</div>";
    }

    return (
      '<div class="v3-scene" data-arch="' + esc(arch) + '">' +
        '<div class="v3-bg-layer" data-v3-bg="1">' +
          '<div class="v3-studio-spot"></div>' +
          '<span class="v3-bokeh b1"></span><span class="v3-bokeh b2"></span><span class="v3-bokeh b3"></span>' +
          '<div class="v3-floor-grid"></div>' +
          '<div class="v3-floor-glow"></div>' +
          '<div class="v3-floor-reflect"></div>' +
        "</div>" +
        '<div class="v3-stage" data-v3-stage="1">' +
          buildHeadlineHTML(sc) +
          '<div class="v3-hero" data-v3-hero="1">' + body + "</div>" +
        "</div>" +
        '<div class="v3-fg-layer" data-v3-fg="1">' +
          '<span class="v3-orb o1"></span><span class="v3-orb o2"></span><span class="v3-orb o3"></span>' +
        "</div>" +
      "</div>"
    );
  }

  function headlineLines(head) {
    const lines = [];
    head.querySelectorAll(".v3-hw").forEach((w) => {
      // offsetTop is unaffected by the word-reveal transform.
      let top = 0, el = w;
      while (el && el !== head) { top += el.offsetTop; el = el.offsetParent; }
      if (!lines.some((v) => Math.abs(v - top) < 18)) lines.push(top);
    });
    return lines.length;
  }

  function fitHeadline(root) {
    const head = root.querySelector("[data-v3-head]");
    if (!head) return null;
    const fontsReady = !document.fonts || document.fonts.status === "loaded";
    const fontKey = document.fonts ? Array.from(document.fonts).map((f) => f.status === "loaded" ? "1" : "0").join("") : "";
    if (head._fitted && head._fittedFontKey === fontKey && (head._fittedFonts || !fontsReady)) return head;

    if (head.querySelector(".v3-headline-line")) {
      const original = [];
      head.querySelectorAll(".v3-headline-line").forEach((line) => {
        Array.from(line.children).forEach((unit) => original.push(unit));
      });
      head.textContent = "";
      original.forEach((unit, i) => {
        if (i) head.appendChild(document.createTextNode(" "));
        head.appendChild(unit);
      });
    }
    const words = Array.from(head.querySelectorAll(".v3-hw"));
    const fullW = 904;
    head.style.width = fullW + "px";
    head.style.maxWidth = fullW + "px";

    function evaluate(fs, width) {
      head.style.fontSize = fs + "px";
      head.style.width = width + "px";
      const lines = headlineLines(head);
      const hr = head.getBoundingClientRect();
      let overflow = false;
      for (const w of words) {
        const r = w.getBoundingClientRect();
        if (r.left < hr.left + 2 || r.right > hr.right - 2) overflow = true;
        const inner = w.querySelector(".v3-hw-t");
        if (inner && inner.offsetWidth > width - 56) overflow = true;
      }
      return { lines, overflow, height: head.offsetHeight };
    }
    function best(maxLines, maxHeight) {
      for (let fs = 88; fs >= 56; fs -= 2) {
        const m = evaluate(fs, fullW);
        if (!m.overflow && m.lines <= maxLines && m.height <= maxHeight) return { fs, ...m };
      }
      return null;
    }

    let chosen = null;
    const one = words.length <= 3 ? best(1, 190) : null;
    if (one && one.fs >= 76) chosen = one;
    if (!chosen) {
      const two = best(2, 290);
      if (two && two.fs >= 66) chosen = two;
      else {
        const three = best(3, 330);
        if (three && (!two || three.fs >= two.fs + 6)) chosen = three;
        else chosen = two || three;
      }
    }
    if (!chosen) {
      // Exceptionally long headlines: preserve all text and keep it inside the safe box.
      for (let fs = 54; fs >= 40; fs -= 2) {
        const m = evaluate(fs, fullW);
        chosen = { fs, ...m };
        if (!m.overflow && m.lines <= 3) break;
      }
    }

    // Balanced wrapping: partition the headline into contiguous lines with equal visual widths.
    // Latin phrases remain intact so their word order stays left-to-right.
    evaluate(chosen.fs, fullW);
    if (chosen.lines > 1) {
      const units = Array.from(head.children);
      const widths = units.map((u) => u.getBoundingClientRect().width);
      const K = chosen.lines, N = units.length, gap = 12, avail = fullW - 30;
      const total = widths.reduce((x, y) => x + y, 0) + gap * Math.max(0, N - K);
      const target = total / K;
      const dp = Array.from({ length: K + 1 }, () => Array(N + 1).fill(Infinity));
      const prev = Array.from({ length: K + 1 }, () => Array(N + 1).fill(-1));
      dp[0][0] = 0;
      for (let k = 1; k <= K; k++) {
        for (let j = 1; j <= N; j++) {
          let width = 0;
          for (let i = j - 1; i >= 0; i--) {
            width += widths[i] + (i < j - 1 ? gap : 0);
            if (dp[k - 1][i] === Infinity) continue;
            const cost = Math.pow(width - target, 2) + (width > avail ? 1e8 : 0);
            if (dp[k - 1][i] + cost < dp[k][j]) {
              dp[k][j] = dp[k - 1][i] + cost;
              prev[k][j] = i;
            }
          }
        }
      }
      if (dp[K][N] < 1e8) {
        const breaks = [];
        let j = N;
        for (let k = K; k > 1; k--) {
          j = prev[k][j];
          breaks.push(j);
        }
        const bounds = [0, ...breaks.slice().sort((x, y) => x - y), N];
        head.textContent = "";
        for (let k = 0; k < bounds.length - 1; k++) {
          const line = document.createElement("span");
          line.className = "v3-headline-line";
          for (let j = bounds[k]; j < bounds[k + 1]; j++) {
            if (j > bounds[k]) line.appendChild(document.createTextNode(" "));
            line.appendChild(units[j]);
          }
          if (k > 0) head.appendChild(document.createTextNode(" "));
          head.appendChild(line);
        }
      }
    }
    head.setAttribute("data-lines", String(headlineLines(head)));
    head._fittedFontKey = fontKey;
    head._fitted = true;
    head._fittedFonts = fontsReady;
    return head;
  }

  function effectiveOpacity(el, stop) {
    let op = 1;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === "none" || cs.visibility === "hidden") return 0;
      op *= parseFloat(cs.opacity);
      if (op <= 0.03) return 0;
      if (e === stop) break;
    }
    return op;
  }

  function textElements(container) {
    const found = new Set();
    const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walker.nextNode())) {
      if (n.textContent.trim() && n.parentElement && !n.parentElement.closest("svg")) found.add(n.parentElement);
    }
    return Array.from(found);
  }

  function safeBounds(root) {
    const chrome = document.getElementById("top-chrome");
    const chromeBottom = chrome ? chrome.getBoundingClientRect().bottom : 312;
    const head = root.querySelector("[data-v3-head]");
    const cap = document.getElementById("caption-zone");
    const capTop = cap ? cap.getBoundingClientRect().top : 1412;
    return {
      left: 68,
      right: 1012,
      top: head ? Math.max(chromeBottom + 10, head.getBoundingClientRect().bottom + 14) : chromeBottom + 10,
      bottom: Math.min(1404, capTop - 8),
    };
  }

  // Last-line guard: keep the animated hero and every visible text node inside its own safe region.
  function containHero(root) {
    const hero = root.querySelector("[data-v3-hero]");
    if (!hero) return;
    const S = safeBounds(root);
    let l = Infinity, t = Infinity, r = -Infinity, b = -Infinity;
    const add = (el) => {
      if (effectiveOpacity(el, hero) <= 0.03) return;
      const q = el.getBoundingClientRect();
      if (q.width <= 0 || q.height <= 0) return;
      l = Math.min(l, q.left); t = Math.min(t, q.top);
      r = Math.max(r, q.right); b = Math.max(b, q.bottom);
    };
    hero.querySelectorAll(".v3-arch > *").forEach((el) => {
      if (getComputedStyle(el).display === "none") return;
      // Reserve the subtitle's final area before it fades in.
      if (el.matches("[data-v3=sub]")) {
        const q = el.getBoundingClientRect();
        if (q.width > 0 && q.height > 0) {
          l = Math.min(l, q.left); t = Math.min(t, q.top);
          r = Math.max(r, q.right); b = Math.max(b, q.bottom);
        }
      } else add(el);
    });
    textElements(hero).forEach(add);
    if (!isFinite(l)) return;

    const w = r - l, h = b - t;
    const SW = S.right - S.left, SH = S.bottom - S.top;
    if (l >= S.left && r <= S.right && t >= S.top && b <= S.bottom) return;

    const s = Math.min(1, SW / w, SH / h);
    const cx = (l + r) / 2, cy = (t + b) / 2;
    let nl = cx - w * s / 2, nr = cx + w * s / 2;
    let nt = cy - h * s / 2, nb = cy + h * s / 2;
    let dx = 0, dy = 0;
    if (nl < S.left) dx = S.left - nl;
    else if (nr > S.right) dx = S.right - nr;
    if (nt < S.top) dy = S.top - nt;
    else if (nb > S.bottom) dy = S.bottom - nb;

    let ox = hero.offsetWidth / 2, oy = hero.offsetHeight / 2;
    for (let e = hero; e; e = e.offsetParent) { ox += e.offsetLeft; oy += e.offsetTop; }
    const tx = (1 - s) * (cx - ox) + dx;
    const ty = (1 - s) * (cy - oy) + dy;
    hero.style.transform = "translate(" + tx.toFixed(2) + "px," + ty.toFixed(2) + "px) scale(" + s.toFixed(5) + ") " + hero.style.transform;
  }

  function collectTextSafetyBoxes() {
    const scene = document.querySelector("#hero .v3-scene");
    if (!scene) return null;
    const out = [];
    const containers = [scene];
    const cap = document.getElementById("caption-pill");
    if (cap && cap.style.display !== "none") containers.push(cap);
    for (const container of containers) {
      for (const el of textElements(container)) {
        if (effectiveOpacity(el, document.body) <= 0.03) continue;
        const q = el.getBoundingClientRect();
        if (q.width <= 0 || q.height <= 0) continue;
        let clipped = false;
        // A word can be inside the frame but still be cut by an ancestor's overflow.
        for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
          const cs = getComputedStyle(a);
          if (cs.overflowX !== "visible" || cs.overflowY !== "visible") {
            const ar = a.getBoundingClientRect();
            if (q.left < ar.left - 2 || q.right > ar.right + 2 || q.top < ar.top - 2 || q.bottom > ar.bottom + 2) clipped = true;
          }
        }
        out.push({
          text: el.textContent.trim().slice(0, 50),
          kind: container === cap ? "caption" : (el.closest("[data-v3-head]") ? "headline" : "content"),
          x: +q.left.toFixed(1), y: +q.top.toFixed(1),
          w: +q.width.toFixed(1), h: +q.height.toFixed(1),
          clipped,
        });
      }
    }
    const chrome = document.getElementById("top-chrome");
    return { boxes: out, top: chrome ? +chrome.getBoundingClientRect().bottom.toFixed(1) : 312 };
  }

  function animateHeadline(root, item, t, localT) {
    fitHeadline(root);
    const hwList = root.querySelectorAll(".v3-hw");
    if (!hwList.length) return;
    const n = hwList.length;
    const speakSpan = Math.max(0.5, item.speakEnd - item.speakStart);
    const speakLocal = Math.max(0, t - item.speakStart);

    // Find active spoken word from TTS words
    let spokenNorm = "";
    if (Array.isArray(item.words) && item.words.length) {
      for (let i = 0; i < item.words.length; i++) {
        const w = item.words[i];
        if (t >= w.start - 0.03 && t <= w.end + 0.08) {
          spokenNorm = normWord(w.text || w.word);
          break;
        }
      }
    }

    // Match spoken word to a headline word, or fallback to proportional sweep synced to speech
    let activeIdx = -1;
    if (spokenNorm && spokenNorm.length >= 2) {
      for (let i = 0; i < n; i++) {
        const hn = hwList[i].getAttribute("data-norm") || "";
        if (hn && (hn === spokenNorm || (hn.length >= 3 && (hn.includes(spokenNorm) || spokenNorm.includes(hn))))) {
          activeIdx = i;
          break;
        }
      }
    }
    if (activeIdx < 0) {
      const prog = clamp01(speakLocal / speakSpan);
      activeIdx = Math.min(n - 1, Math.floor(prog * n));
    }

    hwList.forEach((el, idx) => {
      // Frame 0 always has visible hook words
      const delay = item.index === 0 ? (idx * 0.035) : (idx * 0.05);
      const rev = item.index === 0 && localT < 0.04 ? 1.0 : easeOutBack(clamp01((localT - delay + 0.06) / 0.24));
      const op = item.index === 0 && localT < 0.04 ? 1.0 : clamp01((localT - delay + 0.08) / 0.16);
      el.style.opacity = (idx === activeIdx ? op : op * 0.82).toFixed(3);
      el.style.transform = "translateY(" + ((1 - rev) * 26).toFixed(1) + "px)";
      if (idx === activeIdx) el.classList.add("v3-track-active");
      else el.classList.remove("v3-track-active");
    });
  }

  function animateScene(root, item, t, localT, transition) {
    const sc = item.sc;
    const plan = sc._scene_plan || {};
    const arch = resolveArchetype(sc, plan);
    const beats = Array.isArray(plan.beats) ? plan.beats : [{ t_local: 0, kind: "enter" }];
    const speakSpan = Math.max(0.5, item.speakEnd - item.speakStart);
    const speakLocal = Math.max(0, t - item.speakStart);
    const prog = clamp01(localT / Math.max(0.5, item.dur));

    animateHeadline(root, item, t, localT);

    // Continuous push-in + Beat 2 punch + Impact Shake + 3-layer parallax
    let pushScale = 1.0 + 0.012 * prog;
    let beatTilt = 0;
    let shakeX = 0, shakeY = 0;

    if (beats.length >= 2 && localT >= beats[1].t_local) {
      const dt2 = localT - beats[1].t_local;
      const bp = easeOutExpo(clamp01(dt2 / 0.45));
      pushScale += 0.008 * bp;
      beatTilt = Math.sin(bp * Math.PI * 0.5) * (item.index % 2 === 0 ? 0.65 : -0.65);
    }

    // Impact shake helper
    const addShake = (hitT, amp) => {
      const dt = localT - hitT;
      if (dt >= 0 && dt < 0.38) {
        const decay = Math.exp(-dt * 11.0);
        shakeX += Math.sin(dt * 68) * amp * decay;
        shakeY += Math.cos(dt * 54) * (amp * 0.65) * decay;
      }
    };
    if (item.index === 0) addShake(0.16, 9);
    if (arch === "collision") addShake(0.42, 16);
    if (arch === "compare_stamp") addShake(Math.max(0.45, speakSpan * 0.42), 12);

    const driftX = Math.sin(prog * Math.PI) * (item.index % 2 === 0 ? 7 : -7);
    const driftY = (prog - 0.5) * -16;

    const bgLayer = root.querySelector("[data-v3-bg]");
    const stageEl = root.querySelector("[data-v3-stage]");
    const fgLayer = root.querySelector("[data-v3-fg]");
    if (bgLayer) {
      bgLayer.style.transform = "translate3d(" + (driftX * 0.35 + shakeX * 0.25).toFixed(1) + "px," + (driftY * 0.35 + shakeY * 0.25).toFixed(1) + "px,0) scale(" + (1.0 + 0.03 * prog).toFixed(4) + ")";
    }
    const heroBox = root.querySelector("[data-v3-hero]");
    if (heroBox) {
      const entP = item.index === 0 && localT < 0.03 ? 1.0 : easeOutBack(Math.sqrt(clamp01((localT + 0.04) / 0.42)));
      const entScale = item.index === 0 && localT < 0.03 ? 1.0 : (0.60 + 0.40 * entP);
      const entRot = item.index === 0 && localT < 0.03 ? 0 : ((1 - clamp01(localT / 0.38)) * (item.index % 2 === 0 ? -3.2 : 3.2));
      const beat2Boost = (beats.length >= 2 && localT >= beats[1].t_local)
        ? 0.032 * easeOutBack(clamp01((localT - beats[1].t_local) / 0.38))
        : 0;
      const heroScale = Math.min(1.06, entScale * (1.0 + 0.022 * prog + beat2Boost));
      // All camera movement, including scene transitions, affects only the hero layer.
      // The headline is a sibling on a stationary stage and never scales or drifts.
      const trn = transition || { x: 0, y: 0, scale: 1 };
      const hx = driftX + shakeX + (trn.x || 0) * 0.18;
      const hy = driftY + shakeY + (trn.y || 0);
      const hs = heroScale * pushScale * (trn.scale || 1);
      heroBox.style.transform = "translate3d(" + hx.toFixed(1) + "px," + hy.toFixed(1) + "px,0) scale(" + hs.toFixed(4) + ") rotate(" + (entRot + beatTilt).toFixed(2) + "deg)";
      heroBox.style.filter = trn.blur > 0.3 ? "blur(" + trn.blur.toFixed(1) + "px)" : "none";
    }
    if (stageEl) stageEl.style.transform = "none";
    if (fgLayer) {
      fgLayer.style.transform = "translate3d(" + (driftX * 1.65 + shakeX * 1.2).toFixed(1) + "px," + (driftY * 1.65 + shakeY * 1.2).toFixed(1) + "px,0)";
    }

    // Badge & subtitle generic reveal
    const badgeEl = root.querySelector("[data-v3=badge]");
    if (badgeEl) {
      const a = easeOutBack(clamp01((localT + 0.06) / 0.26));
      badgeEl.style.opacity = clamp01((localT + 0.08) / 0.16).toFixed(3);
      badgeEl.style.transform = "translateY(" + ((1 - a) * 18).toFixed(1) + "px)";
    }
    const subEl = root.querySelector("[data-v3=sub]");
    if (subEl) {
      const sd = item.index === 0 ? 0.12 : 0.04;
      const a = easeOutCubic(clamp01((localT - sd) / 0.32));
      subEl.style.opacity = (item.index === 0 ? Math.max(0.85, a) : a).toFixed(3);
      subEl.style.transform = "translateY(" + ((1 - a) * 26).toFixed(1) + "px)";
    }

    // Archetype-specific choreography
    if (arch === "collision") {
      const cl = root.querySelector("[data-v3=col_l]");
      const cr = root.querySelector("[data-v3=col_r]");
      const ko = root.querySelector("[data-v3=col_ko]");
      const sh = root.querySelector("[data-v3=col_shock]");
      const pIn = easeOutExpo(clamp01((localT + 0.05) / 0.44));
      const recoil = localT > 0.42 ? Math.sin(clamp01((localT - 0.42) / 0.35) * Math.PI) * 24 : 0;
      if (cl) cl.style.transform = "translateX(" + (-(1 - pIn) * 120 - recoil).toFixed(1) + "px) rotate(" + (-8 + 6 * pIn).toFixed(1) + "deg)";
      if (cr) cr.style.transform = "translateX(" + ((1 - pIn) * 120 + recoil).toFixed(1) + "px) rotate(" + (8 - 6 * pIn).toFixed(1) + "deg)";
      if (ko) {
        const kp = easeOutBack(clamp01((localT - 0.38) / 0.26));
        ko.style.opacity = clamp01((localT - 0.36) / 0.10).toFixed(3);
        ko.style.transform = "scale(" + (0.35 + 0.65 * kp).toFixed(3) + ") rotate(-6deg)";
      }
      if (sh) {
        const sp = clamp01((localT - 0.40) / 0.55);
        sh.style.opacity = (sp > 0 && sp < 1 ? (1 - sp) * 0.85 : 0).toFixed(3);
        sh.style.transform = "scale(" + (0.3 + sp * 2.2).toFixed(3) + ")";
      }
    } else if (arch === "counter") {
      const wrap = root.querySelector(".v3-arch-counter");
      const targetRaw = (wrap && wrap.getAttribute("data-target")) || "";
      const targetNum = Number(targetRaw);
      const cp = easeOutExpo(clamp01(localT / Math.min(1.05, item.dur * 0.45)));
      const curNum = isNaN(targetNum) ? 0 : (Number.isInteger(targetNum) ? Math.round(targetNum * cp) : (targetNum * cp));
      const curStr = isNaN(targetNum) ? targetRaw : (Number.isInteger(targetNum) ? String(curNum).padStart(targetRaw.length, "0") : curNum.toFixed(1));
      const numEls = root.querySelectorAll("[data-flap-num]");
      numEls.forEach((el, idx) => {
        const ch = idx < curStr.length ? curStr[idx] : targetRaw[idx] || "0";
        el.textContent = cp >= 0.99 ? (targetRaw[idx] || ch) : ch;
      });
      const deck = root.querySelector("[data-v3=counter_deck]");
      if (deck) {
        const a = easeOutBack(clamp01((localT + 0.05) / 0.35));
        deck.style.transform = "perspective(900px) rotateX(" + ((1 - a) * 26).toFixed(1) + "deg) scale(" + (0.86 + 0.14 * a).toFixed(3) + ")";
      }
    } else if (arch === "podium") {
      const cols = root.querySelectorAll("[data-pod]");
      const nc = Math.max(1, cols.length);
      cols.forEach((col, idx) => {
        const revT = (idx * speakSpan) / (nc + 0.4);
        const a = easeOutBack(clamp01((speakLocal - revT + 0.15) / 0.32));
        const op = idx === 0 ? Math.max(0.9, clamp01((localT + 0.1) / 0.2)) : clamp01((speakLocal - revT + 0.12) / 0.18);
        col.style.opacity = op.toFixed(3);
        col.style.transform = "translateY(" + ((1 - a) * 90).toFixed(1) + "px)";
      });
      const crown = root.querySelector("[data-v3=pod_crown]");
      if (crown) {
        const a = easeOutBack(clamp01((localT - 0.1) / 0.36));
        crown.style.transform = "translateY(" + (Math.sin(localT * 3.5) * 6).toFixed(1) + "px) scale(" + (0.7 + 0.3 * a).toFixed(3) + ")";
      }
    } else if (arch === "phone") {
      const shell = root.querySelector("[data-v3=phone_shell]");
      if (shell) {
        const a = easeOutExpo(clamp01((localT + 0.05) / 0.48));
        const rotY = -10 + 10 * a + Math.sin(prog * Math.PI) * 4;
        shell.style.transform = "perspective(1100px) rotateY(" + rotY.toFixed(2) + "deg) rotateX(" + ((1 - a) * 14).toFixed(1) + "deg) translateY(" + ((1 - a) * 70).toFixed(1) + "px)";
      }
      const bubbles = root.querySelectorAll("[data-ph-b]");
      const nb = Math.max(1, bubbles.length);
      bubbles.forEach((b, idx) => {
        const revT = (idx * speakSpan) / (nb + 0.5);
        const a = easeOutBack(clamp01((speakLocal - revT + 0.15) / 0.28));
        b.style.opacity = clamp01((speakLocal - revT + 0.14) / 0.16).toFixed(3);
        b.style.transform = "translateY(" + ((1 - a) * 28).toFixed(1) + "px) scale(" + (0.9 + 0.1 * a).toFixed(3) + ")";
      });
      const btn = root.querySelector("[data-v3=phone_btn]");
      if (btn) {
        const pulse = 1 + 0.035 * Math.sin(localT * 5.2);
        btn.style.transform = "scale(" + pulse.toFixed(3) + ")";
      }
    } else if (arch === "flow") {
      const nodes = root.querySelectorAll("[data-flow-n]");
      const conns = root.querySelectorAll("[data-flow-c]");
      const nn = Math.max(1, nodes.length);
      nodes.forEach((nd, idx) => {
        const revT = (idx * speakSpan) / (nn + 0.2);
        const a = easeOutBack(clamp01((speakLocal - revT + 0.18) / 0.30));
        nd.style.opacity = (idx === 0 ? 1 : clamp01((speakLocal - revT + 0.15) / 0.18)).toFixed(3);
        nd.style.transform = "translateY(" + ((1 - a) * 44).toFixed(1) + "px) scale(" + (0.92 + 0.08 * a).toFixed(3) + ")";
        if (speakLocal >= revT + 0.10) nd.classList.add("active");
        else nd.classList.remove("active");
      });
      conns.forEach((cn, idx) => {
        const revT = ((idx + 0.45) * speakSpan) / (nn + 0.2);
        const p = easeOutCubic(clamp01((speakLocal - revT) / 0.28));
        const path = cn.querySelector("path");
        const dot = cn.querySelector("circle");
        if (path) path.style.strokeDashoffset = (56 * (1 - p)).toFixed(1);
        if (dot) {
          dot.setAttribute("cy", (6 + 44 * ((localT * 1.4 + idx * 0.3) % 1)).toFixed(1));
          dot.style.opacity = p.toFixed(2);
        }
      });
    } else if (arch === "compare_stamp") {
      const badEl = root.querySelector("[data-v3=cmp_bad]");
      const goodEl = root.querySelector("[data-v3=cmp_good]");
      const vsEl = root.querySelector("[data-v3=cmp_vs]");
      const sx = root.querySelector("[data-v3=stamp_x]");
      const sok = root.querySelector("[data-v3=stamp_ok]");
      const beat2 = Math.max(0.45, speakSpan * 0.40);
      const a1 = easeOutExpo(clamp01((localT + 0.06) / 0.30));
      const a2 = easeOutExpo(clamp01((speakLocal - beat2) / 0.32));
      if (badEl) {
        const settle = easeInOutQuart(clamp01((speakLocal - beat2) / 0.32));
        badEl.style.minHeight = (330 + 150 * (1 - settle)).toFixed(1) + "px";
        badEl.style.opacity = Math.max(0.85, a1).toFixed(3);
        badEl.style.transform = "translateX(" + ((1 - a1) * 70).toFixed(1) + "px)";
      }
      if (sx) {
        const sp = easeOutBack(clamp01((localT - 0.18) / 0.22));
        sx.style.opacity = clamp01((localT - 0.16) / 0.10).toFixed(3);
        sx.style.transform = "scale(" + (1.8 - 0.8 * sp).toFixed(3) + ") rotate(-8deg)";
      }
      if (vsEl) {
        const vp = easeOutBack(clamp01((speakLocal - beat2 + 0.18) / 0.24));
        vsEl.style.opacity = clamp01((speakLocal - beat2 + 0.18) / 0.14).toFixed(3);
        vsEl.style.transform = "scale(" + (0.4 + 0.6 * vp).toFixed(3) + ")";
      }
      if (goodEl) {
        goodEl.style.opacity = clamp01((speakLocal - beat2) / 0.18).toFixed(3);
        goodEl.style.transform = "translateX(" + ((1 - a2) * -70).toFixed(1) + "px)";
      }
      if (sok) {
        const sp2 = easeOutBack(clamp01((speakLocal - beat2 - 0.05) / 0.24));
        sok.style.opacity = clamp01((speakLocal - beat2 - 0.05) / 0.10).toFixed(3);
        sok.style.transform = "scale(" + (1.9 - 0.9 * sp2).toFixed(3) + ") rotate(6deg)";
      }
    } else if (arch === "meter_ring") {
      const wrap = root.querySelector(".v3-arch-meter");
      const targetRaw = (wrap && wrap.getAttribute("data-target")) || "";
      const sfx = (wrap && wrap.getAttribute("data-suffix")) || "";
      const pct = Number((wrap && wrap.getAttribute("data-pct")) || 0.78);
      const cp = easeOutExpo(clamp01(localT / Math.min(1.1, item.dur * 0.48)));
      const arc = root.querySelector("#v3-meter-arc");
      if (arc) {
        const circ = 2 * Math.PI * 154;
        arc.style.strokeDashoffset = (circ * (1 - pct * cp)).toFixed(1);
      }
      const valEl = root.querySelector("#v3-meter-val");
      const targetNum = Number(targetRaw);
      if (valEl && targetRaw !== "" && !isNaN(targetNum)) {
        const shown = cp >= 0.99 ? targetRaw : (Number.isInteger(targetNum) ? String(Math.round(targetNum * cp)) : (targetNum * cp).toFixed(1));
        valEl.textContent = shown + sfx;
      }
    } else if (arch === "checklist") {
      const rows = root.querySelectorAll("[data-v3-chk]");
      const nr = Math.max(1, rows.length);
      rows.forEach((row, idx) => {
        const revT = (idx * speakSpan) / (nr + 0.2);
        const a = easeOutBack(clamp01((speakLocal - revT + 0.15) / 0.28));
        row.style.opacity = (idx === 0 ? 1 : clamp01((speakLocal - revT + 0.14) / 0.16)).toFixed(3);
        row.style.transform = "translateX(" + ((1 - a) * 56).toFixed(1) + "px)";
        if (speakLocal >= revT + 0.12) row.classList.add("done");
        else row.classList.remove("done");
      });
    } else if (arch === "cta_profile") {
      const card = root.querySelector("[data-v3=cta_card]");
      const cursor = root.querySelector("[data-v3=cta_cursor]");
      const fBtn = root.querySelector("[data-v3=follow_btn]");
      const fTxt = root.querySelector("[data-v3=follow_txt]");
      const fRip = root.querySelector("[data-v3=follow_ripple]");
      if (card) {
        const a = easeOutBack(clamp01((localT + 0.04) / 0.30));
        card.style.transform = "scale(" + (0.90 + 0.10 * a).toFixed(3) + ")";
      }
      const clickT = Math.min(item.dur * 0.48, 0.95);
      const moveP = easeInOutQuart(clamp01((localT - 0.12) / Math.max(0.25, clickT - 0.12)));
      const clicked = localT >= clickT;
      if (cursor) {
        // Move cursor smoothly from bottom-right onto the Follow button (left side in RTL header)
        const cx = 320 - moveP * 560;
        const cy = 260 - moveP * 235;
        const press = (localT >= clickT - 0.04 && localT <= clickT + 0.12) ? 0.84 : 1.0;
        cursor.style.opacity = clamp01((localT - 0.06) / 0.14).toFixed(3);
        cursor.style.transform = "translate3d(" + cx.toFixed(1) + "px," + cy.toFixed(1) + "px,0) scale(" + press.toFixed(2) + ")";
      }
      if (fBtn && fTxt) {
        if (clicked) {
          fBtn.classList.add("followed");
          fTxt.textContent = "تمت المتابعة ✓";
        } else {
          fBtn.classList.remove("followed");
          fTxt.textContent = "متابعة";
        }
      }
      if (fRip) {
        const rp = clamp01((localT - clickT) / 0.48);
        fRip.style.opacity = (rp > 0 && rp < 1 ? (1 - rp) * 0.9 : 0).toFixed(3);
        fRip.style.transform = "scale(" + (0.8 + rp * 1.9).toFixed(3) + ")";
      }
    } else {
      // step_tile
      const tile = root.querySelector("[data-v3=hero_tile]");
      if (tile) {
        const a = easeOutBack(clamp01((localT + 0.05) / 0.40));
        const rx = 12 - 3 * a + Math.sin(localT * 1.8) * 3.0;
        const ry = -6 + Math.cos(localT * 1.4) * 4.5;
        tile.style.transform = "perspective(950px) rotateX(" + rx.toFixed(2) + "deg) rotateY(" + ry.toFixed(2) + "deg) scale(" + (0.86 + 0.14 * a).toFixed(3) + ")";
      }
    }
    containHero(root);
  }

  function buildV3Events(timeline) {
    const ev = [];
    for (let i = 0; i < timeline.length; i++) {
      const item = timeline[i];
      const sc = item.sc;
      const plan = sc._scene_plan || {};
      const arch = resolveArchetype(sc, plan);
      const tr = item.transition;
      const speakSpan = Math.max(0.5, item.speakEnd - item.speakStart);

      if (i === 0) {
        ev.push({ k: "hook_riser", t: 0.0, d: 0.36 });
        ev.push({ k: "sonic_logo", t: 0.02 });
        ev.push({ k: "hit", t: 0.16 });
      } else {
        if (tr === "flash" || tr === "glitch") {
          ev.push({ k: "flash", t: Math.max(0, item.start - 0.04) });
        } else {
          ev.push({ k: "whoosh", t: Math.max(0, item.start - 0.06), dir: i % 2 === 0 ? 1 : -1 });
        }
      }

      if (arch === "collision") {
        ev.push({ k: "whoosh", t: item.start + 0.10, dir: -1 });
        ev.push({ k: "hit", t: item.start + 0.42 });
      } else if (arch === "counter") {
        for (let k = 0; k < 5; k++) {
          ev.push({ k: "tick", t: item.start + 0.12 + k * 0.13 });
        }
        ev.push({ k: "stat_boom", t: item.start + 0.78 });
      } else if (arch === "meter_ring") {
        ev.push({ k: "riser", t: item.start + 0.08, d: 0.45 });
        ev.push({ k: "tick", t: item.start + 0.35 });
        ev.push({ k: "stat_boom", t: item.start + 0.65 });
      } else if (arch === "compare_stamp") {
        ev.push({ k: "pop", t: item.start + 0.18, pan: -0.25 });
        ev.push({ k: "hit", t: item.speakStart + Math.max(0.45, speakSpan * 0.40) });
      } else if (arch === "checklist" || arch === "podium" || arch === "flow") {
        const count = (Array.isArray(sc.items) && sc.items.length) ? sc.items.length : 3;
        for (let k = 0; k < Math.min(4, count); k++) {
          const revT = item.speakStart + (k * speakSpan) / Math.max(1, count);
          ev.push({ k: "pop", t: Math.min(item.end - 0.18, revT), pan: k % 2 === 0 ? -0.18 : 0.18 });
        }
      } else if (arch === "phone") {
        ev.push({ k: "pop", t: item.start + 0.22, pan: 0.15 });
        ev.push({ k: "click", t: Math.min(item.end - 0.2, item.start + 0.85), pan: 0.0 });
      } else if (arch === "cta_profile") {
        ev.push({ k: "cta", t: item.start + 0.04 });
        const clickT = item.start + Math.min(item.dur * 0.48, 0.95);
        ev.push({ k: "whoosh", t: Math.max(item.start + 0.12, clickT - 0.28), dir: -1 });
        ev.push({ k: "click", t: clickT, pan: -0.1 });
        ev.push({ k: "pop", t: clickT + 0.06, pan: 0.1 });
      } else {
        ev.push({ k: "pop", t: item.start + 0.22, pan: 0.08 });
      }

      // Beat 2 subtle accent SFX on longer scenes
      if (plan.beats && plan.beats.length >= 2) {
        const bt = item.start + Number(plan.beats[1].t_local || 2.3);
        if (bt < item.end - 0.25) ev.push({ k: "pop", t: bt, pan: -0.12 });
      }
    }
    return ev;
  }

  function renderBidiCaptionHTML(words, t, anim) {
    const tokens = [];
    let activeWordText = "";
    for (let i = 0; i < words.length; i++) {
      const w = words[i];
      const isAct = t >= w.start && t <= w.end + 0.04;
      const isSpoken = t > w.end + 0.04;
      if (anim === "typewriter" && !isAct && !isSpoken && i > 0) continue;

      let cls = "cap-word";
      let sty = "";
      if (isAct) {
        activeWordText = w.text;
        cls += " active";
        const wp = clamp01((t - w.start) / Math.max(0.08, w.end - w.start));
        if (anim === "word_pop") {
          const sc = 0.86 + 0.24 * easeOutBack(Math.min(1, wp * 2.6));
          sty = ' style="transform:scale(' + sc.toFixed(3) + ')"';
        } else if (anim === "karaoke") {
          const sc = 1.0 + 0.14 * Math.sin(Math.min(1, wp * 2.4) * Math.PI * 0.5);
          const ly = -5.0 * Math.sin(Math.min(1, wp * 2.4) * Math.PI * 0.5);
          sty = ' style="transform:translateY(' + ly.toFixed(1) + 'px) scale(' + sc.toFixed(3) + ')"';
        }
      } else if (isSpoken) {
        cls += " spoken";
      }
      tokens.push({
        latin: isLatinToken(w.text),
        html: '<span class="' + cls + '"' + sty + ">" + esc(w.text) + "</span>",
      });
    }

    // Group consecutive Latin tokens in a dir="ltr" inline-flex span so English phrases never reverse in RTL!
    let out = "";
    let i = 0;
    while (i < tokens.length) {
      if (tokens[i].latin) {
        let run = "";
        while (i < tokens.length && tokens[i].latin) {
          run += tokens[i].html;
          i++;
        }
        out += '<span class="cap-ltr-run" dir="ltr">' + run + "</span>";
      } else {
        out += tokens[i].html;
        i++;
      }
    }
    if (anim === "typewriter") {
      const blink = Math.floor(t * 5) % 2 === 0 ? 1 : 0.2;
      out += '<span class="tw-cursor" style="opacity:' + blink + '"></span>';
    }
    return { html: out, activeWordText };
  }

  window.RMV3 = {
    buildArchetypeDOM,
    extractExactNumber,
    animateScene,
    buildV3Events,
    renderBidiCaptionHTML,
    collectTextSafetyBoxes,
  };
})();

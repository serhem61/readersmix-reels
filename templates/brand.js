/* Readers Mix — Centralized Brand Helpers & Layout QC (v2) */
(function () {
  const BRAND = {
    name: 'READERS MIX',
    handle: '@readersmix',
    site: 'readersmix.com',
    logoPath: '../lib/readersmix-logo.svg',
    colors: {
      green: '#7FE35A',
      greenMid: '#5EC93B',
      greenDark: '#4BB42A',
      greenGlow: 'rgba(127,227,90,.55)',
      greenSoft: 'rgba(127,227,90,.18)',
      bgTop: '#15311B',
      bgMid: '#0B1A0E',
      bgDeep: '#050805',
      cardBg: 'rgba(11,26,14,.93)',
      chalk: '#EAF3E6',
      ink: '#07140A',
      neg: '#AEB9AE',
      gold: '#7FE35A',
      grey: '#AEB9AE',
      dim: '#C9D6C9',
    },
    fonts: {
      head: 'Ca',
      body: 'Pp',
      latin: 'Mo',
    },
    safe: {
      top: 250,
      bottom: 1540,
      left: 40,
      right: 1040,
      iconLeft: 970,
      iconTop: 950,
    },
    logoImg: null,
  };

  // Preload the canonical SVG logo from lib/readersmix-logo.svg
  const _img = new Image();
  _img.src = BRAND.logoPath;
  const logoReady = new Promise((resolve) => {
    _img.onload = () => { BRAND.logoImg = _img; resolve(); };
    _img.onerror = () => resolve();
  });

  BRAND.ready = function (extraFonts) {
    const baseFonts = [
      document.fonts.load('800 64px Ca'),
      document.fonts.load('700 48px Ca'),
      document.fonts.load('600 44px Pp'),
      document.fonts.load('700 44px Pp'),
      document.fonts.load('800 44px Pp'),
      document.fonts.load('700 30px Mo'),
      document.fonts.load('600 42px Mo'),
      document.fonts.load('500 42px Mo'),
    ];
    return Promise.all([...baseFonts, ...(extraFonts || []), logoReady, document.fonts.ready]);
  };

  BRAND.safeText = function (v, fallback = '') {
    if (v === undefined || v === null) return fallback;
    const s = String(v);
    if (s === 'undefined' || s === 'NaN') return fallback;
    return s;
  };

  // Official flat logo color; all other brand palette colors remain unchanged.
  BRAND.logoColor = '#62A939';
  const logoArcs = [[23.197, 9.097], [41.796, 9.076]];

  BRAND.logoSVG = function (color) {
    if (!color || color === 'brand') {
      return '<img src="' + BRAND.logoPath + '" alt="Readers Mix" style="width:100%;height:100%;display:block">';
    }
    // Explicit monochrome variants preserve contrast on legacy bright backgrounds.
    const point = (r, a) => [50 + r * Math.cos(a * Math.PI / 180), 52 + r * Math.sin(a * Math.PI / 180)].map(v => v.toFixed(3)).join(' ');
    const arcs = logoArcs.map(([r, w]) => '<path d="M ' + point(r, 120.15) + ' A ' + r + ' ' + r + ' 0 1 1 ' + point(r, 59.85) + '" fill="none" stroke-width="' + w + '" stroke-linecap="butt"/>').join('');
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><g stroke="' + color + '"><circle cx="50" cy="52" r="9.2" fill="' + color + '" stroke="none"/>' + arcs + '</g></svg>';
  };

  BRAND.drawLogo = function (ctx, x, y, size, fill) {
    const custom = fill && fill !== 'brand';
    if (!custom && BRAND.logoImg) {
      ctx.drawImage(BRAND.logoImg, x - size / 2, y - size / 2, size, size);
      return;
    }
    const s = size / 100;
    ctx.save();
    ctx.translate(x, y + 2 * s);
    ctx.scale(s, s);
    ctx.fillStyle = custom ? fill : BRAND.logoColor;
    ctx.strokeStyle = custom ? fill : BRAND.logoColor;
    ctx.beginPath();
    ctx.arc(0, 0, 9.2, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineCap = 'butt';
    for (const [r, w] of logoArcs) {
      ctx.lineWidth = w;
      ctx.beginPath();
      ctx.arc(0, 0, r, 120.15 * Math.PI / 180, 419.85 * Math.PI / 180);
      ctx.stroke();
    }
    ctx.restore();
  };

  let _bgFrame = 0;
  BRAND.drawBg = function (ctx, dots = true, tSec = null) {
    const t = tSec !== null ? tSec : (_bgFrame++ / 60);
    const gx = 540 + Math.sin(t * 0.6) * 140;
    const gy = 720 + Math.cos(t * 0.45) * 120;
    const g = ctx.createRadialGradient(gx, gy, 40, 540, 760, 1280);
    g.addColorStop(0, '#1B3E22');
    g.addColorStop(0.48, BRAND.colors.bgMid);
    g.addColorStop(1, BRAND.colors.bgDeep);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 1080, 1920);
    if (dots) {
      ctx.fillStyle = 'rgba(234,243,230,.05)';
      for (let x = 27; x < 1080; x += 54) {
        for (let y = 27; y < 1920; y += 54) {
          ctx.fillRect(x, y, 3, 3);
        }
      }
    }
    // Subtle floating brand-green bokeh particles for depth
    ctx.save();
    for (let i = 0; i < 18; i++) {
      const px = ((i * 197 + t * (14 + (i % 5) * 6)) % 1080 + 1080) % 1080;
      const py = ((i * 313 - t * (18 + (i % 4) * 7)) % 1920 + 1920) % 1920;
      const r = 2 + (i % 4) * 1.4;
      ctx.fillStyle = 'rgba(127,227,90,' + (0.08 + 0.06 * Math.sin(t * 2 + i)).toFixed(3) + ')';
      ctx.beginPath();
      ctx.arc(px, py, r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  };

  // RTL progress bar (fills right-to-left for Arabic) + brand logo watermark
  BRAND.drawChrome = function (ctx, t, dur) {
    const p = Math.max(0, Math.min(1, dur > 0 ? t / dur : 0));
    BRAND.drawLogo(ctx, 98, 316, 62, 'brand');
    ctx.fillStyle = 'rgba(234,243,230,.16)';
    ctx.beginPath();
    ctx.roundRect(60, 260, 960, 7, 4);
    ctx.fill();
    const w = 960 * p;
    if (w > 0.5) {
      ctx.fillStyle = BRAND.colors.green;
      ctx.beginPath();
      ctx.roundRect(60 + (960 - w), 260, w, 7, 4);
      ctx.fill();
    }
  };

  BRAND.drawEndCard = function (ctx, t, endT) {
    const e = Math.max(0, Math.min(1, (t - endT) / 0.4));
    if (e <= 0) return;
    ctx.save();
    ctx.globalAlpha = e;
    const g = ctx.createRadialGradient(540, 760, 30, 540, 760, 1250);
    g.addColorStop(0, BRAND.colors.bgTop);
    g.addColorStop(0.58, BRAND.colors.bgMid);
    g.addColorStop(1, BRAND.colors.bgDeep);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 1080, 1920);
    ctx.save();
    ctx.shadowColor = 'rgba(127,227,90,.65)';
    ctx.shadowBlur = 48;
    BRAND.drawLogo(ctx, 540, 740, 420, 'brand');
    ctx.restore();
    ctx.font = '700 76px Mo';
    ctx.letterSpacing = '16px';
    ctx.direction = 'ltr';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = BRAND.colors.chalk;
    ctx.fillText(BRAND.name, 556, 1080);
    ctx.font = '500 42px Mo';
    ctx.letterSpacing = '0px';
    ctx.fillStyle = 'rgba(234,243,230,.78)';
    ctx.fillText(BRAND.handle, 540, 1158);
    ctx.font = '700 44px Mo';
    ctx.fillStyle = BRAND.colors.green;
    ctx.fillText(BRAND.site, 540, 1232);
    ctx.restore();
    if (e > 0.5) {
      BRAND.recordBox('end-brand', 200, 1010, 680, 85, BRAND.name);
      BRAND.recordBox('end-handle', 340, 1120, 400, 52, BRAND.handle);
      BRAND.recordBox('end-site', 310, 1190, 460, 56, BRAND.site);
    }
  };

  // Word-wrap + auto-fit helper with minimum font size
  BRAND.wrapLines = function (ctx, str, size, maxW, fontFamily, wt) {
    const clean = BRAND.safeText(str).trim();
    if (!clean) return [];
    // Measure with the same RTL direction the templates use when drawing Arabic text.
    ctx.direction = 'rtl';
    ctx.font = `${wt} ${size}px ${fontFamily}`;
    const paragraphs = clean.split('\n');
    const lines = [];
    for (const para of paragraphs) {
      const ws = para.trim().split(/\s+/).filter(Boolean);
      let cur = '';
      for (const w of ws) {
        const test = cur ? cur + ' ' + w : w;
        if (ctx.measureText(test).width > maxW && cur) {
          lines.push(cur);
          cur = w;
        } else {
          cur = test;
        }
      }
      if (cur) lines.push(cur);
    }
    return lines;
  };

  BRAND.fitText = function (ctx, str, maxW, startSize, minSize, fontFamily, wt, maxLines) {
    const fam = fontFamily || BRAND.fonts.body;
    const weight = wt || 700;
    const limitLines = maxLines || 4;
    let size = startSize;
    ctx.direction = 'rtl';
    let lines = BRAND.wrapLines(ctx, str, size, maxW, fam, weight);
    while (size > minSize) {
      ctx.font = `${weight} ${size}px ${fam}`;
      const widest = lines.reduce((m, l) => Math.max(m, ctx.measureText(l).width), 0);
      if (widest <= maxW && lines.length <= limitLines) break;
      size = Math.max(minSize, size - 2);
      lines = BRAND.wrapLines(ctx, str, size, maxW, fam, weight);
    }
    ctx.font = `${weight} ${size}px ${fam}`;
    const widest = lines.reduce((m, l) => Math.max(m, ctx.measureText(l).width), 0);
    return { size, lines, widest };
  };

  // Layout QC box tracking
  window.__LAYOUT_BOXES__ = [];
  BRAND.resetBoxes = function () {
    window.__LAYOUT_BOXES__ = [];
  };
  BRAND.recordBox = function (label, x, y, w, h, text) {
    window.__LAYOUT_BOXES__.push({
      label: String(label),
      x: Math.round(x * 10) / 10,
      y: Math.round(y * 10) / 10,
      w: Math.round(w * 10) / 10,
      h: Math.round(h * 10) / 10,
      text: text === undefined || text === null ? '' : String(text),
    });
  };

  window.BRAND = BRAND;
})();

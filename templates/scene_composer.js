// Deterministic multi-object compositions. No model-provided SVG or executable code.
(function(global) {
  "use strict";
  const clamp = v => Math.max(0, Math.min(1, v));
  const ease = v => { v = clamp(v); return v*v*(3-2*v); };
  const f = v => Number(v).toFixed(3);
  function icon(name,x,y,size,color) {
    return global.RMTabler.render(name,x,y,size,color);
  }
  function card(x,y,w,h,body,opacity=1) {
    return '<g transform="translate('+x+','+y+')" opacity="'+f(opacity)+'"><rect width="'+w+'" height="'+h+'" rx="22" fill="#0B1A0E" stroke="#AEB9AE" stroke-width="3"/>'+body+'</g>';
  }
  // Ideal pendulum: theta'' = -sin(theta), dimensionless time. A fixed-step
  // RK4 table is reused for arbitrary frame seeks. Illustrative playback speed,
  // not measured duration, mass, amplitude or period.
  const pendulum = (() => {
    let a=.72, v=0;
    const h=.025, rows=[[a,v]];
    for(let i=0;i<600;i++){
      const k1a=v, k1v=-Math.sin(a);
      const k2a=v+h*k1v/2, k2v=-Math.sin(a+h*k1a/2);
      const k3a=v+h*k2v/2, k3v=-Math.sin(a+h*k2a/2);
      const k4a=v+h*k3v, k4v=-Math.sin(a+h*k3a);
      a+=h*(k1a+2*k2a+2*k3a+k4a)/6;
      v+=h*(k1v+2*k2v+2*k3v+k4v)/6;
      rows.push([a,v]);
    }
    return rows;
  })();
  function pendulumState(p){
    const k=clamp(p)*(pendulum.length-1), i=Math.floor(k);
    const a=pendulum[i], b=pendulum[Math.min(i+1,pendulum.length-1)];
    return [a[0]+(b[0]-a[0])*(k-i),a[1]+(b[1]-a[1])*(k-i)];
  }
  // The map paths use Natural Earth's lon/-lat coordinates scaled by 1.55.
  // Pan only the viewport, leaving the land paths mounted across seeks.
  function focusMap(slot, steps, t) {
    const viewport = slot.querySelector("[data-map-window]");
    if (!viewport) return;
    let x = 320, y = 320, zoom = 1;
    for (const step of steps) {
      if (t <= step.start) break;
      const u = ease((t-step.start)/Math.min(.65, step.end-step.start));
      x += (320 + 1.55*step.lon - x)*u;
      y += (320 - 1.55*step.lat - y)*u;
      zoom += (1.85-zoom)*u;
    }
    const w = 564/zoom, h = 300/zoom;
    const left = Math.max(38, Math.min(602-w, x-w/2));
    const top = Math.max(170, Math.min(470-h, y-h/2));
    viewport.setAttribute("viewBox", [left,top,w,h].map(f).join(" "));
  }

  function cube(p, steps, t){
    const a=.5+p*Math.PI*2, b=.36;
    const verts=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]];
    const points=verts.map(([x,y,z])=>{
      const X=x*Math.cos(a)+z*Math.sin(a), Z=-x*Math.sin(a)+z*Math.cos(a);
      const Y=y*Math.cos(b)-Z*Math.sin(b), D=y*Math.sin(b)+Z*Math.cos(b);
      const k=5/(5-D);
      return [320+X*130*k,310+Y*130*k,D];
    });
    const faces=[[0,1,2,3],[4,5,6,7],[0,4,7,3],[1,5,6,2],[0,1,5,4],[3,2,6,7]];
    const colors=["#15311B","#4BB42A","#5EC93B","#15311B","#7FE35A","#AEB9AE"];
    const solid = faces.map((ids,i)=>({ids,i,z:ids.reduce((s,j)=>s+points[j][2],0)/4})).sort((a,b)=>a.z-b.z)
      .map(({ids,i})=>'<polygon points="'+ids.map(j=>f(points[j][0])+','+f(points[j][1])).join(" ")+'" fill="'+colors[i]+'" stroke="#EAF3E6" stroke-width="3" stroke-linejoin="round"/>').join("");
    if (!steps?.length) return solid;
    const progress = part => {
      const s = steps.find(step => step.part === part);
      return s ? ease((t-s.start)/Math.min(.5,s.end-s.start)) : 0;
    };
    const edges = new Set();
    for (const face of faces) face.forEach((a,i) => {
      const b = face[(i+1)%face.length];
      edges.add(Math.min(a,b)*points.length + Math.max(a,b));
    });
    const lines = [...edges].map(key => {
      const a = points[Math.floor(key/points.length)], b = points[key%points.length];
      return `<line pathLength="1" x1="${f(a[0])}" y1="${f(a[1])}" x2="${f(b[0])}" y2="${f(b[1])}"/>`;
    }).join("");
    const dots = points.map(([x,y]) => `<circle cx="${f(x)}" cy="${f(y)}" r="9"/>`).join("");
    return `<g data-build="faces" opacity="${f(.22+.78*progress("faces"))}">${solid}</g>
      <g fill="none" stroke="#EAF3E6" stroke-width="3" opacity=".55">${lines}</g>
      <g data-build="edges" stroke="#7FE35A" stroke-width="6" stroke-dasharray="1" stroke-dashoffset="${f(1-progress("edges"))}">${lines}</g>
      <g data-build="vertices" fill="#EAF3E6" stroke="#15311B" stroke-width="3" opacity="${f(progress("vertices"))}">${dots}</g>`;
  }
  let focusedWorld;
  const recipes = {
    // A phone interrupts a reading task; use only with explicit distraction language.
    attention_conflict(p, cue) {
      const u=cue ?? ease(p/.55);
      return '<g data-composed-scene="attention_conflict">'
        +card(54,90,532,176,icon("book",28,25,124,"#EAF3E6")+'<path d="M188 51H472 M188 88H412 M188 125H450" stroke="#AEB9AE" stroke-width="11" stroke-linecap="round"/>',1-.42*u)
        +'<path d="M320 278V'+f(278+82*u)+'" stroke="#7FE35A" stroke-width="7" stroke-dasharray="10 12"/>'
        +'<g transform="translate('+f(9*Math.sin(u*4*Math.PI)*Math.sin(u*Math.PI))+','+f(28*(1-u))+')">'
        +card(188,345,264,218,icon("device-mobile",75,30,114,"#7FE35A")+icon("x",195,15,48,"#EAF3E6"),.35+.65*u)
        +'</g></g>';
    },
    // Qualitative comparison of rereading and answering a question, without scores.
    recall_comparison(p, cue) {
      const u=cue ?? ease((p-.32)/.4);
      return '<g data-composed-scene="recall_comparison">'
        +card(330,105,252,365,icon("book",55,45,142,"#EAF3E6")+'<path d="M55 224H197 M55 258H177 M55 292H190" stroke="#AEB9AE" stroke-width="8" stroke-linecap="round"/>')
        +card(58,105,252,365,icon("cards",55,45,142,"#7FE35A")+icon(u>.5?"check":"question-mark",76,212,100,u>.5?"#7FE35A":"#EAF3E6"))
        +icon("arrow-left",275,485,90,"#7FE35A")
        +'</g>';
    },
    // Data and protection: no claim about encryption strength or guarantee.
    device_security(p, cue) {
      const u=cue ?? ease(p/.75);
      return '<g data-composed-scene="device_security">'
        +'<rect x="72" y="85" width="496" height="452" rx="38" fill="#0B1A0E" stroke="#15311B" stroke-width="5"/>'
        +icon("device-mobile",84,190,250,"#EAF3E6")
        +icon("database",350,205,155,"#AEB9AE")
        +'<path d="M280 315H'+f(280+90*u)+'" fill="none" stroke="#7FE35A" stroke-width="9" stroke-linecap="round"/>'
        +'<g transform="translate(0,'+f(36*(1-u))+')" opacity="'+f(.45+.55*u)+'">'
        +'<circle cx="320" cy="168" r="107" fill="none" stroke="#5EC93B" stroke-width="4" pathLength="1" stroke-dasharray="1" stroke-dashoffset="'+f(1-u)+'"/>'
        +icon("shield-lock",220,68,200,"#7FE35A")+'</g></g>';
    },
    // Coin transfer represents saving, not investment return or a specified amount.
    saving_wallet(p, cue) {
      const u=cue ?? ease(p/.75);
      return '<g data-composed-scene="saving_wallet">'
        +icon("wallet",130,250,380,"#EAF3E6")
        +'<path d="M320 174V'+f(174+110*u)+'" fill="none" stroke="#7FE35A" stroke-width="7" stroke-dasharray="8 12"/>'
        +'<g transform="translate(0,'+f(120*u)+')" opacity="'+f(1-.28*u)+'">'
        +icon("coins",244,42,152,"#7FE35A")+'</g></g>';
    },
    // Documents as historical evidence: no fabricated dates or events.
    historical_records(p, cue) {
      const u=cue ?? ease(p/.7);
      return '<g data-composed-scene="historical_records">'
        +'<g transform="translate(0,'+f(30*(1-u))+')">'
        +'<rect x="102" y="94" width="342" height="396" rx="20" fill="#15311B" transform="rotate(-9 273 292)"/>'
        +'<rect x="155" y="115" width="342" height="396" rx="20" fill="#EAF3E6"/>'
        +icon("book-2",251,143,140,"#15311B")
        +'<path d="M201 323H447 M201 363H416 M201 403H432 M201 443H374" stroke="#15311B" stroke-width="10" stroke-linecap="round"/>'
        +'</g><g opacity="'+f(.45+.55*u)+'">'+icon("hourglass",422,392,160,"#7FE35A")+'</g></g>';
    },
    pendulum_motion(p) {
      const a=pendulumState(p)[0], x=320+Math.sin(a)*350, y=92+Math.cos(a)*350;
      const l=320-Math.sin(.72)*350, r=320+Math.sin(.72)*350, e=92+Math.cos(.72)*350;
      return '<g data-composed-scene="pendulum_motion">'
        +'<path d="M100 92H540" stroke="#AEB9AE" stroke-width="12" stroke-linecap="round"/>'
        +'<path d="M320 92V478" stroke="#AEB9AE" stroke-width="3" stroke-dasharray="7 10" opacity=".45"/>'
        +'<path d="M'+f(l)+' '+f(e)+' A350 350 0 0 0 '+f(r)+' '+f(e)+'" stroke="#5EC93B" fill="none" stroke-width="5" stroke-dasharray="10 12"/>'
        +'<path d="M320 92L'+f(x)+' '+f(y)+'" stroke="#EAF3E6" stroke-width="9" stroke-linecap="round"/>'
        +'<circle cx="320" cy="92" r="16" fill="#7FE35A"/>'
        +'<circle cx="'+f(x)+'" cy="'+f(y)+'" r="49" fill="#7FE35A" stroke="#EAF3E6" stroke-width="4"/>'
        +'</g>';
    },
    cube_rotation(p, cue, ad, t) {
      return '<g data-composed-scene="cube_rotation">'
        +'<ellipse cx="320" cy="528" rx="200" ry="35" fill="#15311B"/>'
        +cube(ad?.["data.geometry_build"] ? p*.22 : p, ad?.["data.geometry_build"], t)+'</g>';
    },
    world_geography(p, cue, ad) {
      if (global.RMGeo && ad?.["data.map_focus"]) {
        return focusedWorld ??= '<g data-composed-scene="world_geography"><svg data-map-window="" x="38" y="170" style="width:564px;height:300px;overflow:hidden">'+global.RMGeo.render(1)+'</svg></g>';
      }
      return global.RMGeo ? '<g data-composed-scene="world_geography">'+global.RMGeo.render(cue ?? ease(p/.8))+'</g>' : "";
    }
  };
  function render(id,p,t,timing,ad) {
    if(!global.RMTabler || !Object.prototype.hasOwnProperty.call(recipes,id)) return "";
    // Sampling absolute time keeps parallel chunk boundaries and reverse seeks identical.
    let cue;
    if (Number.isFinite(t) && timing && timing.end > timing.start) {
      const span = Math.min(.7, timing.end - timing.start);
      cue = ease((t - timing.start) / span);
    }
    return recipes[id](clamp(Number(p)||0), cue, ad, t);
  }
  global.RMSceneComposer=Object.freeze({render,focusMap,names:Object.freeze(Object.keys(recipes)),pendulumState});
})(window);

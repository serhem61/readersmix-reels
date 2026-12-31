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
  const recipes = {
    // A phone interrupts a reading task; use only with explicit distraction language.
    attention_conflict(p) {
      const u=ease(p/.55);
      return '<g data-composed-scene="attention_conflict">'
        +card(54,90,532,176,icon("book",28,25,124,"#EAF3E6")+'<path d="M188 51H472 M188 88H412 M188 125H450" stroke="#AEB9AE" stroke-width="11" stroke-linecap="round"/>',1-.42*u)
        +'<path d="M320 278V'+f(278+82*u)+'" stroke="#7FE35A" stroke-width="7" stroke-dasharray="10 12"/>'
        +card(188,345,264,218,icon("device-mobile",75,30,114,"#7FE35A")+icon("x",195,15,48,"#EAF3E6"),.35+.65*u)
        +'</g>';
    },
    // Qualitative comparison of rereading and answering a question, without scores.
    recall_comparison(p) {
      const u=ease((p-.32)/.4);
      return '<g data-composed-scene="recall_comparison">'
        +card(330,105,252,365,icon("book",55,45,142,"#EAF3E6")+'<path d="M55 224H197 M55 258H177 M55 292H190" stroke="#AEB9AE" stroke-width="8" stroke-linecap="round"/>')
        +card(58,105,252,365,icon("cards",55,45,142,"#7FE35A")+icon(u>.5?"check":"question-mark",76,212,100,u>.5?"#7FE35A":"#EAF3E6"))
        +icon("arrow-left",275,485,90,"#7FE35A")
        +'</g>';
    },
    // Data and protection: no claim about encryption strength or guarantee.
    device_security(p) {
      const u=ease(p/.75);
      return '<g data-composed-scene="device_security">'
        +'<rect x="72" y="85" width="496" height="452" rx="38" fill="#0B1A0E" stroke="#15311B" stroke-width="5"/>'
        +icon("device-mobile",84,190,250,"#EAF3E6")
        +icon("database",350,205,155,"#AEB9AE")
        +'<path d="M280 315H'+f(280+90*u)+'" fill="none" stroke="#7FE35A" stroke-width="9" stroke-linecap="round"/>'
        +'<g transform="translate(0,'+f(36*(1-u))+')" opacity="'+f(.45+.55*u)+'">'
        +icon("shield-lock",220,68,200,"#7FE35A")+'</g></g>';
    },
    // Coin transfer represents saving, not investment return or a specified amount.
    saving_wallet(p) {
      const u=ease(p/.75);
      return '<g data-composed-scene="saving_wallet">'
        +icon("wallet",108,265,424,"#EAF3E6")
        +'<path d="M320 174V'+f(174+110*u)+'" fill="none" stroke="#7FE35A" stroke-width="7" stroke-dasharray="8 12"/>'
        +'<g transform="translate(0,'+f(120*u)+')" opacity="'+f(1-.28*u)+'">'
        +icon("coins",244,42,152,"#7FE35A")+'</g></g>';
    },
    // Documents as historical evidence: no fabricated dates or events.
    historical_records(p) {
      const u=ease(p/.7);
      return '<g data-composed-scene="historical_records">'
        +'<g transform="translate(0,'+f(30*(1-u))+')">'
        +'<rect x="102" y="94" width="342" height="396" rx="20" fill="#15311B" transform="rotate(-9 273 292)"/>'
        +'<rect x="155" y="115" width="342" height="396" rx="20" fill="#EAF3E6"/>'
        +icon("book-2",251,143,140,"#15311B")
        +'<path d="M201 323H447 M201 363H416 M201 403H432 M201 443H374" stroke="#15311B" stroke-width="10" stroke-linecap="round"/>'
        +'</g><g opacity="'+f(.45+.55*u)+'">'+icon("hourglass",422,392,160,"#7FE35A")+'</g></g>';
    }
  };
  function render(id,p) {
    if(!global.RMTabler || !Object.prototype.hasOwnProperty.call(recipes,id)) return "";
    return recipes[id](clamp(Number(p)||0));
  }
  global.RMSceneComposer=Object.freeze({render,names:Object.freeze(Object.keys(recipes))});
})(window);

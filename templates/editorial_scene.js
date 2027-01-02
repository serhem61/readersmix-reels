// Narration text only, never HTML supplied by the model. Frame-seek deterministic.
(function(global){
  "use strict";
  const clamp=x=>Math.max(0,Math.min(1,x));
  const ease=x=>{x=clamp(x);return x*x*(3-2*x)};
  function node(tag,cls,text){
    const e=document.createElement(tag);e.className=cls;
    if(text!==undefined)e.textContent=text;
    return e;
  }
  // Fit the actual glyphs to the safe stage, once per mount. No invented
  // subtitle, duplicate words, blank spacer or change to the coverage metric.
  function fitStatement(inner, texts) {
    const base = texts.map(e => parseFloat(getComputedStyle(e).fontSize));
    function size(scale) {
      texts.forEach((e,i) => { e.style.fontSize = Math.round(base[i]*scale)+"px"; });
    }
    let low = 1, high = 3.5;
    for (let n=0; n<7; n++) {
      const mid = (low+high)/2;
      size(mid);
      if (inner.scrollHeight > inner.clientHeight+1 ||
          texts.some(e => e.scrollWidth > e.clientWidth+1)) high = mid;
      else low = mid;
    }
    size(low);
  }

  function create(root){
    let key="",active=false;
    function render(beat,p){
      const design=beat.scene_design;
      active=!!(design&&Array.isArray(design.phrases)&&design.phrases.length&&
        ["statement","illustrated","contrast","sequence","proportions"].includes(design.kind));
      root.hidden=!active;
      if(!active){key="";root.replaceChildren();return false;}
      const id=String(beat.id)+"|"+JSON.stringify(design);
      if(id!==key){
        key=id;root.replaceChildren();root.dataset.kind=design.kind;
        let inner;
        if(design.kind==="statement" || design.kind==="illustrated"){
          inner=node("div","rm-statement "+(design.treatment==="editorial"?"editorial":"poster"));
          design.phrases.forEach(s=>inner.append(node("div","rm-text",s)));
        }else if(design.kind==="proportions"){
          inner=node("div","rm-proportions");
          design.phrases.forEach((s,i)=>{
            const row=node("div","rm-proportion"),track=node("div","rm-track"),fill=node("div","rm-fill");
            const v=Number(design.values[i]);
            fill.style.width=(Number.isFinite(v)?Math.max(0,Math.min(100,v)):0)+"%";
            track.append(fill);row.append(node("div","rm-text",s),track);inner.append(row);
          });
        }else{
          inner=node("div","rm-relation "+(design.kind==="sequence"?"rm-sequence":"rm-contrast"));
          design.phrases.forEach((s,i)=>{
            if(i)inner.append(node("div","rm-connector rm-text",design.connector||""));
            const panel=node("div","rm-panel");
            panel.append(node("div","rm-text",s));inner.append(panel);
          });
        }
        const art=global.RMEditorialIllustrations&&global.RMEditorialIllustrations.names.includes(design.illustration);
        if(art){
          const illustration=node("div","rm-illustration");
          illustration.innerHTML=global.RMEditorialIllustrations.render(design.illustration,p);
          inner.classList.add("rm-with-illustration");
          inner.prepend(illustration);
        }
        root.append(inner);
        // Fit actual Arabic layout, never truncate or replace the words.
        const texts=Array.from(root.querySelectorAll(".rm-text"));
        if (design.kind==="statement" && !art) {
          inner.classList.add("rm-type-led");
          fitStatement(inner, texts);
        }
        for(let step=0;step<24 && (inner.scrollHeight>root.clientHeight+1 ||
          texts.some(e=>e.scrollWidth>e.clientWidth+2));step++){
          for(const e of texts)e.style.fontSize=Math.max(48,parseFloat(getComputedStyle(e).fontSize)-3)+"px";
        }
      }
      const art=root.querySelector(".rm-illustration");
      if(art)art.innerHTML=global.RMEditorialIllustrations.render(design.illustration,p);
      // Deliberate reveal, with readable first frame; bar lengths always show exact values.
      root.querySelectorAll(".rm-text").forEach((e,i)=>{
        const u=ease((p-i*.10)/.30);
        e.style.opacity=(.82+.18*u).toFixed(3);
        e.style.transform="translateY("+((1-u)*12).toFixed(2)+"px)";
      });
      root.querySelectorAll(".rm-fill").forEach((e,i)=>{
        e.style.opacity=(.78+.22*ease((p-i*.10)/.55)).toFixed(3);
      });
      return true;
    }
    function boxes(){
      if(!active)return [];
      return Array.from(root.querySelectorAll(".rm-text")).map((e,i)=>{
        const r=e.getBoundingClientRect();
        return {id:i===0?"headline":"editorial_text_"+i,label:i===0?"headline":"editorial_text_"+i,
          text:e.textContent,x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),
          fontSize:parseFloat(getComputedStyle(e).fontSize),clipped:e.scrollWidth>e.clientWidth+2||r.left<60||r.right>1020||r.top<312||r.bottom>1390};
      });
    }
    function coverage(){
      if(!active)return 0;
      // Count meaningful visual blocks (text panels and data tracks), not the
      // full stage container. Clamp to the same safe area as legacy QC.
      const elements=root.querySelectorAll(".rm-panel,.rm-track,.rm-statement .rm-text,.rm-proportion .rm-text,.rm-connector,.rm-illustration [data-editorial-illustration]");
      let area=0;
      for(const e of elements){const r=e.getBoundingClientRect();area+=r.width*r.height;}
      return Math.min(1,area/(960*1240));
    }
    return {render,boxes,coverage,isActive:()=>active};
  }
  global.RMEditorial=Object.freeze({create});
})(window);

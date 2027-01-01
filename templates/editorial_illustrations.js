// Local, deterministic semantic diagrams. Original composition; existing MIT Tabler
// assets are reused as small components, not a new dependency or single hero icon.
(function(global){
  "use strict";
  const clamp=x=>Math.max(0,Math.min(1,x));
  const ease=x=>{x=clamp(x);return x*x*(3-2*x)};
  const f=x=>Number(x).toFixed(2);
  const ink="#EAF3E6", muted="#AEB9AE", green="#7FE35A", dark="#15311B", ground="#0B1A0E";
  function icon(n,x,y,s,c){return global.RMTabler?global.RMTabler.render(n,x,y,s,c):""}
  function rect(x,y,w,h,fill=dark,stroke=muted,r=16){return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="3"/>'}
  function line(d,c=green,w=6,extra=""){return '<path d="'+d+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linecap="round" stroke-linejoin="round" '+extra+'/>'}
  function task(x,y,w,h,c=muted){
    return rect(x,y,w,h,ground,c,14)+line("M"+(x+22)+" "+(y+30)+"h"+(w-44),c,5)+line("M"+(x+22)+" "+(y+51)+"h"+Math.round((w-44)*.62),c,5);
  }
  function dot(x,y,r,c=green){return '<circle cx="'+f(x)+'" cy="'+f(y)+'" r="'+r+'" fill="'+c+'"/>'}
  const recipes={
    workload_question(p){
      const u=ease(p);
      // Work passes through a time bottleneck to an explicitly uncertain result.
      let s=rect(18,22,864,442,ground,dark,25);
      for(let i=0;i<3;i++){
        const y=69+i*116;
        s+=task(42+12*(i%2),y,240,88,muted);
        s+=line("M"+(282+12*(i%2))+" "+(y+44)+" C360 "+(y+44)+" 348 245 416 245",muted,4,'stroke-dasharray="8 11"');
      }
      s+=rect(408,135,194,220,dark,muted,24)+icon("clock",439,178,132,ink);
      s+=line("M602 245H700",green,6,'stroke-dasharray="12 14"');
      s+=rect(705,166,144,158,ground,green,20)+icon("question-mark",729,190,94,green);
      s+=dot(612+79*u,245,9,green);
      return s;
    },
    focus_convergence(p){
      const u=ease(p);
      let s=rect(18,22,864,442,ground,dark,25);
      // Distinct streams converge on one task; schematic, not a chart.
      const ys=[95,180,305,390];
      ys.forEach((y,i)=>{
        s+=rect(44,y-27,126,54,dark,muted,9);
        const endY=245+(y-245)*(1-u)*.68;
        s+=line("M170 "+y+" C330 "+y+" 430 "+f(endY)+" 650 "+f(endY),i===1?green:muted,5);
        const k=(p*1.15+i*.15)%1;
        s+=dot(170+480*k,y+(endY-y)*ease(k),7,i===1?green:muted);
      });
      s+=rect(650,174,205,142,dark,green,20)+icon("check",706,194,90,green);
      return s;
    },
    priority_choice(p){
      const u=ease(p);
      let s=rect(18,22,864,442,ground,dark,25);
      // A qualitative priority, no ranks or invented outcome numbers.
      s+=task(50,78,285,100,muted)+task(50,293,285,100,muted);
      s+=line("M335 128 Q438 128 474 235",muted,5,'stroke-dasharray="8 11"')+
         line("M335 343 Q438 343 474 235",muted,5,'stroke-dasharray="8 11"');
      s+=rect(475,106,365,260,dark,green,26)+icon("check",598,139,120,green);
      s+=line("M520 293H"+f(520+270*u),ink,10)+line("M520 325H695",muted,6);
      return s;
    },
    read_explain(p){
      const u=ease(p);
      let s=rect(18,22,864,442,ground,dark,25);
      s+=rect(516,83,310,320,dark,muted,20)+icon("book",581,119,182,ink);
      s+=line("M774 348H572 M752 373H592",muted,6);
      s+=line("M516 243H384 M407 217L381 243 407 269",green,7);
      s+=rect(62,83,310,320,dark,green,20)+icon("pencil",129,125,173,green);
      s+=line("M108 340H"+f(108+208*u),ink,6)+line("M108 372H286",muted,6);
      return s;
    },
    encrypted_records(p){
      const u=ease(p);
      let s=rect(18,22,864,442,ground,dark,25);
      s+=rect(528,83,300,320,dark,muted,20)+icon("database",598,110,160,ink);
      s+=line("M570 307H786 M570 337H750 M570 367H775",muted,6);
      s+=line("M528 243H394 M417 218L391 243 417 268",green,7);
      s+=rect(63,83,315,320,dark,green,20)+icon("lock",160,112,122,green);
      // Abstract blocks represent the same data in a transformed form.
      for(let r=0;r<3;r++)for(let c=0;c<6;c++){
        const tone=(r+c)%3===0?green:muted;
        s+=rect(92+c*43,272+r*34,25,18,tone,tone,2);
      }
      s+=dot(520-120*u,243,8,green);
      return s;
    }
  };
  function render(id,p){
    if(!Object.prototype.hasOwnProperty.call(recipes,id))return "";
    return '<svg viewBox="0 0 900 486" aria-hidden="true" xmlns="http://www.w3.org/2000/svg"><g data-editorial-illustration="'+id+'">'+recipes[id](clamp(Number(p)||0))+'</g></svg>';
  }
  global.RMEditorialIllustrations=Object.freeze({render,names:Object.freeze(Object.keys(recipes))});
})(window);

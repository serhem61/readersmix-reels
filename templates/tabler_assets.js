// Generated from assets/tabler/pack.json; MIT, Copyright (c) 2020-2024 Paweł Kuna.
 // Upstream commit e8fcec66034d15fa893d4d3c740e584f8518ed44. See assets/tabler/LICENSE.
(function(global){
  "use strict";
  const paths = {
  "book": [
    "M3 19a9 9 0 0 1 9 0a9 9 0 0 1 9 0",
    "M3 6a9 9 0 0 1 9 0a9 9 0 0 1 9 0",
    "M3 6l0 13",
    "M12 6l0 13",
    "M21 6l0 13"
  ],
  "brain": [
    "M15.5 13a3.5 3.5 0 0 0 -3.5 3.5v1a3.5 3.5 0 0 0 7 0v-1.8",
    "M8.5 13a3.5 3.5 0 0 1 3.5 3.5v1a3.5 3.5 0 0 1 -7 0v-1.8",
    "M17.5 16a3.5 3.5 0 0 0 0 -7h-.5",
    "M19 9.3v-2.8a3.5 3.5 0 0 0 -7 0",
    "M6.5 16a3.5 3.5 0 0 1 0 -7h.5",
    "M5 9.3v-2.8a3.5 3.5 0 0 1 7 0v10"
  ],
  "cards": [
    "M3.604 7.197l7.138 -3.109a.96 .96 0 0 1 1.27 .527l4.924 11.902a1 1 0 0 1 -.514 1.304l-7.137 3.109a.96 .96 0 0 1 -1.271 -.527l-4.924 -11.903a1 1 0 0 1 .514 -1.304z",
    "M15 4h1a1 1 0 0 1 1 1v3.5",
    "M20 6c.264 .112 .52 .217 .768 .315a1 1 0 0 1 .53 1.311l-2.298 5.374"
  ],
  "clock": [
    "M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0",
    "M12 7v5l3 3"
  ],
  "calendar": [
    "M4 7a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2v-12z",
    "M16 3v4",
    "M8 3v4",
    "M4 11h16",
    "M11 15h1",
    "M12 15v3"
  ],
  "check": [
    "M5 12l5 5l10 -10"
  ],
  "x": [
    "M18 6l-12 12",
    "M6 6l12 12"
  ],
  "arrow-right": [
    "M5 12l14 0",
    "M13 18l6 -6",
    "M13 6l6 6"
  ],
  "arrow-left": [
    "M5 12l14 0",
    "M5 12l6 6",
    "M5 12l6 -6"
  ],
  "bulb": [
    "M3 12h1m8 -9v1m8 8h1m-15.4 -6.4l.7 .7m12.1 -.7l-.7 .7",
    "M9 16a5 5 0 1 1 6 0a3.5 3.5 0 0 0 -1 3a2 2 0 0 1 -4 0a3.5 3.5 0 0 0 -1 -3",
    "M9.7 17l4.6 0"
  ],
  "chart-line": [
    "M4 19l16 0",
    "M4 15l4 -6l4 2l4 -5l4 4"
  ],
  "device-mobile": [
    "M6 5a2 2 0 0 1 2 -2h8a2 2 0 0 1 2 2v14a2 2 0 0 1 -2 2h-8a2 2 0 0 1 -2 -2v-14z",
    "M11 4h2",
    "M12 17v.01"
  ],
  "target": [
    "M12 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0",
    "M12 12m-5 0a5 5 0 1 0 10 0a5 5 0 1 0 -10 0",
    "M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0 -18 0"
  ],
  "school": [
    "M22 9l-10 -4l-10 4l10 4l10 -4v6",
    "M6 10.6v5.4a6 3 0 0 0 12 0v-5.4"
  ],
  "pencil": [
    "M4 20h4l10.5 -10.5a2.828 2.828 0 1 0 -4 -4l-10.5 10.5v4",
    "M13.5 6.5l4 4"
  ],
  "question-mark": [
    "M8 8a3.5 3 0 0 1 3.5 -3h1a3.5 3 0 0 1 3.5 3a3 3 0 0 1 -2 3a3 4 0 0 0 -2 4",
    "M12 19l0 .01"
  ]
};
  const colors = new Set(["#7FE35A","#5EC93B","#EAF3E6","#AEB9AE","#15311B","#07140A"]);
  function render(name,x,y,size,color="#7FE35A"){
    if(!Object.prototype.hasOwnProperty.call(paths,name) || !colors.has(color) ||
       ![x,y,size].every(Number.isFinite) || size<=0 || size>640) return "";
    return '<g data-asset="tabler:'+name+'" transform="translate('+x+','+y+') scale('+(size/24)+')" fill="none" stroke="'+color+'" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'+paths[name].map(d=>'<path d="'+d+'"/>').join("")+'</g>';
  }
  global.RMTabler = Object.freeze({render,names:Object.freeze(Object.keys(paths))});
})(window);

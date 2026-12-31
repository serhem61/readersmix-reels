/* Optional CPU-rendered Three.js prototype. No network access at render time. */
(function () {
  "use strict";
  let state = null;
  let failed = false;
  function dispose() {
    if (!state) return;
    state.scene.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
    state.renderer.dispose();
    state = null;
  }
  function draw(THREE, slot, p, t) {
    if (failed) return false;
    try {
      if (!state) {
        const renderer = new THREE.WebGLRenderer({alpha:true, antialias:true, preserveDrawingBuffer:true});
        renderer.setSize(640,640,false);
        renderer.setPixelRatio(1);
        renderer.setClearColor(0x050805,0);
        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(38,1,0.1,100);
        const group = new THREE.Group();
        scene.add(group);
        scene.add(new THREE.AmbientLight(0xEAF3E6,1.4));
        const key = new THREE.DirectionalLight(0x7FE35A,3);
        key.position.set(3,5,4); scene.add(key);
        const rim = new THREE.DirectionalLight(0x5EC93B,2);
        rim.position.set(-4,1,-3); scene.add(rim);
        const cover = new THREE.MeshStandardMaterial({color:0x15311B,roughness:0.48,metalness:0.15});
        const paper = new THREE.MeshStandardMaterial({color:0xEAF3E6,roughness:0.9});
        const spine = new THREE.MeshStandardMaterial({color:0x62A939,roughness:0.4});
        const make = (w,h,d,x,y,z,material) => {
          const mesh=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),material);
          mesh.position.set(x,y,z); group.add(mesh); return mesh;
        };
        for (const side of [-1,1]) {
          make(1.62,2.25,0.13,side*0.84,0,-0.12,cover);
          make(1.49,2.1,0.12,side*0.82,0,0,paper);
          for(let i=0;i<7;i++) make(1.13,0.022,0.008,side*0.82,0.75-i*0.23,0.067,spine);
        }
        make(0.16,2.25,0.25,0,0,-0.04,spine);
        const orbit=new THREE.Group(); scene.add(orbit);
        for(let i=0;i<3;i++){
          const ring=new THREE.Mesh(new THREE.TorusGeometry(1.9+i*0.27,0.014,6,64),
            new THREE.MeshBasicMaterial({color:0x5EC93B,transparent:true,opacity:0.3-i*0.07}));
          ring.rotation.set(0.9+i*0.3,i*0.7,0); orbit.add(ring);
        }
        renderer.domElement.style.cssText="display:block;width:100%;height:100%";
        renderer.domElement.addEventListener("webglcontextlost",e=>{e.preventDefault();failed=true;});
        state={renderer,scene,camera,group,orbit};
      }
      const {renderer,scene,camera,group,orbit}=state;
      if(renderer.getContext().isContextLost()) throw Error("context lost");
      group.rotation.set(-0.12+0.15*Math.sin(p*Math.PI),-0.42+0.84*p,-0.09);
      group.position.y=0.10*Math.sin(p*Math.PI*2);
      orbit.rotation.set(0.2,0.6*p,0.25*p);
      camera.position.set(0.4*Math.sin(p*Math.PI),0.55,7.8-0.55*p);
      camera.lookAt(0,0,0);
      renderer.render(scene,camera);
      slot.replaceChildren(renderer.domElement);
      return true;
    } catch(e) { failed=true; dispose(); return false; }
  }
  window.RMRThreeExperiment={draw};
})();

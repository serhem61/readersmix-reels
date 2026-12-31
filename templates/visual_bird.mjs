// Experimental adapter for pinned Mesh2Motion CC0 geometry and motion.
// Never loaded unless an explicit local benchmark selects the exact asset ID.
import * as THREE from "three";
import { GLTFLoader } from "./vendor/three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "./vendor/three/examples/jsm/libs/meshopt_decoder.module.js";

export async function initializeBird() {
  const root=new URL("../assets/visual/mesh2motion/bird/",import.meta.url);
  const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const load=async name=>{
    const url=new URL(name,root);
    const resp=await fetch(url);
    if(!resp.ok)throw Error("Local GLB unavailable");
    return loader.parseAsync(await resp.arrayBuffer(),root.href);
  };
  const [model,flap,land]=await Promise.all([load("model.glb"),load("animations/flap.glb"),load("animations/land.glb")]);
  const scene=new THREE.Scene();
  const actor=model.scene;
  scene.add(actor);
  const skins=[];
  actor.traverse(o=>{
    if(o.isSkinnedMesh){
      skins.push(o);
      o.frustumCulled=false;
      // Brand-safe material override, no source texture displayed.
      o.material=new THREE.MeshStandardMaterial({color:"#EAF3E6",roughness:.72,metalness:.04});
    }
  });
  if(!skins.length)throw Error("Bird skin absent");
  const mixer=new THREE.AnimationMixer(actor);
  const clips={fly:flap.animations[0],land:land.animations[0]};
  const actions={};
  for(const [name,clip] of Object.entries(clips)){
    if(!clip || !(clip.duration>0))throw Error("Bird animation absent");
    const bindings=clip.tracks.map(track=>track.name.split(".")[0]);
    if(bindings.some(b=>!actor.getObjectByName(b)))throw Error("Animation binding mismatch");
    actions[name]=mixer.clipAction(clip).setLoop(THREE.LoopOnce,1);
    actions[name].clampWhenFinished=true;
  }
  function pose(name,p){
    const action=actions[name],clip=clips[name];
    mixer.stopAllAction();
    action.reset().play();
    const q=Math.max(0,Math.min(.999999,p));
    mixer.setTime(q*clip.duration);
    actor.updateMatrixWorld(true);
    for(const skin of skins)skin.skeleton.update();
  }
  // Stable framing across both complete source animation clips, not per-frame zoom.
  const bounds=new THREE.Box3();
  for(const name of Object.keys(actions))for(let i=0;i<=16;i++){
    pose(name,i/16);
    bounds.union(new THREE.Box3().setFromObject(actor,true));
  }
  const center=bounds.getCenter(new THREE.Vector3()),extent=bounds.getSize(new THREE.Vector3());
  const span=Math.max(extent.x,extent.y,extent.z);
  if(!Number.isFinite(span)||span<.01||span>100)throw Error("Invalid bird bounds");
  const radius=span*.72;
  const camera=new THREE.OrthographicCamera(-radius,radius,radius,-radius,.01,span*20);
  camera.position.copy(center).add(new THREE.Vector3(1,.65,1.65).normalize().multiplyScalar(span*4));
  camera.lookAt(center);
  const ambient=new THREE.HemisphereLight("#EAF3E6","#15311B",2.2);
  scene.add(ambient);
  const key=new THREE.DirectionalLight("#EAF3E6",2.2);
  key.position.set(-2,4,3);scene.add(key);
  const rim=new THREE.DirectionalLight("#7FE35A",2.6);
  rim.position.set(3,2,-4);scene.add(rim);
  const renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:"low-power"});
  renderer.setSize(512,512,false);
  renderer.setClearColor(0x000000,0);
  renderer.outputColorSpace=THREE.SRGBColorSpace;
  let draws=0,failures=0;
  return Object.freeze({
    draw(ctx,ch,poseData,localT){
      const name=poseData.actName;
      if(!actions[name])return false;
      try{
        const p=Math.max(0,Math.min(1,poseData.actionProgress||0));
        // Repeat the source flight cycle; landing is played once over its narrated span.
        pose(name,name==="fly"?(p*2)%1:p);
        renderer.render(scene,camera);
        const x=540+Math.max(-65,Math.min(65,(ch.cx-540)*.22));
        const y=name==="land"?870+130*p:900-65*p;
        const size=880;
        ctx.save();
        try{
          ctx.translate(x,y);
          if(ch.facing<0)ctx.scale(-1,1);
          ctx.drawImage(renderer.domElement,-size/2,-size/2,size,size);
        }finally{ctx.restore();}
        draws++;
        return true;
      }catch(e){failures++;return false;}
    },
    stats(){return {draws,failures,clips:Object.fromEntries(Object.entries(clips).map(([n,c])=>[n,c.duration])),skinnedMeshes:skins.length,revision:THREE.REVISION};}
  });
}

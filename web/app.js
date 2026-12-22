import {Gaze,Motion} from './motion.js';
import {blossoms} from './petals.js';
import {assemble,paddedAtlas} from './assembly.js';
const $ = id => document.getElementById(id);
const stage = $('stage'), ctx = stage.getContext('2d');

const panel = $('panel'), editor = $('editor');
const config = await (await fetch('/config')).json();
const defaults = {...config.settings,shimmer:config.settings.liveShimmer || config.settings.shimmer};
const cfg = {...defaults};
const motion=new Motion(cfg,config.motionRate,new Float32Array((await bytes('/motion')).buffer));
let gaze;
const petals=await blossoms(config);
const introLength=config.assemblyLength;
let lead=cfg.intro ? introLength : 0;
let tracks,sprites;
const clamp = x => Math.min(1,Math.max(0,x));
function smooth(x) { x=clamp(x); return x*x*(3-2*x); }
let notice;
function toast(text) {
  clearTimeout(notice);
  $('status').textContent=text;
  $('status').hidden=false;
  notice=setTimeout(()=> $('status').hidden=true,2200);
}
let masks, zoom=1, glowTimer;
function resize() {
  if (!masks) return;
  petals.resize();
  const width=Math.min(innerWidth,innerHeight*16/9);
  stage.style.width=width+'px';
  stage.style.height=width*9/16+'px';
  // Rasterize at the nearest whole-pixel cell pitch. Let the compositor
  // handle the fractional remainder and the camera transform.
  const q=masks.length/256;
  const sourceWidth=q===60?6:q===112?8:10;
  const sourceHeight=q/sourceWidth;
  tw=Math.min(sourceWidth,Math.max(4,Math.round(width*devicePixelRatio/cols)));
  th=Math.round(tw*1.75);
  stage.width=tw*cols; stage.height=th*rows;
  frame=ctx.createImageData(stage.width,stage.height);
  pixels=new Uint32Array(frame.data.buffer);
  const atlas=document.createElement('canvas');
  atlas.width=tw; atlas.height=th*256;
  const a=atlas.getContext('2d',{willReadFrequently:true});
  const raw=document.createElement('canvas');
  raw.width=sourceWidth; raw.height=sourceHeight*256;
  const original=raw.getContext('2d');
  const data=original.createImageData(raw.width,raw.height);
  const packed=new Uint32Array(data.data.buffer);
  for(let i=0;i<masks.length;i++) packed[i]=0xff000000 | masks[i]*0x010101;
  original.putImageData(data,0,0);
  a.imageSmoothingQuality='high';
  a.drawImage(raw,0,0,tw,th*256);
  // Bake the soft halo into the atlas instead of blurring a full canvas per frame.
  if(cfg.glow) {
    a.globalAlpha=cfg.glow; a.globalCompositeOperation='lighter';
    a.filter='blur('+Math.max(.8,tw*.24)+'px)';
    a.drawImage(raw,0,0,tw,th*256);
  }
  const toneMap=a.getImageData(0,0,tw,th*256).data;
  const length=tw*th*256;
  tiles=new Uint32Array(length*9);
  for(let j=0;j<9;j++) for(let i=0;i<length;i++){
    const v=Math.min(255,Math.round(toneMap[i*4]*(.96+j*.01)));
    tiles[j*length+i]=0xff000000 | v*0x010101;
  }
  sprites=paddedAtlas(tiles,tw,th);
  // White ink over transparency gives the same grayscale on black while
  // letting distant petals pass through the spaces between characters.
  for(let i=0;i<tiles.length;i++) tiles[i]=0xffffff | (tiles[i]<<24);
  dirty=true;
}
let dirty=true, ready=false, revision=0, debounce;
let poses, tiles, cols, rows, tw, th, pixels, frame, random, shades;
let time=0, last=0, paused=false, start=-Infinity, duration=cfg.duration, next=lead+openTime();

async function bytes(url) {
  const response=await fetch(url);
  if (!response.ok) throw Error('Could not load '+url);
  return new Uint8Array(await response.arrayBuffer());
}
async function load(force=false) {
  const current=++revision, n=cfg.columns, q=cfg.quality;
  const [paths,data,sourceMasks,gazeData]=await Promise.all([
    cols!==n ? bytes('/assembly?n='+n) : null,
    force || cols!==n ? bytes('/poses?n='+n) : poses,
    bytes('/tiles?q='+q+'&size='+cfg.size),
    force || cols!==n ? bytes('/gaze?n='+n) : null
  ]);
  if(current!==revision) return;
  if(paths) tracks=new Float32Array(paths.buffer);
  poses=data; cols=n; rows=data.length/49/n;
  if(gazeData) gaze=new Gaze(gazeData,cols*rows);
  masks=sourceMasks;
  random=Float32Array.from({length:rows*cols},(_,i)=>((i*2654435761)>>>0)/4294967296);
  resize();
  ready=true; dirty=true;
  $('info').textContent=cols+' × '+rows+' cells';
}
function tone() {
  shades=Uint8Array.from({length:256},(_,i)=>Math.round(255*clamp(cfg.brightness*(i/255)**cfg.contrast)));
  dirty=true;
}
function openTime() {
  return Math.max(1,cfg.interval+cfg.variation*(2*Math.random()-1));
}
function lid(elapsed) {
  // Match src/timing.py. The speed reaches zero at each end of both arcs.
  const phase=elapsed*23/duration;
  if(phase<=0 || phase>=23) return 0;
  if(phase<9) return .5-.5*Math.cos(Math.PI*phase/9);
  if(phase<11) return 1;
  return .5+.5*Math.cos(Math.PI*(phase-11)/12);
}
function begin() {
  if(time<start+duration) return;
  if(time<lead) time=lead;
  start=time;
  duration=cfg.duration;
  next=start+duration+openTime();
  if(paused) togglePause();
}
function restart(replay=true) {
  motion.restart();
  lead=replay || cfg.intro ? introLength : 0;
  time=0; last=0; start=-Infinity; next=lead+openTime(); dirty=true;
  if(paused) togglePause();
}
let previousAmount=-1, previousLook=[0,0];
function draw() {
  if(!ready || !editor.hidden) return;
  if(cfg.auto && time>=next) begin();
  const amount=48*lid(time-start);
  const count=cols*rows, stride=stage.width, area=tw*th;
  const shimmer=cfg.shimmer, intro=time<lead;
  motion.update(time-lead);
  const [dx,dy,angle,mag]=motion.view;
  const unit=Math.min(innerWidth,innerHeight*16/9)/1920;
  zoom=cfg.zoom*mag;
  stage.style.transform=`translate(-50%,-50%) translate3d(${dx*unit}px,${dy*unit}px,0) rotate(${angle}rad) scale(${zoom})`;
  petals.paint(time,lead,zoom,motion.view);
  if(!dirty && !shimmer && !intro && previousAmount===amount &&
     previousLook[0]===motion.look[0] && previousLook[1]===motion.look[1]) return;
  previousLook=motion.look;
  previousAmount=intro ? -1 : amount;
  if(intro) {
    assemble(time,tracks,poses,shades,sprites,cols,rows,tw,th,pixels);
    if(time>lead-1.15) {
      for(let i=0;i<pixels.length;i++) pixels[i]=0xffffff | (pixels[i]<<24);
    }
    ctx.putImageData(frame,0,0);
    dirty=false;
    return;
  }
  const delta=gaze.apply(poses,amount,motion.look);
  const phase=time*1.58, strength=1.7*clamp(time-lead);
  const f=Math.floor(amount), base=f*count, mix=amount-f;
  let i=0;
  for(let y=0;y<rows;y++) {
    for(let x=0;x<cols;x++,i++) {
      const offset=base+i;
      let v=poses[offset];
      if(mix) v=Math.round(v+(poses[offset+count]-v)*mix);
      v=shades[Math.max(0,Math.min(255,v+delta[i]))];
      const brightness=shimmer ? Math.round(4+strength*Math.sin(random[i]*6.283+phase)) : 4;
      let src=(brightness*256+v)*area, dst=y*th*stride+x*tw;
      for(let j=0;j<th;j++,dst+=stride) {
        for(let k=0;k<tw;k++) pixels[dst+k]=tiles[src++];
      }
    }
  }
  ctx.putImageData(frame,0,0);
  dirty=false;
}
let due=0;
function tick(now) {
  if(editor.hidden && ready && (dirty || (!paused && (!last || now>=due-1)))) {
    const period=1000/cfg.fps;
    due=(!last || dirty || now>=due+period ? now : due)+period;
    if(!paused && last) time+=Math.min(.1,(now-last)/1000)*cfg.speed;
    last=now; draw();
  }
  requestAnimationFrame(tick);
}
function togglePause() {
  paused=!paused; last=0;
  $('pause').textContent=paused?'Resume':'Pause';
}
async function fullscreen() {
  if(document.fullscreenElement) await document.exitFullscreen();
  else await document.documentElement.requestFullscreen();
}
function save() {
  const capture=document.createElement('canvas'), ratio=Math.min(devicePixelRatio,2);
  const w=capture.width=Math.round(innerWidth*ratio), h=capture.height=Math.round(innerHeight*ratio);
  const artWidth=Math.min(w,h*16/9)*zoom, artHeight=artWidth*9/16;
  const screen=capture.getContext('2d',{alpha:false});
  petals.capture(screen,()=>{
    const [dx,dy,angle]=motion.view, unit=Math.min(w,h*16/9)/1920;
    screen.save();
    screen.translate(w/2+dx*unit,h/2+dy*unit);
    screen.rotate(angle);
    screen.drawImage(stage,-artWidth/2,-artHeight/2,artWidth,artHeight);
    screen.restore();
  });
  capture.toBlob(async blob=>{
    const result=await fetch('/snapshot',{method:'POST',body:blob});
    toast(result.ok ? 'Saved to output/'+await result.text() : 'Save failed');
  });
}
function toggle() { panel.hidden=!panel.hidden; }
const actions={hide:toggle,full:fullscreen,save,blink:begin,pause:togglePause,restart,
  reset:()=>{Object.assign(cfg,defaults); controls(); tone(); load(); restart(false);}};
for(const [id,func] of Object.entries(actions)) $(id).onclick=func;
window.addEventListener('click',e=>{if(editor.hidden && [stage,document.body,document.documentElement].includes(e.target)) toggle();});
window.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.repeat) return;
  if(!editor.hidden) { if(e.key==='Escape') $('back').click(); return; }
  if(e.key==='Escape' && document.fullscreenElement) {document.exitFullscreen(); return;}
  if(!panel.hidden && e.target.matches('select,input') && e.key.startsWith('Arrow')) return;
  if(motion.arrow(e.key,time-lead)) {e.preventDefault();return;}
  const flip=id=>{cfg[id]=!cfg[id]; $(id).checked=cfg[id]; dirty=true;};
  const fn={m:()=>flip('camera'),g:()=>flip('gaze'),c:()=>{petals.toggle();dirty=true;},f:fullscreen,' ':actions.blink,r:restart,h:toggle,p:togglePause,s:save}[e.key.toLowerCase()];
  if(fn){e.preventDefault(); fn();}
});
function controls() {
  document.querySelectorAll('section label').forEach(el=>el.remove());
  const specs={
    look:[['columns','Density',140,420,4],['size','Glyph size',.7,1.1,.05],
          ['brightness','Brightness',.4,1.6,.05],['contrast','Contrast',.55,1.7,.05],['glow','Glow',0,.6,.02]],
    motion:[['auto','Auto blink'],['interval','Open time (s)',3,12,.1],['variation','Variation (± s)',0,2,.1],['duration','Blink time (s)',1.2,5,.1],
            ['speed','Speed',.25,2,.05],['zoom','Zoom',.6,1.4,.01],
            ['intro','Assemble on start'],['camera','Camera drift (M)'],['cameraIntensity','Intensity',0,2,.05],
            ['gaze','Automatic gaze (G)'],['gazeRange','Horizontal range',0,30,1],
            ['verticalRange','Vertical range',0,12,1],['shimmer','Shimmer']],
    play:[['quality','Quality',{6:'Draft',8:'Fine',10:'Ultra'}],['fps','Frame limit',{24:'24 fps',30:'30 fps',60:'60 fps'}]]
  };
  for(const [section,list] of Object.entries(specs)) for(const [key,name,min,max,step] of list) {
    const label=document.createElement('label'), menu=typeof min==='object';
    const input=document.createElement(menu?'select':'input'), value=document.createElement('output');
    label.textContent=name; input.id=key; input.setAttribute('aria-label',name);
    label.append(input);
    if(menu) {
      for(const [v,text] of Object.entries(min)) input.add(new Option(text,v));
      input.value=cfg[key];
    } else if(min===undefined) {
      input.type='checkbox'; input.checked=cfg[key];
    } else {
      Object.assign(input,{type:'range',min,max,step,value:cfg[key]});
      value.textContent=input.value; label.append(value);
    }
    $(section).append(label);
    input.oninput=()=>{
      cfg[key]=input.type==='checkbox'?input.checked:Number(input.value);
      value.textContent=input.value;
      if(['columns','quality','size'].includes(key)) {
        clearTimeout(debounce); debounce=setTimeout(()=>load(),130);
      }
      if(key==='glow') {clearTimeout(glowTimer);glowTimer=setTimeout(resize,70);}
      if(['auto','interval','variation'].includes(key)) next=Math.max(time,lead,start+duration)+openTime();
      if(key==='intro') restart(false);
      tone();
    };
  }
}

// Calibration is a separate canvas. The photo is never painted to the stage.
const trace=$('trace'), pen=trace.getContext('2d'), photo=new Image();
trace.width=1600; trace.height=900;
let points, drag;
function tracePoints() {
  pen.drawImage(photo,0,0);
  pen.strokeStyle='#ffffff80'; pen.lineWidth=2;
  for(const [x,y,r] of config.irises) {
    pen.beginPath(); pen.arc(x,y,r,0,Math.PI*2); pen.stroke();
  }
  for(const curve of points) for(const k of [1,2,3]) {
    const active=k===Number($('track').value);
    pen.strokeStyle=active?'#64ffdf':'#ffffff99';
    pen.beginPath();
    for(const p of curve) pen.lineTo(p[0],p[k]);
    pen.stroke();
    if(active) for(const p of curve) {
      pen.beginPath(); pen.arc(p[0],p[k],7,0,Math.PI*2);
      pen.fillStyle='#112722'; pen.fill(); pen.stroke();
    }
  }
}
function locationOnPhoto(e) {
  const r=trace.getBoundingClientRect();
  return [(e.clientX-r.left)*1600/r.width,(e.clientY-r.top)*900/r.height];
}
trace.onpointerdown=e=>{
  const [x,y]=locationOnPhoto(e), k=Number($('track').value);
  let best=25;
  points.forEach((side,s)=>side.forEach((p,i)=>{
    const d=Math.hypot(p[0]-x,p[k]-y);
    if(d<best){ best=d; drag={p,k,i,s}; }
  }));
  if(drag) trace.setPointerCapture(e.pointerId);
};
trace.onpointermove=e=>{
  if(!drag) return;
  const {p,k,i,s}=drag, ref=config.initial[s][i][k];
  const y=Math.round(locationOnPhoto(e)[1]);
  p[k]=Math.min(ref+36,Math.max(ref-36,y));
  if(k!==3 && (i===0 || i===12)) p[3-k]=p[k];
  tracePoints();
};
trace.onlostpointercapture=()=>drag=null;
$('track').onchange=tracePoints;
$('calibrate').onclick=async()=>{
  photo.src='/photo'; await photo.decode();
  points=structuredClone(config.points); panel.hidden=true; editor.hidden=false; tracePoints();
};
$('back').onclick=()=>{editor.hidden=true; panel.hidden=false; last=0; dirty=true;};
$('restore').onclick=()=>{points=structuredClone(config.initial);tracePoints();};
$('apply').onclick=async()=>{
  const r=await fetch('/calibrate',{method:'POST',body:JSON.stringify(points)});
  toast(await r.text());
  if(r.ok){config.points=points; await load(true); $('back').click();}
};
window.addEventListener('resize',resize);
resize(); controls(); tone();
await load();
requestAnimationFrame(tick);

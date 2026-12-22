// The server samples the same seeded flight paths as GTK and the movie renderer.
// Interpolate against the player's delta-time clock instead of counting frames.
function fade(t) {
  t=Math.min(1,Math.max(0,t));
  return t*t*(3-2*t);
}
export async function blossoms(config) {
  const settings=config.settings.petals, count=settings.count;
  const atlas=new Image();
  atlas.src='/petals.png';
  const [data]=await Promise.all([fetch('/flights').then(r=>r.arrayBuffer()),atlas.decode()]);
  const path=new Float32Array(data);
  const tile=atlas.width, period=config.petalPeriod, frames=period*30;
  const far=document.getElementById('distant').getContext('2d');
  const near=document.getElementById('nearby').getContext('2d');
  const stage=document.getElementById('stage');
  let enabled=settings.enabled, visible=false;
  const footprints=[];

  function resize() {
    const ratio=Math.min(devicePixelRatio,2);
    for(const ctx of [far,near]) {
      ctx.canvas.width=Math.round(innerWidth*ratio);
      ctx.canvas.height=Math.round(innerHeight*ratio);
      ctx.imageSmoothingQuality='high';
    }
    visible=false;
    stage.classList.remove('with-petals');
  }
  function paint(time,lead,zoom,[dx,dy,angle,mag]) {
    const gain=enabled ? (lead ? fade((time-lead+1.15)/1.6) : 1) : 0;
    if(!gain && !visible) return;
    const w=far.canvas.width, h=far.canvas.height;
    const fit=Math.min(w,h*16/9)*zoom;
    for(const [ctx,x,y,r] of footprints) ctx.clearRect(x-r,y-r,2*r,2*r);
    footprints.length=0;
    visible=gain>0;
    stage.classList.toggle('with-petals',visible);
    if(!visible) return;
    const frame=(time%period)*30;
    const first=Math.floor(frame), f=frame-first;
    const a=first*count*9, b=((first+1)%frames)*count*9;
    for(let i=0;i<count*9;i+=9) {
      const at=k=>path[a+i+k]*(1-f)+path[b+i+k]*f;
      let alpha=at(8)*gain;
      if(alpha<=.001 || Math.abs(path[a+i+3]-path[b+i+3])>.5) continue;
      const x=at(2)*w, y=at(3)*h, side=at(4)*Math.min(w,h);
      const u=(x-w/2)/fit+.5, v=(y-h/2)/(fit*9/16)+.5;
      const d=Math.hypot(Math.min(Math.abs(u-.179),Math.abs(u-.79))/.164,(v-.657)/.142);
      const gap=Math.hypot(Math.min(Math.abs(u-.179),Math.abs(u-.79)),(v-.657)*9/16);
      alpha*=fade((d-1.05)/.46)*fade((gap-.064-.52*side/fit)/.037);
      if(alpha<=.001 || side<=0) continue;
      const ctx=path[a+i]<0 ? far : near;
      const depth=[.38,.86,1.18][path[a+i]+1], unit=Math.min(w,h*16/9)/1920;
      const scale=1+(mag-1)*depth, c=Math.cos(angle*depth)*scale, s=Math.sin(angle*depth)*scale;
      const px=w/2+depth*dx*unit+c*(x-w/2)-s*(y-h/2);
      const py=h/2+depth*dy*unit+s*(x-w/2)+c*(y-h/2);
      footprints.push([ctx,Math.round(px),Math.round(py),Math.ceil(side*scale+2)]);
      ctx.save();
      ctx.translate(px,py); ctx.rotate(at(5)+angle*depth); ctx.scale(scale,scale); ctx.transform(at(6),0,at(7),1,0,0);
      ctx.globalAlpha=alpha;
      ctx.drawImage(atlas,0,path[a+i+1]*tile,tile,tile,-side/2,-side/2,side,side);
      ctx.restore();
    }
  }
  function capture(ctx,drawArt) {
    if(visible) ctx.drawImage(far.canvas,0,0);
    drawArt();
    if(visible) ctx.drawImage(near.canvas,0,0);
  }
  return {resize,paint,capture,toggle(){enabled=!enabled;}};
}

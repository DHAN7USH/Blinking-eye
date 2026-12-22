// The native and browser players share the same noise, fixation tracks and
// photographed gaze samples. Only the clock and manual overrides run locally.
const clamp = x => Math.max(0,Math.min(1,x));
const smooth = x => (x=clamp(x),x*x*(3-2*x));
const arrows = {ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};

export class Motion {
  constructor(cfg,rate,path) {
    this.cfg=cfg;
    this.rate=rate;
    this.path=path;
    this.restart();
  }
  restart() {
    this.gain=this.mix=this.last=0;
    this.look=[0,0];
    this.view=[0,0,0,1];
    this.manual=null;
  }
  arrow(key,t) {
    if(!Object.hasOwn(arrows,key)) return false;
    this.manual={start:Math.max(0,t),origin:this.look,direction:arrows[key]};
    return true;
  }
  update(t) {
    if(t<0) return;
    const {cfg,path}=this, dt=t-this.last;
    this.last=t;
    const pos=t*this.rate%(path.length/6), i=Math.floor(pos)*6;
    const at=k=>path[i+k]+(path[(i+6)%path.length+k]-path[i+k])*(pos-i/6);
    this.gain=clamp(this.gain+(cfg.camera?dt:-dt)/1.65);
    const gain=smooth(this.gain)*cfg.cameraIntensity;
    this.view=[at(0)*gain,at(1)*gain,at(2)*gain,1+at(3)*gain];
    const rx=30*clamp(cfg.gazeRange/30), ry=12*clamp(cfg.verticalRange/12);
    const speed=Math.max(.1,cfg.gazeSpeed);
    if(this.manual) {
      const {start,origin,direction:[dx,dy]}=this.manual;
      const age=(t-start)*speed;
      if(age<2.8) {
        const u=smooth(age/.45), v=smooth((2.14-age)/.64);
        this.look=[(origin[0]*(1-u)+dx*rx*u)*v,(origin[1]*(1-u)+dy*ry*u)*v];
        this.mix=0;
        return;
      }
      this.manual=null;
    }
    this.mix=clamp(this.mix+(cfg.gaze?dt:-dt)*speed/.6);
    this.look=[at(4)*rx*smooth(this.mix),at(5)*ry*smooth(this.mix)];
  }
}

export class Gaze {
  constructor(bytes,count) {
    const [n,step,nx,ny]=new Uint32Array(bytes.buffer,0,4);
    this.index=new Uint32Array(bytes.buffer,16,n);
    this.visible=bytes.subarray(16+4*n,16+53*n);
    this.samples=bytes.subarray(16+53*n);
    this.nx=nx; this.ny=ny; this.step=step;
    this.delta=new Int16Array(count);
  }
  apply(poses,amount,[dx,dy]) {
    const {index,visible,samples,nx,ny,step,delta}=this;
    const n=index.length;
    if((!dx && !dy) || amount>=48) return delta.fill(0);
    const x=Math.min(nx-1,Math.max(0,(nx-1)/2+dx/step));
    const y=Math.min(ny-1,Math.max(0,(ny-1)/2+dy/step));
    const i=Math.min(nx-2,Math.floor(x)),j=Math.min(ny-2,Math.floor(y));
    const u=x-i,v=y-j,base=(j*nx+i)*n,row=n*nx;
    const k=Math.floor(amount)*n, mix=amount-Math.floor(amount);
    for(let m=0;m<n;m++) {
      const a=base+m,b=a+row;
      const lo=samples[a]*(1-u)+samples[a+n]*u,hi=samples[b]*(1-u)+samples[b+n]*u;
      const visibility=(visible[k+m]*(1-mix)+visible[k+m+n]*mix)/255;
      delta[index[m]]=Math.round((lo*(1-v)+hi*v-poses[index[m]])*visibility);
    }
    return delta;
  }
}

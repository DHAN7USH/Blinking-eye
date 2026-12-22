// Paths come from src/assembly.py. Interpolate in glyph space before compositing,
// so crossing characters keep their shape without bright, additive flashes.
function ease(x) {
  if(x<=0) return 0;
  if(x>=1) return 1;
  return x*x*x*(10+x*(6*x-15));
}

// A zero border avoids branching at every subpixel sample.
export function paddedAtlas(tiles, tw, th) {
  const data=new Uint8Array(256*(tw+1)*(th+1));
  const area=tw*th;
  for(let n=0;n<256;n++) for(let y=0;y<th;y++) {
    let dst=(n*(th+1)+y)*(tw+1), src=(4*256+n)*area+y*tw;
    for(let x=0;x<tw;x++) data[dst++]=tiles[src++]&255;
  }
  return data;
}

export function assemble(t, tracks, levels, shades, tiles, cols, rows, tw, th, pixels) {
  const width=cols*tw, area=(tw+1)*(th+1);
  const drift=1+.045*(1-ease(t/1.6));
  const carry=new Float32Array(tw+1);
  pixels.fill(0xff000000);
  for(let cell=0,k=0;cell<cols*rows;cell++,k+=9) {
    const tone=shades[levels[cell]];
    if(!tone || t<=tracks[k+3]) continue;
    const p=ease((t-tracks[k+4])/(tracks[k+5]-tracks[k+4]));
    const blend=p*(.69+.31*ease((t-tracks[k+6])/.66));
    const alpha=ease((t-tracks[k+3])/.66)*(tracks[k+8]+(1-tracks[k+8])*p*p*p);
    const scale=(1-p)*drift;
    const x=Math.min(width-tw,Math.max(0,(cell%cols+tracks[k]*scale)*tw));
    const y=Math.min((rows-1)*th,Math.max(0,((cell/cols|0)+tracks[k+1]*scale+4*tracks[k+2]*p*(1-p))*th));
    const ix=x|0, iy=y|0, fx=x-ix, fy=y-iy;
    let dst=iy*width+ix, src=tone*area, temp=tracks[k+7]*area;
    const gain=alpha*blend, placeholder=alpha-gain;
    if(!fx && !fy) {
      for(let j=0;j<th;j++,dst+=width,src++,temp++) for(let i=0;i<tw;i++) {
        const v=(tiles[src++]*gain+tiles[temp++]*placeholder+.5)|0;
        pixels[dst+i]=0xff000000 | Math.max(v,pixels[dst+i]&255)*65793;
      }
      continue;
    }
    // Separable bilinear translation. Keep only one row of vertical weights.
    const endRow=iy+th===rows*th ? th-1 : th;
    const endCol=ix+tw===width ? tw-1 : tw;
    carry.fill(0);
    for(let j=0;j<=endRow;j++,dst+=width,src+=tw-endCol,temp+=tw-endCol) {
      let prev=0;
      for(let i=0;i<=endCol;i++) {
        const ink=tiles[src++]*gain+tiles[temp++]*placeholder;
        const row=ink+fx*(prev-ink);
        const v=(row+fy*(carry[i]-row)+.5)|0;
        pixels[dst+i]=0xff000000 | Math.max(v,pixels[dst+i]&255)*65793;
        carry[i]=row;
        prev=ink;
      }
    }
  }
}

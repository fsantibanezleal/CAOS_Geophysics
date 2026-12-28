import { createHash } from "node:crypto";

export function acousticSegyControl() {
  const ns = 512, n = 20, stride = 240 + ns * 4, buffer = new ArrayBuffer(3600 + 3*n*stride), v = new DataView(buffer);
  for (const [offset, value] of [[3216,500],[3220,ns],[3224,5],[3254,1],[3500,256],[3502,1],[3504,0]]) v.setUint16(offset,value);
  const rx = Array.from({length:n},(_,i)=>Math.trunc(6+114*i/(n-1))*12.5);
  for(let j=0;j<3*n;j++) {
    const shot=2-Math.floor(j/n), r=n-1-j%n, off=3600+j*stride;
    v.setInt16(off+70,-100); v.setInt32(off+72,[300,800,1275][shot]*100); v.setInt32(off+80,rx[r]*100);
    v.setUint16(off+88,1); v.setUint16(off+114,ns); v.setUint16(off+116,500);
    for(let t=0;t<ns;t++) v.setFloat32(off+240+4*t,1+shot*n+r+t/512);
  }
  const initial=new ArrayBuffer(96*128*4), iv=new DataView(initial);
  for(let i=0;i<96*128;i++)iv.setFloat32(i*4,2200,true);
  const hash=createHash("sha256").update(new Uint8Array(buffer)).digest("hex");
  return {buffer,initial,hash};
}

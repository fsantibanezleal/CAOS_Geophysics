import { describe, expect, it } from "vitest";
import { unzipSync, strFromU8 } from "fflate";
import { createHash } from "node:crypto";
import { parseSegyTraceQc } from "../api/segy-trace-qc";
import { prepareSegyFwi, type FwiPreparation } from "../api/segy-fwi-prepare";

const sha = (bytes: ArrayBuffer) => createHash("sha256").update(new Uint8Array(bytes)).digest("hex");
function control() {
  const ns = 512, n = 20, stride = 240 + ns * 4, buffer = new ArrayBuffer(3600 + 3*n*stride), v = new DataView(buffer);
  for (const [offset, value] of [[3216,500],[3220,ns],[3224,5],[3254,1],[3500,256],[3502,1],[3504,0]]) v.setUint16(offset,value);
  const rx = Array.from({length:n},(_,i)=>Math.trunc(6+114*i/(n-1))*12.5);
  for(let j=0;j<3*n;j++) {
    const shot=2-Math.floor(j/n), r=n-1-j%n, off=3600+j*stride;
    v.setInt16(off+70,-100); v.setInt32(off+72,[300,800,1275][shot]*100); v.setInt32(off+80,rx[r]*100);
    v.setUint16(off+88,1); v.setUint16(off+114,ns); v.setUint16(off+116,500);
    for(let t=0;t<ns;t++) v.setFloat32(off+240+4*t,1+shot*n+r+t/512);
  }
  const hash=sha(buffer), qc=parseSegyTraceQc(buffer,{sha256:hash,sources:3,receivers:n,intervalUs:500,samples:ns,scalar:-100},hash);
  const initial=new ArrayBuffer(96*128*4), iv=new DataView(initial);
  for(let i=0;i<96*128;i++)iv.setFloat32(i*4,2200,true);
  return { buffer,qc,initial };
}
const parameters: FwiPreparation = {id:"control",citation:"Authored control",rights:"CC0",scope:"synthetic-control",
  frequency:8,beta:.01,iterations:1,depth:true,amplitude:true,wavelet:true};

describe("SEG-Y acoustic preparation",()=>{
  it("reorders actual samples and binds the independent starting grid",async()=>{
    const {buffer,qc,initial}=control(), {archive,receipt}=await prepareSegyFwi(buffer,qc,initial,parameters);
    const files=unzipSync(archive), request=JSON.parse(strFromU8(files["input/request.json"]));
    const observed=new DataView(files["input/observed.f32"].buffer,files["input/observed.f32"].byteOffset);
    for(let shot=0;shot<3;shot++)for(let r=0;r<20;r++)for(const t of [0,1,511])
      expect(observed.getFloat32(4*((shot*20+r)*512+t),true)).toBe(1+shot*20+r+t/512);
    expect(request.observed.sha256).toBe(receipt.observed_sha256);
    expect(request.initial.sha256).toBe(sha(initial));
    expect(receipt.source_sha256).toBe(sha(buffer));
    expect(receipt.inversion_performed).toBe(false);
    expect(files["input/initial.f32"]).toEqual(new Uint8Array(initial));
  });
  it("rejects unconfirmed physics, altered source and invalid starting velocity",async()=>{
    const {buffer,qc,initial}=control();
    await expect(prepareSegyFwi(buffer,qc,initial,{...parameters,wavelet:false})).rejects.toThrow();
    await expect(prepareSegyFwi(buffer,{...qc,source_sha256:"0".repeat(64)},initial,parameters)).rejects.toThrow();
    new DataView(initial).setFloat32(0,1400,true);
    await expect(prepareSegyFwi(buffer,qc,initial,parameters)).rejects.toThrow();
  });
});

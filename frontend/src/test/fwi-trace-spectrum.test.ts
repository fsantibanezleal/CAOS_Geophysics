import { describe, expect, it } from "vitest";
import { fwiTraceSpectrum, fwiTracePeak } from "../api/fwi-trace-spectrum";

describe("FWI trace spectrum", () => {
  it("matches a direct DFT and integrated Hann-window power", () => {
    const n=512, dt=.0005, input=Array.from({length:n},(_,i)=>Math.sin(2*Math.PI*32*i/n)+.2*Math.cos(2*Math.PI*80*i/n));
    const result=fwiTraceSpectrum(input,dt), mean=input.reduce((a,b)=>a+b,0)/n;
    const window=input.map((_,i)=>.5-.5*Math.cos(2*Math.PI*i/(n-1))), energy=window.reduce((a,b)=>a+b*b,0);
    for (const k of [0, 31, 32, 33, 80, 256]) {
      let re=0,im=0;
      for(let i=0;i<n;i++){const v=(input[i]-mean)*window[i], a=2*Math.PI*k*i/n;re+=v*Math.cos(a);im-=v*Math.sin(a);}
      const expected=(re*re+im*im)*dt/energy*(k===0||k===n/2?1:2);
      expect(Math.abs(result.power[k]-expected)).toBeLessThan(1e-12);
    }
    const integrated=result.power.reduce((a,b)=>a+b,0)*result.frequency_step_hz;
    const timePower=input.reduce((s,v,i)=>s+((v-mean)*window[i])**2,0)/energy;
    expect(integrated).toBeCloseTo(timePower,12);
  });
  it("rejects invalid samples and preserves zero power for a constant trace", () => {
    expect(()=>fwiTraceSpectrum([1,2,NaN,3],.001)).toThrow();
    expect(()=>fwiTraceSpectrum([1,2,3,4],0)).toThrow();
    expect(fwiTraceSpectrum(Array(16).fill(2),.001).power.every(v=>v===0)).toBe(true);
  });
});

describe("observed trace peak", () => {
  it("uses absolute amplitude, original offset and first tie", () => {
    expect(fwiTracePeak([100,-4,4,1,200],1,3)).toBe(0);
    expect(fwiTracePeak([0,1,-9,2],1,3)).toBe(1);
  });
  it("rejects invalid or nonfinite traces", () => {
    expect(()=>fwiTracePeak([1],0,2)).toThrow();
    expect(()=>fwiTracePeak([NaN],0,1)).toThrow();
  });
});

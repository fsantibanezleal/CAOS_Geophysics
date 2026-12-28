import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { responseBin, waveformResponse } from "../lib/waveform-response";
import { WaveformResponseReview } from "../components/WaveformProjectWorkbench";

const arrays=()=>({response_frequency_hz:[0,1,2],response_real:[0,3,-1],response_imag:[0,4,0],
  inverse_real:[0,0.12,-1],inverse_imag:[0,-0.16,0],prefilter_weight:[0,0.5,1]});

describe("sealed waveform response review",()=>{
  it("derives complex magnitudes and principal phases without assigning phase at zero",()=>{
    const p=waveformResponse(arrays());
    expect(p[0]).toEqual({frequency:0,gain:0,phase:null,inverseGain:0,inversePhase:null,weight:0});
    expect(p[1].gain).toBe(5);expect(p[1].phase).toBeCloseTo(53.130102,5);
    expect(p[1].inverseGain).toBeCloseTo(0.2);expect(p[1].inversePhase).toBeCloseTo(-53.130102,5);
    expect(responseBin(p,1.5)).toBe(1);expect(responseBin(p,9)).toBe(2);expect(responseBin(p,-1)).toBe(0);
  });
  it("rejects missing, misaligned, nonfinite or invalid weight data",()=>{
    for(const bad of [{...arrays(),inverse_real:[1]}, {...arrays(),response_frequency_hz:[0,2,1]},
      {...arrays(),response_imag:[0,NaN,0]}, {...arrays(),prefilter_weight:[0,1.1,0]}])
      expect(()=>waveformResponse(bad)).toThrow();
  });
  it.each([false,true])("renders units and zero-phase limits in both languages, Spanish=%s",es=>{
    const html=renderToStaticMarkup(createElement(WaveformResponseReview,{arrays:arrays(),responseUnit:"counts/(m/s)",inverseUnit:"(m/s)/counts",es}));
    expect(html).toContain("counts/(m/s)");expect(html).toContain(es?"indefinida en magnitud cero":"undefined at zero magnitude");
    expect(html).toContain("f [Hz]");
  });
  it("shows an unavailable state for inconsistent arrays",()=>{
    const html=renderToStaticMarkup(createElement(WaveformResponseReview,{arrays:{},responseUnit:"",inverseUnit:"",es:false}));
    expect(html).toContain('role="alert"');
  });
});

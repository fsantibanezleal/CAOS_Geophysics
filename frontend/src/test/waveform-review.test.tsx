import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { waveformReview } from "../lib/waveform-review";
import { WaveformTrace } from "../components/WaveformProjectWorkbench";
import actual from "./fixtures/waveform-authored-calculation.json";

const candidate = {channel_index:0,on_index:2,off_exclusive_index:5,peak_index:3,
  peak_ratio:4.5,on_utc:"2026-01-01T00:00:00.200000Z",on_relative_s:0.2,
  truncated_at_valid_start:false,truncated_at_valid_end:true,phase:null,timing_sigma_s:null};

describe("channel-linked waveform review", () => {
  it("uses conditioning sample indices and preserves exclusive ends and invalid edges", () => {
    const mask=[0,0,1,1,1,1,0], before=JSON.stringify(mask);
    const review=waveformReview([candidate,{...candidate,channel_index:1}],0,10,mask);
    expect(review.rows).toEqual([{on:2,end:5,peak:3,ratio:4.5,utc:candidate.on_utc,
      truncatedStart:false,truncatedEnd:true}]);
    expect(review.edges).toEqual([{start:0,end:0.2,kind:"edge"},{start:0.6,end:0.7,kind:"edge"}]);
    expect(JSON.stringify(mask)).toBe(before);
  });
  it("rejects inconsistent intervals, labels and masks instead of plotting them", () => {
    for (const bad of [{...candidate,peak_index:5},{...candidate,on_relative_s:0.3},
      {...candidate,phase:"P"},{...candidate,on_index:0},{...candidate,peak_ratio:NaN}])
      expect(()=>waveformReview([bad],0,10,[0,0,1,1,1,1,0])).toThrow();
    expect(()=>waveformReview([],0,10,[1,0,1])).toThrow();
    expect(()=>waveformReview(null,0,10,[1])).toThrow();
  });
  it("keeps the authored no-candidate result empty and renders time bands", () => {
    expect(waveformReview(actual.candidates,0,100,[0,1,1,0]).rows).toEqual([]);
    const html=renderToStaticMarkup(createElement(WaveformTrace,{x:[0,0.1,0.2,0.3],y:[1,2,1,0],
      unit:"dimensionless",title:"STA/LTA",cursor:0.1,onCursor:()=>{},
      bands:[{start:0,end:0.1,kind:"edge"},{start:0.1,end:0.2,kind:"candidate"}]}));
    expect(html.match(/<rect /g)).toHaveLength(2);
  });
});

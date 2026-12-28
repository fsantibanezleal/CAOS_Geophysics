import { describe, expect, it } from "vitest";
import { selectEquivalentSources } from "./gravity-source-selection";
import { type SourceStation } from "./gravity-equivalent-sources";
const base={depth:160,damping:0.01,radius:500,spacing:100,height:200};

describe("spatial source selection",()=>{
  const stations:SourceStation[]=Array.from({length:144},(_,i)=>({id:String(i),x:(i%12)*100,y:Math.floor(i/12)*100,z:100,
    value:Math.sin((i%12)/3)+Math.cos(Math.floor(i/12)/4),sigma:0.1,partition:i%17===0?"holdout":"train"}));
  const settings={depths:[100,160],dampings:[0.01],blocks:8,folds:3,seed:42,minCoverage:0.1};
  it("selects only on spatial training folds, preserving the outer holdout",()=>{
    const first=selectEquivalentSources(stations,base,settings);
    const changed=selectEquivalentSources(stations.map(s=>s.partition==="holdout"?{...s,value:s.value+500}:s),base,settings);
    expect(first.selected,JSON.stringify(first.scores)).not.toBeNull();
    expect(changed.selected).toEqual(first.selected);
    expect(changed.scores).toEqual(first.scores);
    expect(changed.fit?.coefficients).toEqual(first.fit?.coefficients);
    expect(changed.fit?.rmse).not.toBe(first.fit?.rmse);
  });
  it("refuses invalid candidate budgets",()=>{
    expect(()=>selectEquivalentSources(stations,base,{...settings,depths:[1,2,3,4],dampings:[1,2]})).toThrow();
    expect(()=>selectEquivalentSources(stations,base,{...settings,folds:1})).toThrow();
  });
});

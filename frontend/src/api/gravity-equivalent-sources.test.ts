import { describe, expect, it } from "vitest";
import { fitEquivalentSources, type SourceStation } from "./gravity-equivalent-sources";
import oracle from "./gravity-equivalent-oracle.json";

describe("bounded browser equivalent sources", () => {
  const stations=oracle.stations as SourceStation[];
  it("matches pinned Harmonica coefficients, predictions and conditional uncertainty", () => {
    const fit=fitEquivalentSources(stations,oracle.settings);
    fit.coefficients.forEach((v,i)=>expect(Math.abs(v-oracle.coefficients[i])).toBeLessThan(2e-6));
    for(const q of oracle.query) {
      const p=fit.predict(q.x,q.y,q.z);
      expect(p.nearest).toBeCloseTo(q.nearest,8);
      if(q.value===null) {expect(p.value).toBeNull();expect(p.sigma).toBeNull();}
      else {expect(p.value).toBeCloseTo(q.value,7);expect(p.sigma).toBeCloseTo(q.sigma!,7);}
    }
  });
  it("does not fit held-out observations and refuses invalid geometry", () => {
    const a=fitEquivalentSources(stations,oracle.settings);
    const b=fitEquivalentSources(stations.map(s=>s.partition==="holdout"?{...s,value:s.value+100}:s),oracle.settings);
    expect(b.coefficients).toEqual(a.coefficients);
    expect(b.rmse).not.toBe(a.rmse);
    expect(a.predict(0,0,-1).reason).toBe("downward_continuation");
    expect(a.predict(1e6,1e6,400).reason).toBe("outside_training_hull");
    expect(()=>fitEquivalentSources(stations.map(s=>({...s,y:0})),oracle.settings)).toThrow();
    expect(()=>fitEquivalentSources(stations,{...oracle.settings,damping:0})).toThrow();
  });
  it("propagates correlated errors without changing the diagonal-weight fit",()=>{
    const covariance={stationIds:stations.map(s=>s.id),citation:"Synthetic shared error control",
      matrix:stations.map((a,i)=>stations.map((b,j)=>i===j?a.sigma**2:0.3*a.sigma*b.sigma))};
    const independent=fitEquivalentSources(stations,oracle.settings), correlated=fitEquivalentSources(stations,oracle.settings,true,covariance);
    expect(correlated.coefficients).toEqual(independent.coefficients);
    const a=independent.predict(250,250,400), b=correlated.predict(250,250,400);
    expect(b.value).toBe(a.value);expect(b.sigma).not.toBe(a.sigma);
    oracle.query.forEach((q,i)=>{const p=correlated.predict(q.x,q.y,q.z);if(oracle.correlatedSigma[i]===null)expect(p.sigma).toBeNull();else expect(p.sigma).toBeCloseTo(oracle.correlatedSigma[i]!,7);});
    const bad=structuredClone(covariance);bad.matrix[0][1]=100;
    expect(()=>fitEquivalentSources(stations,oracle.settings,true,bad)).toThrow(/symmetric/);
    bad.matrix[1][0]=100;
    expect(()=>fitEquivalentSources(stations,oracle.settings,true,bad)).toThrow(/semidefinite/);
  });
});

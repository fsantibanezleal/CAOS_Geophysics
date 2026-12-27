import { describe, expect, it } from "vitest";
import { evaluateGravityPoint, type TransformView } from "./gravity-transform-view";
import oracle from "./gravity-point-oracle.json";

describe("native M01 equivalent-source point evaluation", () => {
  const view = oracle as unknown as TransformView;
  it("matches native Harmonica predictions at three heights", () => {
    oracle.query.forEach(([x,y,z],i) => expect(evaluateGravityPoint(view,x,y,z).value).toBeCloseTo(oracle.values[i],8));
  });
  it("rejects extrapolation, downward continuation and nonfinite coordinates", () => {
    expect(()=>evaluateGravityPoint(view,1e7,1e7,oracle.minimumHeight)).toThrow(/coverage/);
    expect(()=>evaluateGravityPoint(view,0,0,oracle.minimumHeight-1)).toThrow(/Downward/);
    expect(()=>evaluateGravityPoint(view,NaN,0,0)).toThrow();
  });
});

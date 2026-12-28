import { describe, expect, it } from "vitest";
import type { ParsedProfile, ProfileModel } from "../api/profile-local-contracts";
import { profileValidationView } from "../api/profile-validation-view";

function fixture(method: "ert" | "traveltime"): ParsedProfile {
  const model: ProfileModel = { name:"interleaved", values:[], centres:[], coverage:[], unit:"", coverageUnit:"",
    mesh:null, observed:[1,2,3,4], predicted:[1,2,3.001,4.003], residual:[0,0,.001,.003],
    sigma:[1,1,1,1], training:[0,1], held:[2,3], report:{baseline_predicted_t_s:[1,2,3.002,4.006],
      heldout_log_r_rmse:.2,heldout_improvement_vs_homogeneous:.5} };
  return {method, models:[model], rows:[[0,1],[0,2],[1,2],[2,3]], sensors:[], sourceId:"test", verdict:"not-converged",
    result:{engine_report:{baseline:{heldout_log_r_rmse:.4},blocked_validation:{heldout_log_r_rmse:.3,baseline_heldout_log_r_rmse:.5,improvement_vs_homogeneous:.4}}} };
}
describe("profile frozen validation inspection",()=>{
  it("shows both returned ERT gates without inventing blocked rows",()=>{
    expect(profileValidationView(fixture("ert"),0)).toEqual([
      {name:"interleaved",model:.2,baseline:.4,improvement:.5},
      {name:"central_block",model:.3,baseline:.5,improvement:.4}]);
  });
  it("pools actual held travel-time errors and separates shots",()=>{
    const scores=profileValidationView(fixture("traveltime"),0);
    expect(scores.map(s=>s.name)).toEqual(["all_held","1","2"]);
    expect(scores[0].model).toBeCloseTo(Math.sqrt(5),9);
    expect(scores[0].baseline).toBeCloseTo(Math.sqrt(20),9);
    expect(scores[0].improvement).toBeCloseTo(.5,9);
  });
  it("does not fabricate missing baseline predictions",()=>{
    const p=fixture("traveltime");p.models[0].report={};
    expect(profileValidationView(p,0)).toEqual([]);
    expect(profileValidationView(p,1)).toEqual([]);
  });
});

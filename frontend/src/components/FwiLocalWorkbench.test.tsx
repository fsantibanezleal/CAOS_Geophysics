import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { FwiState } from "../api/fwi-local-contracts";
import { fwiHistorySelection, FwiHistoryReadout } from "./FwiLocalWorkbench";

const state: FwiState = {
  history: [0.8, 0.6, 0.4],
  history_records: [
    { phase: "background", cutoff_hz: 3, objective: 0.9, active_relative_mse: 0.8, withheld_relative_mse: 0.7 },
    { phase: "spatial-1", objective: 0.5, active_relative_mse: 0.6, withheld_relative_mse: 0.65 },
    { phase: "spatial-3", cutoff_hz: 8, objective: 0.3, active_relative_mse: 0.4, withheld_relative_mse: 0.5 },
  ],
  frame_history_indices: [0, 2], frame_indices: [0, 2],
  state_identity: { final_frame_index: 1, selected_iteration: 2, frame_quantity: "velocity_m_s", predictions: "final-model" },
  solver: {}, metrics: {}, numerical_verdict: "finite-budget", truth: null, model_recovery_evaluated: false,
};

describe("local FWI history inspection", () => {
  it("links exact saved history indices to velocity frames without interpolating", () => {
    expect(fwiHistorySelection(state, 2)).toEqual({ index: 2, frame: 1, phase: "spatial-3", cutoff: 8,
      objective: 0.3, fitted: 0.4, withheld: 0.5 });
    expect(fwiHistorySelection(state, 1)).toMatchObject({ index: 1, frame: null, cutoff: null, withheld: 0.65 });
    for (const index of [-1, 3, 0.5, NaN]) expect(fwiHistorySelection(state, index)).toBeNull();
  });

  it("only offers a model jump for a recorded frame and labels missing cutoffs", () => {
    const render = (index: number, es = false) => renderToStaticMarkup(
      <FwiHistoryReadout selection={fwiHistorySelection(state, index)!} es={es} onOpenFrame={() => {}}/>);
    expect(render(1)).toContain("No velocity frame was saved");
    expect(render(1)).toContain("No recorded cutoff");
    expect(render(1)).not.toContain("<button");
    expect(render(2)).toContain("Open matching velocity frame");
    expect(render(2, true)).toContain("Abrir estado de velocidad correspondiente");
  });

  it("does not convert missing metrics to zero", () => {
    const missing = { ...state, history_records: [{ phase: "background" }] };
    expect(fwiHistorySelection(missing, 0)).toMatchObject({ objective: null, fitted: null, withheld: null });
  });
});

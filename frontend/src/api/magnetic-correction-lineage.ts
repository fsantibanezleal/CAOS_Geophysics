import type { correctMagneticField } from "./magnetic-field-correction";
import { sharedBaseReference } from "./magnetic-shared-reference";

export type MagneticInputState = "" | "compensated" | "diurnal-corrected" | "anomaly" | "levelled";

/** Admit only observations before both reference corrections, with aligned channels. */
export function magneticCorrectionDeclaration(state: MagneticInputState, aligned: boolean) {
  if (state !== "compensated") throw new Error("Reference correction requires compensated total field before diurnal and main-field removal.");
  if (!aligned) throw new Error("Confirm that reference channels are aligned to each observation in time and location.");
  return { inputState: state, aligned: true as const, fieldUnit: "nT" as const,
    operations: ["subtract base departure", "subtract main field"] as const };
}

/** Preserve the declared shared reference model with the correction handoff. */
export function magneticCorrectionUncertainty(rows: ReturnType<typeof correctMagneticField>, shared: boolean) {
  return shared ? sharedBaseReference(rows) : null;
}

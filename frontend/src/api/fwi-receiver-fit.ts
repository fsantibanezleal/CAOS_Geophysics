import { FWI_METHODS, type FwiAdmission } from "./fwi-local-contracts";

/** Terminal waveform error on the original sample grid, with pooled energies. */
export function fwiReceiverFit(admitted: FwiAdmission, shot: number) {
  const { manifest, arrays } = admitted;
  const [shots, receivers, samples] = manifest.request.observed.shape;
  if (!Number.isInteger(shot) || shot < 0 || shot >= shots) throw new Error("Invalid FWI shot");
  const rows = Array.from({ length: receivers }, (_, receiver) => {
    const offset = (shot * receivers + receiver) * samples;
    const methods = Object.fromEntries(FWI_METHODS.map(method => {
      let observedEnergy = 0, residualEnergy = 0, signedSum = 0;
      const predicted = arrays[`${method}-predicted`];
      for (let i = offset; i < offset + samples; i++) {
        const observed = arrays.observed[i], residual = observed - predicted[i];
        observedEnergy += observed * observed;
        residualEnergy += residual * residual;
        signedSum += residual;
      }
      return [method, { observedEnergy, residualEnergy,
        relativeMse: observedEnergy > 0 ? residualEnergy / observedEnergy : null,
        meanSignedResidual: signedSum / samples }];
    }));
    return { receiver, x: manifest.request.acquisition.receivers_m[receiver][0],
      fitted: manifest.active_receivers[receiver], methods };
  });
  const pooled = Object.fromEntries(FWI_METHODS.map(method => [method,
    Object.fromEntries(([true, false] as const).map(fitted => {
      const group = rows.filter(row => row.fitted === fitted);
      const energy = group.reduce((sum, row) => sum + row.methods[method].observedEnergy, 0);
      const error = group.reduce((sum, row) => sum + row.methods[method].residualEnergy, 0);
      return [fitted ? "fitted" : "withheld", energy > 0 ? error / energy : null];
    }))]));
  return { rows, pooled, sourceX: manifest.request.acquisition.sources_m[shot][0] };
}

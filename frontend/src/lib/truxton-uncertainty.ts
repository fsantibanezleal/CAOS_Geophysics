/** Conditional variance of an unweighted mean under equicorrelated errors.
 * The inputs are station-gravity SDs, not CBA uncertainties.
 */
export function stationMeanSigma(sigmas: readonly number[], rho: number): number {
  if (!sigmas.length || !Number.isFinite(rho) || rho < 0 || rho > 1 ||
      sigmas.some(s => !Number.isFinite(s) || s <= 0))
    throw new RangeError("Positive finite deviations and correlation in [0,1] required");
  const sum = sigmas.reduce((a, s) => a + s, 0);
  const sumSquares = sigmas.reduce((a, s) => a + s * s, 0);
  return Math.sqrt(((1 - rho) * sumSquares + rho * sum * sum) / (sigmas.length ** 2));
}

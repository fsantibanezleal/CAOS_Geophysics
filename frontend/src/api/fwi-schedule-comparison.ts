/** Compare two returned terminal velocity grids without using truth. */
export function fwiScheduleComparison(continuation: ArrayLike<number>, fullBand: ArrayLike<number>) {
  if (!continuation.length || continuation.length !== fullBand.length) throw new Error("Incompatible velocity grids");
  const difference = new Float64Array(continuation.length);
  let sumSquares = 0, signedSum = 0, maxAbsolute = -1, maxIndex = 0;
  for (let i = 0; i < difference.length; i++) {
    if (!Number.isFinite(continuation[i]) || !Number.isFinite(fullBand[i])) throw new Error("Nonfinite velocity");
    const delta = continuation[i] - fullBand[i];
    difference[i] = delta;
    signedSum += delta;
    sumSquares += delta * delta;
    if (Math.abs(delta) > maxAbsolute) { maxAbsolute = Math.abs(delta); maxIndex = i; }
  }
  return { difference, rms: Math.sqrt(sumSquares / difference.length), mean: signedSum / difference.length, maxAbsolute, maxIndex };
}

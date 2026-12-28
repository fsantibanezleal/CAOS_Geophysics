/** Map a stored wavefield time to the nearest recorded receiver sample. */
export function waveFrameSample(frame: number, waveDt: number, sampleDt: number, sampleCount: number): number | null {
  if (!Number.isInteger(frame) || frame < 0 || !Number.isFinite(waveDt) || waveDt <= 0 ||
      !Number.isFinite(sampleDt) || sampleDt <= 0 || !Number.isInteger(sampleCount) || sampleCount < 1) return null;
  return Math.min(sampleCount - 1, Math.max(0, Math.round(frame * waveDt / sampleDt)));
}

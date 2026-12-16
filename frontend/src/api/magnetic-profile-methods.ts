/**
 * Client-side 1D potential-field profile diagnostics.
 *
 * This implements a disclosed profile-domain analytic-signal amplitude after
 * optional Fourier upward continuation. It is not PDEPTH parity and does not
 * infer a geological contact or a source depth.
 */

export type ProfilePeak = {
  sampleIndex: number;
  distanceM: number;
  amplitudeNtPerM: number;
  curvatureNtPerM3: number;
  contactFit: AnalyticSourceShapeFit;
  sheetFit: AnalyticSourceShapeFit;
};

export type AnalyticSourceShapeFit = {
  absoluteVerticalSeparationM: number | null;
  fittedCenterM: number;
  normalizedRmse: number;
  rSquared: number;
  boundaryLimited: boolean;
  separationBoundaryLimited: boolean;
  centerBoundaryLimited: boolean;
};

export type AnalyticSignalProfile = {
  sampleSpacingM: number;
  distanceM: number[];
  amplitudeNtPerM: Array<number | null>;
  horizontalDerivativeNtPerM: Array<number | null>;
  verticalDerivativeNtPerM: Array<number | null>;
  peaks: ProfilePeak[];
  edgeExcludedSamples: number;
};

function nextPowerOfTwo(value: number): number {
  let result = 1;
  while (result < value) result *= 2;
  return result;
}

function fft(real: Float64Array, imaginary: Float64Array, inverse = false): void {
  const n = real.length;
  if (n !== imaginary.length || n < 2 || (n & (n - 1)) !== 0) {
    throw new Error("FFT input length must be equal and a power of two.");
  }
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      [real[i], real[j]] = [real[j], real[i]];
      [imaginary[i], imaginary[j]] = [imaginary[j], imaginary[i]];
    }
  }
  for (let length = 2; length <= n; length *= 2) {
    const angle = (inverse ? 2 : -2) * Math.PI / length;
    const stepReal = Math.cos(angle), stepImaginary = Math.sin(angle);
    for (let start = 0; start < n; start += length) {
      let twiddleReal = 1, twiddleImaginary = 0;
      const half = length >> 1;
      for (let offset = 0; offset < half; offset++) {
        const even = start + offset, odd = even + half;
        const oddReal = real[odd] * twiddleReal - imaginary[odd] * twiddleImaginary;
        const oddImaginary = real[odd] * twiddleImaginary + imaginary[odd] * twiddleReal;
        const evenReal = real[even], evenImaginary = imaginary[even];
        real[even] = evenReal + oddReal;
        imaginary[even] = evenImaginary + oddImaginary;
        real[odd] = evenReal - oddReal;
        imaginary[odd] = evenImaginary - oddImaginary;
        const nextReal = twiddleReal * stepReal - twiddleImaginary * stepImaginary;
        twiddleImaginary = twiddleReal * stepImaginary + twiddleImaginary * stepReal;
        twiddleReal = nextReal;
      }
    }
  }
  if (inverse) {
    for (let i = 0; i < n; i++) {
      real[i] /= n;
      imaginary[i] /= n;
    }
  }
}

function linearTrend(distance: number[], values: number[]): { intercept: number; slope: number } {
  const x0 = distance[0];
  let sumX = 0, sumY = 0, sumXX = 0, sumXY = 0;
  for (let i = 0; i < distance.length; i++) {
    const x = distance[i] - x0, y = values[i];
    sumX += x; sumY += y; sumXX += x * x; sumXY += x * y;
  }
  const n = distance.length, denominator = n * sumXX - sumX * sumX;
  const slope = denominator === 0 ? 0 : (n * sumXY - sumX * sumY) / denominator;
  return { intercept: (sumY - slope * sumX) / n, slope };
}

export function fitAnalyticSignalSourceShape(
  distance: number[], amplitude: Array<number | null>, peakIndex: number,
  windowSamples: number, spacing: number, geometry: "contact" | "sheet",
): AnalyticSourceShapeFit {
  if (!Number.isInteger(windowSamples) || windowSamples < 3 || windowSamples > 51 || windowSamples % 2 !== 1 ||
      !Number.isInteger(peakIndex) || peakIndex < 0 || peakIndex >= amplitude.length ||
      !Number.isFinite(spacing) || spacing <= 0) {
    throw new Error("Source-shape fit requires a valid peak, positive spacing, and an odd window from 3 to 51 samples.");
  }
  const half = (windowSamples - 1) >> 1;
  if (peakIndex - half < 0 || peakIndex + half >= amplitude.length ||
      distance.slice(peakIndex - half, peakIndex + half + 1).some(value => !Number.isFinite(value)) ||
      amplitude.slice(peakIndex - half, peakIndex + half + 1).some(value => value === null || !Number.isFinite(value))) {
    return { absoluteVerticalSeparationM: null, fittedCenterM: distance[peakIndex], normalizedRmse: 1, rSquared: 0,
      boundaryLimited: true, separationBoundaryLimited: true, centerBoundaryLimited: false };
  }
  const xs = Array.from({ length: windowSamples }, (_, index) => (index - half) * spacing);
  const ys = amplitude.slice(peakIndex - half, peakIndex + half + 1) as number[];
  const meanY = ys.reduce((sum, value) => sum + value, 0) / ys.length;
  const totalSquares = ys.reduce((sum, value) => sum + (value - meanY) ** 2, 0);
  const sumY2 = ys.reduce((sum, value) => sum + value * value, 0);
  if (totalSquares <= Number.EPSILON * sumY2 * ys.length) {
    return { absoluteVerticalSeparationM: null, fittedCenterM: distance[peakIndex], normalizedRmse: 1, rSquared: 0,
      boundaryLimited: false, separationBoundaryLimited: false, centerBoundaryLimited: false };
  }
  const minimumDepth = Math.max(spacing * 0.2, 1e-6);
  const maximumDepth = Math.max(minimumDepth * 1.01, half * spacing * 3);
  const depthSteps = 128, centerSteps = 13;
  const minimumLogDepth = Math.log(minimumDepth), maximumLogDepth = Math.log(maximumDepth);
  const evaluate = (depth: number, center: number) => {
    let sumQ = 0, sumQ2 = 0, sumY = 0, sumQY = 0;
    for (let index = 0; index < xs.length; index++) {
      const radius2 = depth * depth + (xs[index] - center) ** 2;
      const q = geometry === "contact" ? 1 / Math.sqrt(radius2) : 1 / radius2;
      sumQ += q; sumQ2 += q * q; sumY += ys[index]; sumQY += q * ys[index];
    }
    const denominator = sumQ2 - sumQ * sumQ / xs.length;
    if (denominator <= Number.EPSILON * sumQ2) return Number.POSITIVE_INFINITY;
    const scale = (sumQY - sumQ * sumY / xs.length) / denominator;
    if (!(scale > 0) || !Number.isFinite(scale)) return Number.POSITIVE_INFINITY;
    const offset = (sumY - scale * sumQ) / xs.length;
    let error = 0;
    for (let index = 0; index < xs.length; index++) {
      const radius2 = depth * depth + (xs[index] - center) ** 2;
      const q = geometry === "contact" ? 1 / Math.sqrt(radius2) : 1 / radius2;
      error += (ys[index] - offset - scale * q) ** 2;
    }
    return error;
  };
  let best = { error: Number.POSITIVE_INFINITY, depth: minimumDepth, center: 0 };
  for (let depthIndex = 0; depthIndex < depthSteps; depthIndex++) {
    const logDepth = minimumLogDepth + (maximumLogDepth - minimumLogDepth) * depthIndex / (depthSteps - 1);
    const depth = Math.exp(logDepth);
    for (let centerIndex = 0; centerIndex < centerSteps; centerIndex++) {
      const center = (centerIndex / (centerSteps - 1) - 0.5) * spacing;
      const error = evaluate(depth, center);
      if (error < best.error) best = { error, depth, center };
    }
  }
  let logDepthStep = (maximumLogDepth - minimumLogDepth) / (depthSteps - 1);
  let centerStep = spacing / (centerSteps - 1);
  for (let refinement = 0; refinement < 3 && Number.isFinite(best.error); refinement++) {
    const bestLogDepth = Math.log(best.depth), previous = best;
    for (let depthIndex = -4; depthIndex <= 4; depthIndex++) {
      const logDepth = Math.max(minimumLogDepth, Math.min(maximumLogDepth, bestLogDepth + depthIndex * logDepthStep / 4));
      const depth = Math.exp(logDepth);
      for (let centerIndex = -4; centerIndex <= 4; centerIndex++) {
        const center = Math.max(-spacing / 2, Math.min(spacing / 2, previous.center + centerIndex * centerStep / 4));
        const error = evaluate(depth, center);
        if (error < best.error) best = { error, depth, center };
      }
    }
    logDepthStep /= 4;
    centerStep /= 4;
  }
  const depthBoundaryTolerance = (maximumLogDepth - minimumLogDepth) / (depthSteps - 1) / 100;
  const separationBoundaryLimited = Math.abs(Math.log(best.depth) - minimumLogDepth) <= depthBoundaryTolerance ||
    Math.abs(Math.log(best.depth) - maximumLogDepth) <= depthBoundaryTolerance;
  const centerBoundaryLimited = Math.abs(Math.abs(best.center) - spacing / 2) <= spacing / centerSteps / 100;
  return {
    absoluteVerticalSeparationM: separationBoundaryLimited || !Number.isFinite(best.error) ? null : best.depth,
    fittedCenterM: distance[peakIndex] + best.center,
    normalizedRmse: Number.isFinite(best.error) && sumY2 > 0 ? Math.sqrt(best.error / sumY2) : 1,
    rSquared: Number.isFinite(best.error) && totalSquares > 0 ? 1 - best.error / totalSquares : 0,
    boundaryLimited: separationBoundaryLimited || centerBoundaryLimited,
    separationBoundaryLimited,
    centerBoundaryLimited,
  };
}

/**
 * Resample an irregular measured traverse at its mean spacing, apply the
 * potential-field Fourier transfer exp(-|k|h), then compute
 * sqrt((dT/ds)^2 + (dT/dz)^2). Missing and repeated samples split the profile;
 * no gap is silently interpolated, and both observations at a duplicate
 * station are unsupported. A cosine edge taper and a 3h edge exclusion expose
 * the finite-profile boundary limitation.
 */
function analyzeCompleteProfile(
  distanceM: number[],
  valuesNt: number[],
  continuationHeightM: number,
  peakWindowSamples = 31,
): AnalyticSignalProfile {
  if (distanceM.length !== valuesNt.length || distanceM.length < 32) {
    throw new Error("Profile coordinates and values must have equal length of at least 32.");
  }
  if (!Number.isFinite(continuationHeightM) || continuationHeightM < 0 || continuationHeightM > 1000) {
    throw new Error("Upward-continuation height must be finite and between 0 and 1000 m.");
  }
  if (!Number.isInteger(peakWindowSamples) || peakWindowSamples < 3 || peakWindowSamples > 51 || peakWindowSamples % 2 !== 1) {
    throw new Error("Peak window must be an odd integer between 3 and 51 samples.");
  }
  for (let i = 0; i < distanceM.length; i++) {
    if (!Number.isFinite(distanceM[i]) || (i > 0 && distanceM[i] < distanceM[i - 1])) {
      throw new Error("Cumulative profile distance must be finite and nondecreasing.");
    }
    if (!Number.isFinite(valuesNt[i])) {
      throw new Error("Analytic-signal segment contains a nonfinite field sample.");
    }
  }

  const n = distanceM.length;
  const spacing = (distanceM[n - 1] - distanceM[0]) / (n - 1);
  if (!(spacing > 0) || !Number.isFinite(spacing)) throw new Error("Profile mean sample spacing is invalid.");
  const source = valuesNt as number[];
  const trend = linearTrend(distanceM, source);
  const uniformDistance = Array.from({ length: n }, (_, i) => distanceM[0] + i * spacing);
  const uniformValues = new Float64Array(n);
  let sourceIndex = 0;
  for (let i = 0; i < n; i++) {
    const x = uniformDistance[i];
    while (sourceIndex < n - 2 && distanceM[sourceIndex + 1] < x) sourceIndex++;
    const fraction = (x - distanceM[sourceIndex]) / (distanceM[sourceIndex + 1] - distanceM[sourceIndex]);
    uniformValues[i] = source[sourceIndex] + fraction * (source[sourceIndex + 1] - source[sourceIndex]);
  }

  // A 5% cosine taper suppresses the periodic seam created by the finite
  // profile FFT. Tapered endpoint neighborhoods are excluded from peaks.
  const taperSamples = Math.max(2, Math.ceil(n * 0.05));
  const fftLength = nextPowerOfTwo(2 * n);
  if (fftLength > 262144) throw new Error("Selected profile exceeds the reviewed 131,072-sample FFT bound.");
  const real = new Float64Array(fftLength), imaginary = new Float64Array(fftLength);
  for (let i = 0; i < n; i++) {
    let taper = 1;
    if (i < taperSamples) taper = 0.5 - 0.5 * Math.cos(Math.PI * i / taperSamples);
    else if (i >= n - taperSamples) taper = 0.5 - 0.5 * Math.cos(Math.PI * (n - 1 - i) / taperSamples);
    real[i] = (uniformValues[i] - (trend.intercept + trend.slope * (uniformDistance[i] - distanceM[0]))) * taper;
  }
  fft(real, imaginary);

  const horizontalReal = new Float64Array(fftLength), horizontalImaginary = new Float64Array(fftLength);
  const verticalReal = new Float64Array(fftLength), verticalImaginary = new Float64Array(fftLength);
  for (let kIndex = 0; kIndex < fftLength; kIndex++) {
    const signedIndex = kIndex <= fftLength / 2 ? kIndex : kIndex - fftLength;
    const k = 2 * Math.PI * signedIndex / (fftLength * spacing);
    const absoluteK = Math.abs(k), gain = Math.exp(-absoluteK * continuationHeightM);
    horizontalReal[kIndex] = -k * imaginary[kIndex] * gain;
    horizontalImaginary[kIndex] = k * real[kIndex] * gain;
    verticalReal[kIndex] = -absoluteK * real[kIndex] * gain;
    verticalImaginary[kIndex] = -absoluteK * imaginary[kIndex] * gain;
  }
  fft(horizontalReal, horizontalImaginary, true);
  fft(verticalReal, verticalImaginary, true);

  const edgeExcludedSamples = Math.max(Math.ceil((peakWindowSamples - 1) / 2), Math.ceil(3 * continuationHeightM / spacing), taperSamples);
  const horizontal: Array<number | null> = Array(n).fill(null);
  const vertical: Array<number | null> = Array(n).fill(null);
  const amplitude: Array<number | null> = Array(n).fill(null);
  for (let i = edgeExcludedSamples; i < n - edgeExcludedSamples; i++) {
    const dh = horizontalReal[i] + trend.slope;
    const dz = verticalReal[i];
    horizontal[i] = dh;
    vertical[i] = dz;
    amplitude[i] = Math.hypot(dh, dz);
  }

  const halfWindow = (peakWindowSamples - 1) >> 1;
  const peaks: ProfilePeak[] = [];
  for (let i = edgeExcludedSamples + halfWindow; i < n - edgeExcludedSamples - halfWindow; i++) {
    const value = amplitude[i];
    if (value === null) continue;
    let maximum = true;
    for (let j = i - halfWindow; j <= i + halfWindow; j++) {
      if (amplitude[j] === null || (j !== i && amplitude[j]! >= value)) { maximum = false; break; }
    }
    if (!maximum) continue;
    const left = amplitude[i - 1]!, center = value, right = amplitude[i + 1]!;
    const curvature = (left - 2 * center + right) / (spacing * spacing);
    const denominator = left - 2 * center + right;
    const offset = denominator === 0 ? 0 : Math.max(-0.5, Math.min(0.5, 0.5 * (left - right) / denominator));
    peaks.push({ sampleIndex: i, distanceM: uniformDistance[i] + offset * spacing,
      amplitudeNtPerM: center - 0.25 * (left - right) * offset,
      curvatureNtPerM3: curvature,
      contactFit: fitAnalyticSignalSourceShape(uniformDistance, amplitude, i, peakWindowSamples, spacing, "contact"),
      sheetFit: fitAnalyticSignalSourceShape(uniformDistance, amplitude, i, peakWindowSamples, spacing, "sheet"),
    });
  }
  return { sampleSpacingM: spacing, distanceM: uniformDistance,
    amplitudeNtPerM: amplitude, horizontalDerivativeNtPerM: horizontal,
    verticalDerivativeNtPerM: vertical, peaks, edgeExcludedSamples };
}

/** Analyze contiguous valid segments independently; never bridge missing source rows. */
export function analyticSignalProfile(
  distanceM: number[],
  valuesNt: Array<number | null>,
  continuationHeightM: number,
  peakWindowSamples = 31,
): AnalyticSignalProfile {
  if (distanceM.length !== valuesNt.length || distanceM.length < 32) {
    throw new Error("Profile coordinates and values must have equal length of at least 32.");
  }
  if (!Number.isFinite(continuationHeightM) || continuationHeightM < 0 || continuationHeightM > 1000) {
    throw new Error("Upward-continuation height must be finite and between 0 and 1000 m.");
  }
  if (!Number.isInteger(peakWindowSamples) || peakWindowSamples < 3 || peakWindowSamples > 51 || peakWindowSamples % 2 !== 1) {
    throw new Error("Peak window must be an odd integer between 3 and 51 samples.");
  }
  for (let i = 0; i < distanceM.length; i++) {
    if (!Number.isFinite(distanceM[i]) || (i > 0 && distanceM[i] < distanceM[i - 1])) {
      throw new Error("Cumulative profile distance must be finite and nondecreasing.");
    }
    if (valuesNt[i] !== null && !Number.isFinite(valuesNt[i])) {
      throw new Error("Profile values must be finite or explicitly missing.");
    }
  }
  const n = distanceM.length;
  let weightedSpacing = 0, analyzedIntervals = 0;
  const amplitudeNtPerM: Array<number | null> = Array(n).fill(null);
  const horizontalDerivativeNtPerM: Array<number | null> = Array(n).fill(null);
  const verticalDerivativeNtPerM: Array<number | null> = Array(n).fill(null);
  const methodDistanceM = [...distanceM];
  const peaks: ProfilePeak[] = [];
  let edgeExcludedSamples = 0;
  const duplicateStation = distanceM.map((value, i) =>
    (i > 0 && value === distanceM[i - 1]) || (i + 1 < n && value === distanceM[i + 1]));
  let start = 0;
  while (start < n) {
    while (start < n && (valuesNt[start] === null || duplicateStation[start])) start++;
    if (start >= n) break;
    let end = start;
    while (end < n && valuesNt[end] !== null && !duplicateStation[end] &&
      (end === start || distanceM[end] > distanceM[end - 1])) end++;
    if (end - start >= 32) {
      const segment = analyzeCompleteProfile(distanceM.slice(start, end), valuesNt.slice(start, end) as number[],
        continuationHeightM, peakWindowSamples);
      weightedSpacing += segment.sampleSpacingM * (segment.distanceM.length - 1);
      analyzedIntervals += segment.distanceM.length - 1;
      for (let i = 0; i < segment.amplitudeNtPerM.length; i++) {
        methodDistanceM[start + i] = segment.distanceM[i];
        amplitudeNtPerM[start + i] = segment.amplitudeNtPerM[i];
        horizontalDerivativeNtPerM[start + i] = segment.horizontalDerivativeNtPerM[i];
        verticalDerivativeNtPerM[start + i] = segment.verticalDerivativeNtPerM[i];
      }
      peaks.push(...segment.peaks.map(peak => ({ ...peak, sampleIndex: peak.sampleIndex + start })));
      edgeExcludedSamples = Math.max(edgeExcludedSamples, segment.edgeExcludedSamples);
    }
    start = end + (end < n ? 1 : 0);
  }
  if (!analyzedIntervals) {
    const positiveSteps = distanceM.slice(1).map((value, i) => value - distanceM[i]).filter(step => step > 0);
    weightedSpacing = positiveSteps.reduce((sum, step) => sum + step, 0);
    analyzedIntervals = positiveSteps.length;
  }
  return { sampleSpacingM: analyzedIntervals ? weightedSpacing / analyzedIntervals : 0, distanceM: methodDistanceM, amplitudeNtPerM,
    horizontalDerivativeNtPerM, verticalDerivativeNtPerM, peaks, edgeExcludedSamples };
}

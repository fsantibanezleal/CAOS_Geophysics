export interface ResponsePoint {
  frequency: number; gain: number; phase: number | null;
  inverseGain: number; inversePhase: number | null; weight: number;
}

/** Derive display magnitudes and principal phases from sealed complex arrays. */
export function waveformResponse(arrays: Record<string, number[]>): ResponsePoint[] {
  const [f, re, im, ir, ii, weight] = ["response_frequency_hz", "response_real", "response_imag",
    "inverse_real", "inverse_imag", "prefilter_weight"].map(name=>arrays[name]);
  if (!f?.length || [re,im,ir,ii,weight].some(a=>!a || a.length!==f.length))
    throw new Error("Incomplete waveform response arrays");
  const phase=(r:number,i:number,g:number)=>g===0?null:Math.atan2(i,r)*180/Math.PI;
  return f.map((frequency,k)=>{
    if (![frequency,re[k],im[k],ir[k],ii[k],weight[k]].every(Number.isFinite) || frequency<0 ||
        (k>0 && frequency<=f[k-1]) || weight[k]<0 || weight[k]>1)
      throw new Error("Invalid waveform response grid");
    const gain=Math.hypot(re[k],im[k]), inverseGain=Math.hypot(ir[k],ii[k]);
    if (!Number.isFinite(gain) || !Number.isFinite(inverseGain)) throw new Error("Invalid waveform response magnitude");
    return {frequency,gain,phase:phase(re[k],im[k],gain),inverseGain,
      inversePhase:phase(ir[k],ii[k],inverseGain),weight:weight[k]};
  });
}

/** Nearest actual FFT bin, with ties resolved toward the lower frequency. */
export function responseBin(points: ResponsePoint[], frequency: number): number {
  if (!points.length || !Number.isFinite(frequency)) throw new Error("Invalid response frequency");
  let lo=0,hi=points.length-1;
  while (lo<hi) {const mid=Math.floor((lo+hi)/2);if(points[mid].frequency<frequency)lo=mid+1;else hi=mid;}
  return lo>0 && frequency-points[lo-1].frequency<=points[lo].frequency-frequency?lo-1:lo;
}

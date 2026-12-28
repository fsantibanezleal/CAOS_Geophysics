/** One-sided Hann-window periodogram of an exact returned acoustic trace. */
export function fwiTraceSpectrum(samples: ArrayLike<number>, dt: number) {
  const n = samples.length;
  if (n < 4 || n > 3200 || !Number.isFinite(dt) || dt <= 0) throw new Error("Invalid trace sampling");
  let size = 1; while (size < n) size *= 2;
  const real = new Float64Array(size), imag = new Float64Array(size);
  let mean = 0, windowEnergy = 0;
  for (let i=0;i<n;i++) { if (!Number.isFinite(samples[i])) throw new Error("Nonfinite trace"); mean += samples[i]/n; }
  for (let i=0;i<n;i++) {
    const w = .5 - .5*Math.cos(2*Math.PI*i/(n-1));
    real[i] = (samples[i]-mean)*w; windowEnergy += w*w;
  }
  for (let i=1,j=0;i<size;i++) {
    let bit=size>>1; for (;j&bit;bit>>=1) j^=bit; j^=bit;
    if (i<j) [real[i],real[j]]=[real[j],real[i]];
  }
  for (let length=2;length<=size;length*=2) {
    const angle=-2*Math.PI/length;
    for (let start=0;start<size;start+=length) for (let j=0;j<length/2;j++) {
      const c=Math.cos(angle*j), s=Math.sin(angle*j), a=start+j, b=a+length/2;
      const re=real[b]*c-imag[b]*s, im=real[b]*s+imag[b]*c;
      real[b]=real[a]-re; imag[b]=imag[a]-im; real[a]+=re; imag[a]+=im;
    }
  }
  const frequencies = Array.from({length:size/2+1},(_,i)=>i/(size*dt));
  const power = frequencies.map((_,i)=>(real[i]**2+imag[i]**2)*dt/windowEnergy*(i===0||i===size/2?1:2));
  return { frequencies, power, fft_size: size, sample_count: n, frequency_step_hz: 1/(size*dt) };
}

/** Locate the first maximum absolute observed sample in an original trace. */
export function fwiTracePeak(values: ArrayLike<number>, offset: number, count: number) {
  if (!Number.isSafeInteger(offset) || !Number.isSafeInteger(count) || offset < 0 || count < 1 || offset + count > values.length)
    throw new Error("Invalid trace bounds");
  let index = 0, magnitude = -1;
  for (let i = 0; i < count; i++) {
    const value = values[offset + i];
    if (!Number.isFinite(value)) throw new Error("Nonfinite trace");
    if (Math.abs(value) > magnitude) { magnitude = Math.abs(value); index = i; }
  }
  return index;
}

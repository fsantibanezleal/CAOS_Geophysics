import type { correctMagneticField } from "./magnetic-field-correction";

/** The same uncertain base reference is subtracted from every observation. */
export function sharedBaseReference(rows:ReturnType<typeof correctMagneticField>) {
  if(!rows.length)throw new Error("No observations for shared-reference propagation.");
  const reference=rows[0].base_reference_nt, shared=rows[0].base_reference_sigma_nt;
  if(rows.some(r=>r.base_reference_nt!==reference||r.base_reference_sigma_nt!==shared))
    throw new Error("Shared reference value and standard deviation must be identical across rows.");
  const n=rows.length, mean=rows.reduce((a,r)=>a+r.anomaly_nt/n,0);
  // The shared reference has coefficient +1 in every corrected anomaly.
  const independentVariance=rows.reduce((a,r)=>a+(r.total_sigma_nt**2+r.base_sigma_nt**2+r.main_field_sigma_nt**2)/n**2,0);
  const marginalVariance=rows.reduce((a,r)=>a+r.sigma_nt**2/n**2,0);
  const sharedVariance=shared**2;
  if(![mean,independentVariance,marginalVariance,sharedVariance].every(Number.isFinite))throw new Error("Nonfinite covariance propagation.");
  return {schema:"magnetic-shared-base-reference-1" as const, count:n, reference_nt:reference,
    reference_sigma_nt:shared, mean_nt:mean, independent_mean_sigma_nt:Math.sqrt(independentVariance),
    shared_mean_sigma_nt:Math.sqrt(independentVariance+sharedVariance),
    incorrectly_independent_mean_sigma_nt:Math.sqrt(marginalVariance),
    covariance_definition:"C = diag(s_total² + s_base² + s_main²) + s_reference² 11ᵀ; other errors independent"};
}

/** Weighted linear fit to original occupations, with an estimated intercept.
 * Reported SDs are treated as independent only for this conditional fit.
 */
export function gravityRepeatTrend(records: {time_utc:string; gravity_mgal:number; sigma_mgal:number}[]) {
  if (records.length < 2) return null;
  const times = records.map(r => Date.parse(r.time_utc));
  if (times.some(t => !Number.isFinite(t)) || records.some(r => !Number.isFinite(r.gravity_mgal) || !Number.isFinite(r.sigma_mgal) || r.sigma_mgal <= 0)) return null;
  const yearMs = 365.25 * 86400000, origin = Math.min(...times), base = records[0].gravity_mgal;
  const x = times.map(t => (t-origin)/yearMs), y = records.map(r => r.gravity_mgal-base);
  const weights = records.map(r => 1/(r.sigma_mgal*r.sigma_mgal));
  const sum = weights.reduce((a,b)=>a+b,0);
  if (!Number.isFinite(sum) || sum <= 0) return null;
  const mx = x.reduce((a,v,i)=>a+weights[i]*v,0)/sum, my = y.reduce((a,v,i)=>a+weights[i]*v,0)/sum;
  const xx = x.reduce((a,v,i)=>a+weights[i]*(v-mx)**2,0);
  if (!(xx > 0) || !Number.isFinite(xx)) return null;
  const slope = x.reduce((a,v,i)=>a+weights[i]*(v-mx)*(y[i]-my),0)/xx;
  const intercept = my-slope*mx, fitted = x.map(v=>intercept+slope*v);
  const residuals = y.map((v,i)=>v-fitted[i]);
  const chi2 = residuals.reduce((a,v,i)=>a+weights[i]*v*v,0);
  if (![slope,intercept,chi2,...fitted,...residuals].every(Number.isFinite)) return null;
  return {slope, fitted, residuals, chi2, degreesOfFreedom:records.length-2, conditionalSlopeSigma:Math.sqrt(1/xx)};
}

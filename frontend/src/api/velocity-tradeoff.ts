import { calculateVelocityInBrowser, type VelocityRequest } from "./velocity-browser";

export function velocityTradeoff(request: VelocityRequest) {
  const lambdas = [...new Set([request.lambda / 100, request.lambda / 10, request.lambda, request.lambda * 10, request.lambda * 100]
    .map(v => Math.min(1e6, Math.max(1.000001e-6, v))))].sort((a,b) => a-b);
  return { method: "Independent bounded inversions on the same observations" as const,
    points: lambdas.map(lambda => {
      const result = calculateVelocityInBrowser({ ...request, lambda });
      const v = result.velocity_m_s;
      // Scaled slowness relative to the depth reference, as in the objective.
      const q = v.map((row,z) => row.map(value => 1000 * (1/value - 1/(2000 + .35*(z+.5)*50))));
      let roughness = 0;
      for (let z=0; z<16; z++) for (let x=0; x<16; x++) {
        if (x<15) roughness += (q[z][x+1]-q[z][x])**2;
        if (z<15) roughness += (q[z+1][x]-q[z][x])**2;
      }
      return { lambda, data_chi_square: result.metrics.data_chi_square,
        roughness, damping: q.flat().reduce((s,x) => s + .01*x*x, 0), kkt_relative: result.metrics.kkt_relative };
    }) };
}

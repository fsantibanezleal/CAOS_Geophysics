export type MagneticCrossing={line_a:string;role_a:string;line_b:string;role_b:string;
  easting_m:number;northing_m:number;value_a:number;value_b:number;sensor_height_difference_a_minus_b_m:number};

/** Constant flight-line offsets relative to declared reference ties. No tie offsets are fitted. */
export function levelMagneticTies(crossings:MagneticCrossing[], flightIds:string[], heldoutTieIds:string[],maxHeightDifference:number) {
  const flights=new Set(flightIds), heldout=new Set(heldoutTieIds);
  if(!flights.size||flights.size!==flightIds.length||!heldout.size||heldout.size!==heldoutTieIds.length)
    throw new Error("Declare distinct flight lines and at least one held-out reference tie.");
  if(!Number.isFinite(maxHeightDifference)||maxHeightDifference<0)throw new Error("Declare a nonnegative height tolerance in metres.");
  const pairs=crossings.map(c=>{
    if(![c.easting_m,c.northing_m,c.value_a,c.value_b,c.sensor_height_difference_a_minus_b_m].every(Number.isFinite)||
      !((c.role_a==="flight"&&c.role_b==="tie")||(c.role_b==="flight"&&c.role_a==="tie")))
      throw new Error("Expected finite flight/tie crossover values.");
    const flight=c.role_a==="flight"?c.line_a:c.line_b, tie=c.role_a==="tie"?c.line_a:c.line_b;
    if(!flights.has(flight)||!tie)throw new Error("Crossover refers to an unknown flight or empty tie.");
    const difference=c.role_a==="flight"?c.value_a-c.value_b:c.value_b-c.value_a;
    if(!Number.isFinite(difference))throw new Error("Nonfinite crossover difference.");
    return {flight,tie,easting_m:c.easting_m,northing_m:c.northing_m,
      heightDifference:Math.abs(c.sensor_height_difference_a_minus_b_m),
      difference};
  });
  const ties=new Set(pairs.map(p=>p.tie));
  if([...heldout].some(t=>!ties.has(t))||[...ties].every(t=>heldout.has(t)))
    throw new Error("Hold out known ties and retain at least one training tie.");
  const stats=new Map(flightIds.map(f=>[f,{sum:0,count:0}]));
  for(const p of pairs)if(!heldout.has(p.tie)&&p.heightDifference<=maxHeightDifference){const s=stats.get(p.flight)!;s.sum+=p.difference;s.count++;}
  const offsets=flightIds.map(flight=>{const s=stats.get(flight)!;
    if(!Number.isFinite(s.sum))throw new Error("Nonfinite flight offset.");
    return {flight,trainingCount:s.count,offset:s.count?s.sum/s.count:null};});
  const byFlight=new Map(offsets.map(o=>[o.flight,o.offset]));
  const residuals=pairs.map(p=>({...p,partition:heldout.has(p.tie)?"heldout" as const:"training" as const,
    correctedDifference:p.heightDifference>maxHeightDifference||byFlight.get(p.flight)==null?null:p.difference-byFlight.get(p.flight)!}));
  const validation=residuals.filter(p=>p.partition==="heldout"&&p.correctedDifference!==null);
  const rmse=(values:number[])=>values.length?Math.sqrt(values.reduce((s,v)=>s+v*v,0)/values.length):null;
  return {schema:"magnetic-tie-leveling-1" as const,method:"constant flight offset; unweighted training crossover mean; ties fixed" as const,
    maxHeightDifference,heldoutTieIds:[...heldout],offsets,residuals,validation:{total:residuals.filter(p=>p.partition==="heldout").length,
      supported:validation.length,beforeRmse:rmse(validation.map(p=>p.difference)),
      afterRmse:rmse(validation.map(p=>p.correctedDifference!))}};
}

export function leveledMagneticCsv(samples:Array<{line_id:string;role:string;easting_m:number;northing_m:number;
  sensor_height_m:number;sample_order:number;value:number}>, fit:ReturnType<typeof levelMagneticTies>) {
  const offsets=new Map(fit.offsets.map(o=>[o.flight,o.offset]));
  const quote=(v:string|number)=>`"${String(v).replace(/"/g,'""')}"`;
  return ["easting,northing,line_id,line_role,sensor_height_m,sample_order,value",
    ...samples.map(s=>{
      const offset=s.role==="flight"?offsets.get(s.line_id):0;
      if(offset==null)throw new Error(`Flight ${s.line_id} has no training crossover; cannot export a complete leveled survey.`);
      return [s.easting_m,s.northing_m,s.line_id,s.role,s.sensor_height_m,s.sample_order,s.value-offset].map(quote).join(",");
    })].join("\n");
}

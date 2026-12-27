import { fitEquivalentSources, validateSourceCovariance, type SourceCovariance, type SourceSettings, type SourceStation } from "./gravity-equivalent-sources";

export type SelectionSettings={depths:number[];dampings:number[];blocks:number;folds:number;seed:number;minCoverage:number};
export type CandidateScore={depth:number;damping:number;score:number|null;folds:{covered:number;total:number;score:number|null}[];reason:string|null};

/** Spatial blocked selection. Outer holdout observations never enter any fold. */
export function selectEquivalentSources(stations:SourceStation[], base:SourceSettings, config:SelectionSettings, covariance?:SourceCovariance) {
  const {depths,dampings,blocks,folds,seed,minCoverage}=config;
  if(!depths.length||!dampings.length||depths.length*dampings.length>6||new Set(depths).size!==depths.length||new Set(dampings).size!==dampings.length||
     !Number.isInteger(blocks)||blocks<2||blocks>12||!Number.isInteger(folds)||folds<2||folds>4||!Number.isSafeInteger(seed)||seed<0||seed>2147483647||
     !Number.isFinite(minCoverage)||minCoverage<0.1||minCoverage>1)throw new Error("Invalid bounded spatial-selection settings.");
  const train=stations.filter(s=>s.partition==="train");
  if(covariance)validateSourceCovariance(stations,covariance);
  if(train.length<20)throw new Error("Spatial selection requires at least 20 outer-training stations.");
  const xmin=Math.min(...train.map(s=>s.x)), xmax=Math.max(...train.map(s=>s.x));
  const ymin=Math.min(...train.map(s=>s.y)), ymax=Math.max(...train.map(s=>s.y));
  if(xmin===xmax||ymin===ymax)throw new Error("Training geometry must span both axes.");
  const foldFor=(s:SourceStation)=>{
    const ix=Math.min(blocks-1,Math.floor((s.x-xmin)/(xmax-xmin)*blocks));
    const iy=Math.min(blocks-1,Math.floor((s.y-ymin)/(ymax-ymin)*blocks));
    let h=(Math.imul(ix+1,73856093)^Math.imul(iy+1,19349663)^seed)>>>0;
    h=Math.imul(h^(h>>>16),0x45d9f3b)>>>0;h=(h^(h>>>16))>>>0;
    return h%folds;
  };
  const assignments=train.map(foldFor), scores:CandidateScore[]=[];
  for(const depth of depths)for(const damping of dampings){
    const candidate:CandidateScore={depth,damping,score:null,folds:[],reason:null};
    let sum=0,count=0;
    try{
      for(let f=0;f<folds;f++){
        const subset=train.map((s,i)=>({...s,partition:assignments[i]===f?"holdout" as const:"train" as const}));
        const model=fitEquivalentSources(subset,{...base,depth,damping},false);
        let square=0,covered=0,total=0;
        subset.forEach((s,i)=>{if(s.partition!=="holdout")return;total++;const p=model.predictions[i];
          if(p.value!==null){square+=((p.value-s.value)/s.sigma)**2;covered++;}});
        candidate.folds.push({covered,total,score:covered?Math.sqrt(square/covered):null});
        if(covered<3||covered/total<minCoverage)throw new Error("Insufficient supported spatial validation stations.");
        sum+=square;count+=covered;
      }
      candidate.score=Math.sqrt(sum/count);
    }catch(e){candidate.reason=e instanceof Error?e.message:String(e);}
    scores.push(candidate);
  }
  const ranked=scores.filter(s=>s.score!==null).sort((a,b)=>a.score!-b.score!||a.depth-b.depth||a.damping-b.damping);
  if(!ranked.length)return {scores,selected:null,fit:null};
  const selected=ranked[0];
  return {scores,selected:{depth:selected.depth,damping:selected.damping},fit:fitEquivalentSources(stations,{...base,depth:selected.depth,damping:selected.damping},true,covariance)};
}

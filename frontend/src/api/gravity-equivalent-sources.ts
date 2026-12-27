/** Fixed-parameter equivalent-source ridge fit. Coordinates in metres, gravity in mGal. */
export type SourceStation = { id:string; x:number; y:number; z:number; value:number; sigma:number; partition:"train"|"holdout"|"masked"; reason?:string };
export type SourceSettings = { depth:number; damping:number; radius:number; spacing:number; height:number };
export type SourceCovariance = { stationIds:string[]; matrix:number[][]; citation:string };
export type SourcePrediction = { x:number; y:number; z:number; value:number|null; sigma:number|null; nearest:number; reason:string|null };
export type SourceFit = { stations:SourceStation[]; predictions:SourcePrediction[]; grid:SourcePrediction[]; coefficients:number[]; sources:[number,number,number][]; rmse:number|null; coveredHoldout:number; settings:SourceSettings; predict:(x:number,y:number,z:number)=>SourcePrediction };
type XY = [number,number];
const cross = (a:XY,b:XY,c:XY) => (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
function hull(points:XY[]):XY[] {
  const sorted=[...points].sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
  const half=(p:XY[])=>{const h:XY[]=[]; for(const v of p){while(h.length>1&&cross(h[h.length-2],h[h.length-1],v)<=0)h.pop();h.push(v);}return h;};
  return [...half(sorted).slice(0,-1),...half(sorted.reverse()).slice(0,-1)];
}
function factor(q:number[][]) {
  const n=q.length, l=Array.from({length:n},()=>new Float64Array(n));
  for(let i=0;i<n;i++) for(let j=0;j<=i;j++){
    let v=q[i][j]; for(let k=0;k<j;k++)v-=l[i][k]*l[j][k];
    if(i===j){if(!Number.isFinite(v)||v<=0)throw new Error("Ridge system is not numerically positive definite.");l[i][j]=Math.sqrt(v);}
    else l[i][j]=v/l[j][j];
  }
  return (rhs:ArrayLike<number>)=>{
    const v=Float64Array.from(rhs);
    for(let i=0;i<n;i++){for(let j=0;j<i;j++)v[i]-=l[i][j]*v[j];v[i]/=l[i][i];}
    for(let i=n-1;i>=0;i--){for(let j=i+1;j<n;j++)v[i]-=l[j][i]*v[j];v[i]/=l[i][i];}
    if(v.some(x=>!Number.isFinite(x)))throw new Error("Nonfinite ridge solution.");
    return v;
  };
}
/** Check symmetry, marginal SDs and positive semidefiniteness without adding a nugget. */
export function validateSourceCovariance(stations:SourceStation[], covariance:SourceCovariance) {
  const n=stations.length, c=covariance.matrix;
  if(!covariance.citation.trim()||covariance.stationIds.length!==n||covariance.stationIds.some((id,i)=>id!==stations[i].id)||
    !Array.isArray(c)||c.length!==n||c.some(r=>!Array.isArray(r)||r.length!==n||r.some(v=>!Number.isFinite(v))))
    throw new Error("Covariance requires a citation and a finite station-ordered square matrix.");
  const scale=Math.max(...c.map((r,i)=>r[i]));
  if(!(scale>0))throw new Error("Covariance requires positive marginal variances.");
  const tol=scale*1e-10, l=Array.from({length:n},()=>new Float64Array(n));
  for(let i=0;i<n;i++){
    if(c[i][i]<=0||Math.abs(c[i][i]-stations[i].sigma**2)>Math.max(1e-12,1e-8*c[i][i]))throw new Error("Covariance diagonal must match station SD squared.");
    for(let j=0;j<=i;j++){
      if(Math.abs(c[i][j]-c[j][i])>Math.max(1e-12,1e-10*scale))throw new Error("Covariance must be symmetric.");
      let v=c[i][j];for(let k=0;k<j;k++)v-=l[i][k]*l[j][k];
      if(i===j){if(v< -tol)throw new Error("Covariance must be positive semidefinite.");l[i][j]=Math.sqrt(Math.max(0,v));}
      else if(l[j][j]>0)l[i][j]=v/l[j][j];
      else if(Math.abs(v)>tol)throw new Error("Covariance must be positive semidefinite.");
    }
  }
}
export function fitEquivalentSources(stations:SourceStation[], settings:SourceSettings, makeGrid=true, covariance?:SourceCovariance):SourceFit {
  const {depth,damping,radius,spacing,height}=settings;
  if(stations.length<20||stations.length>160||new Set(stations.map(s=>s.id)).size!==stations.length)
    throw new Error("Provide 20–160 uniquely identified stations.");
  if(![depth,damping,radius,spacing,height].every(Number.isFinite)||depth<10||depth>10000||damping<1e-8||damping>1e8||radius<1||radius>20000||spacing<1)
    throw new Error("Invalid fixed-source settings.");
  for(const s of stations) if(!s.id||![s.x,s.y,s.z,s.value,s.sigma].every(Number.isFinite)||s.sigma<=0||
    !["train","holdout","masked"].includes(s.partition)||(s.partition==="masked"&&!s.reason?.trim()))
    throw new Error("Invalid station, uncertainty or partition.");
  if(new Set(stations.map(s=>s.x+","+s.y)).size!==stations.length)throw new Error("Duplicate metric coordinates.");
  if(covariance)validateSourceCovariance(stations,covariance);
  if(Math.max(...stations.map(s=>s.x))-Math.min(...stations.map(s=>s.x))>20000||
     Math.max(...stations.map(s=>s.y))-Math.min(...stations.map(s=>s.y))>20000||height<Math.max(...stations.map(s=>s.z)))
    throw new Error("Extent exceeds 20 km or requested height is below a receiver.");
  const train=stations.filter(s=>s.partition==="train"), hold=stations.filter(s=>s.partition==="holdout");
  const trainIndices=stations.flatMap((s,i)=>s.partition==="train"?[i]:[]);
  const boundary=hull(train.map(s=>[s.x,s.y]));
  if(train.length<12||hold.length<3||boundary.length<3)throw new Error("Need 12 noncollinear training and 3 holdout stations.");
  const z=Math.min(...train.map(s=>s.z))-depth;
  const sources=train.map(s=>[s.x,s.y,z] as [number,number,number]);
  const kernel=(x:number,y:number,h:number)=>sources.map(([a,b,c])=>1/Math.hypot(x-a,y-b,h-c));
  const j=train.map(s=>kernel(s.x,s.y,s.z)), n=train.length;
  // StandardScaler(with_mean=False) still estimates centred population variance.
  const scale=Array.from({length:n},(_,k)=>{
    const mean=j.reduce((a,r)=>a+r[k],0)/n;
    const sd=Math.sqrt(j.reduce((a,r)=>a+(r[k]-mean)**2,0)/n);
    return sd>Number.EPSILON*Math.abs(mean) ? sd : 1;
  });
  const a=j.map(r=>r.map((v,k)=>v/scale[k])), weights=train.map(s=>1/s.sigma**2);
  const q=Array.from({length:n},(_,k)=>Array.from({length:n},(_,m)=>
    a.reduce((sum,r,i)=>sum+r[k]*weights[i]*r[m],k===m?damping:0)));
  const solve=factor(q), rhs=Array.from({length:n},(_,k)=>a.reduce((sum,r,i)=>sum+r[k]*weights[i]*train[i].value,0));
  const beta=solve(rhs), coefficients=Array.from(beta,(v,k)=>v/scale[k]);
  const evaluate=(x:number,y:number,h:number,station=false):SourcePrediction=>{
    const nearest=Math.min(...train.map(s=>Math.hypot(s.x-x,s.y-y)));
    const outside=boundary.some((p,i)=>cross(p,boundary[(i+1)%boundary.length],[x,y]) < -1e-8);
    if (![x,y,h].every(Number.isFinite)) throw new Error("Query coordinates must be finite.");
    const reason=!station&&h<Math.max(...stations.map(s=>s.z))?"downward_continuation":outside?"outside_training_hull":nearest>radius?"outside_coverage_radius":h<=z?"below_source_plane":null;
    if(reason)return {x,y,z:h,value:null,sigma:null,nearest,reason};
    const k=kernel(x,y,h), value=k.reduce((sum,v,i)=>sum+v*coefficients[i],0);
    // Inner selection scores predictions only. Conditional errors are computed
    // for the selected final fit, never used to choose a candidate.
    if(!makeGrid)return {x,y,z:h,value,sigma:null,nearest,reason:null};
    const v=solve(k.map((u,i)=>u/scale[i]));
    let variance=0;const influences=new Float64Array(n);
    for(let i=0;i<n;i++){
      const influence=a[i].reduce((sum,entry,k)=>sum+entry*v[k],0)*weights[i];
      influences[i]=influence;
      if(!covariance)variance+=(influence*train[i].sigma)**2;
    }
    if(covariance)for(let i=0;i<n;i++)for(let j=0;j<n;j++)variance+=influences[i]*covariance.matrix[trainIndices[i]][trainIndices[j]]*influences[j];
    if(variance< -1e-10)throw new Error("Negative propagated variance.");
    if(!Number.isFinite(value)||!Number.isFinite(variance))throw new Error("Nonfinite prediction.");
    return {x,y,z:h,value,sigma:Math.sqrt(Math.max(0,variance)),nearest,reason:null};
  };
  const predict=(x:number,y:number,h:number)=>evaluate(x,y,h);
  const predictions=stations.map(s=>s.partition==="masked"?{x:s.x,y:s.y,z:s.z,value:null,sigma:null,nearest:0,reason:s.reason||"user_mask"}:evaluate(s.x,s.y,s.z,true));
  const xmin=Math.min(...train.map(s=>s.x)), xmax=Math.max(...train.map(s=>s.x)), ymin=Math.min(...train.map(s=>s.y)), ymax=Math.max(...train.map(s=>s.y));
  const nx=Math.floor((xmax-xmin)/spacing)+1, ny=Math.floor((ymax-ymin)/spacing)+1;
  if(nx<3||ny<3||nx*ny>2500)throw new Error("Grid must contain 3+ nodes per axis and at most 2,500 nodes.");
  const grid:SourcePrediction[]=[];
  if(makeGrid)for(let iy=0;iy<ny;iy++)for(let ix=0;ix<nx;ix++)grid.push(predict(xmin+ix*spacing,ymin+iy*spacing,height));
  const residual=stations.flatMap((s,i)=>s.partition==="holdout"&&predictions[i].value!==null?[predictions[i].value!-s.value]:[]);
  return {stations,predictions,grid,coefficients,sources,rmse:residual.length?Math.sqrt(residual.reduce((a,v)=>a+v*v,0)/residual.length):null,coveredHoldout:residual.length,settings,predict};
}

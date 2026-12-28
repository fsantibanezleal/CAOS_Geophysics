/** Bounded GXF 3 comparison in a caller-confirmed common projected frame. */
export type MagneticGxf={nx:number;ny:number;x0:number;y0:number;dx:number;dy:number;values:Float64Array;dummy:number};
export function parseMagneticGxf(text:string):MagneticGxf {
  const lines=text.replace(/^\uFEFF/,"").split(/\r?\n/), fields=new Map<string,string[]>();
  let gridAt=-1, key="";
  for(let i=0;i<lines.length;i++){
    const line=lines[i].trim();
    if(line==="#GRID"){gridAt=i+1;break;}
    if(line.startsWith("#")){
      key=line.slice(1).toUpperCase();
      if(fields.has(key))throw new Error("Duplicate GXF header: "+key);
      fields.set(key,[]);
    }else if(key&&line)fields.get(key)!.push(line);
  }
  const scalar=(k:string,fallback?:number)=>{
    const v=fields.get(k);
    if(!v&&fallback!==undefined)return fallback;
    if(v?.length!==1)throw new Error("Invalid GXF "+k);
    const n=Number(v[0]);if(!Number.isFinite(n))throw new Error("Invalid GXF "+k);return n;
  };
  const nx=scalar("POINTS"),ny=scalar("ROWS"),x0=scalar("XORIGIN",0),y0=scalar("YORIGIN",0);
  const dx=scalar("PTSEPARATION",1),dy=scalar("RWSEPARATION",1),dummy=scalar("DUMMY",Infinity);
  if(gridAt<0||scalar("GTYPE",0)!==0||scalar("SENSE",1)!==1||scalar("ROTATION",0)!==0||!Number.isSafeInteger(nx)||!Number.isSafeInteger(ny)||
    nx<2||ny<2||nx*ny>2_000_000||dx<=0||dy<=0)throw new Error("Only bounded, unrotated, bottom-left GXF grids are supported.");
  const transformText=fields.get("TRANSFORM")?.join(" ");
  const parts=transformText?.match(/^([^,\s]+)[,\s]+([^,\s]+)(?:[,\s]+(?:"([^"]*)"|([^,\s]+)))?$/);
  const transform=parts?[Number(parts[1]),Number(parts[2])]:[1,0];
  const valueUnit=parts?.[3]??parts?.[4];
  if((transformText!==undefined&&!parts)||!transform.every(Number.isFinite)||transform[0]===0||
    (valueUnit!==undefined&&valueUnit.toLowerCase()!=="nt"))throw new Error("Invalid GXF nT value transform.");
  const unit=fields.get("UNIT_LENGTH")?.join(" ");
  if(unit&&!/^m\s*,\s*1(?:\.0*)?$/.test(unit))throw new Error("GXF coordinates must be in metres.");
  const values=new Float64Array(nx*ny);
  let index=0;
  for(let i=gridAt;i<lines.length;i++){
    const line=lines[i].trim();if(!line||line.startsWith("$"))continue;
    for(const token of line.split(/\s+/)){
      const n=Number(token);
      if(index>=values.length||!Number.isFinite(n))throw new Error("Invalid GXF grid values.");
      const value=n*transform[0]+transform[1];
      if(n!==dummy&&!Number.isFinite(value))throw new Error("GXF transform overflow.");
      values[index++]=n===dummy?NaN:value;
    }
  }
  if(index!==values.length)throw new Error("GXF grid length mismatch.");
  return {nx,ny,x0,y0,dx,dy,values,dummy};
}

export function compareMagneticGxf(grid:MagneticGxf,x:number[],y:number[],local:number[][],mask:boolean[][]){
  if(local.length!==y.length||mask.length!==y.length||x.length*y.length>250000||
    !x.every(Number.isFinite)||!y.every(Number.isFinite))throw new Error("Invalid local grid.");
  let count=0,excluded=0,sum=0,absolute=0,squared=0;
  const differences:(number|null)[][]=[];
  for(let j=0;j<y.length;j++){
    if(local[j].length!==x.length||mask[j].length!==x.length)throw new Error("Invalid local grid shape.");
    const row:(number|null)[]=[];
    for(let i=0;i<x.length;i++){
      if(!mask[j][i]){row.push(null);continue;}
      if(!Number.isFinite(local[j][i]))throw new Error("Nonfinite local value.");
      const u=(x[i]-grid.x0)/grid.dx,v=(y[j]-grid.y0)/grid.dy;
      if(u<0||v<0||u>grid.nx-1||v>grid.ny-1){excluded++;row.push(null);continue;}
      const a=Math.min(Math.floor(u),grid.nx-2),b=Math.min(Math.floor(v),grid.ny-2),du=u-a,dv=v-b;
      const z=[grid.values[b*grid.nx+a],grid.values[b*grid.nx+a+1],grid.values[(b+1)*grid.nx+a],grid.values[(b+1)*grid.nx+a+1]];
      if(!z.every(Number.isFinite)){excluded++;row.push(null);continue;}
      const reference=(1-dv)*((1-du)*z[0]+du*z[1])+dv*((1-du)*z[2]+du*z[3]);
      const d=local[j][i]-reference;
      if(!Number.isFinite(d))throw new Error("Nonfinite comparison.");
      row.push(d);count++;sum+=d;absolute+=Math.abs(d);squared+=d*d;
    }
    differences.push(row);
  }
  if(!count||![sum,absolute,squared].every(Number.isFinite))throw new Error("No finite overlapping cells or numerical overflow.");
  return {compared:count,excluded,mean:sum/count,mae:absolute/count,rmse:Math.sqrt(squared/count),differences};
}

import coefficients from "../data/igrf14coeffs.txt?raw";

/** IAGA IGRF-14, Schmidt semi-normalized coefficients, WGS84 geodetic input. */
const degree=13, radians=Math.PI/180, referenceRadiusKm=6371.2;
const terms=coefficients.split(/\r?\n/).filter(line=>/^[gh]\s/.test(line)).map(line=>{
  const [kind,ns,ms,...values]=line.trim().split(/\s+/);
  return {kind,n:Number(ns),m:Number(ms),values:values.map(Number)};
});
if(terms.length!==195 || terms.some(t=>t.values.length!==27 || !t.values.every(Number.isFinite)))
  throw new Error("Invalid IGRF-14 coefficient table.");

export type IgrfField={north_nt:number;east_nt:number;down_nt:number;horizontal_nt:number;total_nt:number;declination_deg:number;inclination_deg:number};

/** Decimal years 1900–2030, longitude east, ellipsoidal height in kilometres. */
export function igrf14(latitude:number,longitude:number,heightKm:number,year:number):IgrfField {
  if(![latitude,longitude,heightKm,year].every(Number.isFinite)||Math.abs(latitude)>90||Math.abs(longitude)>180||
    heightKm < -1 || heightKm > 600 || year<1900 || year>2030)
    throw new Error("Use latitude ±90°, longitude ±180°, ellipsoidal height −1 to 600 km and year 1900 to 2030.");
  const lat=latitude*radians, lon=longitude*radians, a=6378.137, f=1/298.257223563, e2=f*(2-f);
  const s=Math.sin(lat), c=Math.cos(lat), N=a/Math.sqrt(1-e2*s*s);
  const rho=(N+heightKm)*c, z=(N*(1-e2)+heightKm)*s, radius=Math.hypot(rho,z);
  const geocentricLat=Math.atan2(z,rho), theta=Math.PI/2-geocentricLat;
  const ct=Math.cos(theta), st=Math.sin(theta), delta=lat-geocentricLat;
  const matrix=()=>Array.from({length:degree+1},()=>new Float64Array(degree+1));
  const p=matrix(), d=matrix();
  p[0][0]=1; p[1][0]=ct; p[1][1]=st; d[1][0]=-st; d[1][1]=ct;
  for(let n=2;n<=degree;n++){
    const q=Math.sqrt(1-1/(2*n));
    p[n][n]=q*st*p[n-1][n-1];
    d[n][n]=q*(ct*p[n-1][n-1]+st*d[n-1][n-1]);
    for(let m=0;m<n;m++){
      const b=Math.sqrt((n-1+m)*(n-1-m)), den=Math.sqrt((n+m)*(n-m));
      p[n][m]=((2*n-1)*ct*p[n-1][m]-b*(m<n-1?p[n-2][m]:0))/den;
      d[n][m]=((2*n-1)*(ct*d[n-1][m]-st*p[n-1][m])-b*(m<n-1?d[n-2][m]:0))/den;
    }
  }
  const epoch=Math.min(25,Math.floor((year-1900)/5)), fraction=(year-(1900+5*epoch))/5;
  let north=0,east=0,down=0;
  const g=matrix(), h=matrix();
  for(const t of terms){
    const value=epoch===25?t.values[25]+(year-2025)*t.values[26]:
      t.values[epoch]+fraction*(t.values[epoch+1]-t.values[epoch]);
    (t.kind==="g"?g:h)[t.n][t.m]=value;
  }
  for(let n=1;n<=degree;n++){
    const radial=(referenceRadiusKm/radius)**(n+2);
    for(let m=0;m<=n;m++){
      const cm=Math.cos(m*lon), sm=Math.sin(m*lon), v=g[n][m]*cm+h[n][m]*sm;
      north+=radial*v*d[n][m];
      down-=radial*(n+1)*v*p[n][m];
      // The derivative supplies the finite pole limit for order one.
      const ratio=Math.abs(st)>1e-10?p[n][m]/st:(m===1?d[n][m]*ct:0);
      east+=radial*m*(g[n][m]*sm-h[n][m]*cm)*ratio;
    }
  }
  const northG=north*Math.cos(delta)+down*Math.sin(delta), downG=down*Math.cos(delta)-north*Math.sin(delta);
  const horizontal=Math.hypot(northG,east), total=Math.hypot(horizontal,downG);
  return {north_nt:northG,east_nt:east,down_nt:downG,horizontal_nt:horizontal,total_nt:total,
    declination_deg:Math.atan2(east,northG)/radians,inclination_deg:Math.atan2(downG,horizontal)/radians};
}

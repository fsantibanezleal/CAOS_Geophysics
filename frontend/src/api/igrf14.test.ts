import { describe, expect, it } from "vitest";
import { igrf14 } from "./igrf14";

// IAGA-VMOD/IGRF14eval sha_lib.py at 2899280ffbec7cae12e19fbcaa04ed9609092729.
// Independently evaluated against the NOAA coefficient table, in geodetic N/E/down nT.
const cases=[
  [0,0,0,2025,27456.62176276022,-1926.54858286548,-15997.35290436313],
  [45,-75,0.3,2027.5,18495.88705131785,-4187.09545446521,49377.71116913034],
  [-33.45,-70.67,0.6,2020,19465.49963297326,456.46606126501,-13451.39733070248],
  [89.9,120,10,1902.5,1121.64150218343,3496.80222507642,56709.69540374477],
  [-90,0,0,2030,14238.24810967486,-8988.56770328538,-51367.79870173852],
  [60,180,400,2013.25,14751.99251578497,1082.818786521,42411.40934830947],
  [0,90,-1,1995,39185.3899901652,-1750.54470039927,-14826.03316175676],
];
describe("IGRF-14 synthesis",()=>{
  it.each(cases)("matches IAGA synthesis at %s, %s, %s km, %s",(lat,lon,height,year,n,e,d)=>{
    const f=igrf14(lat,lon,height,year);
    expect(f.north_nt).toBeCloseTo(n,5);
    expect(f.east_nt).toBeCloseTo(e,5);
    expect(f.down_nt).toBeCloseTo(d,5);
    expect(f.total_nt).toBeCloseTo(Math.hypot(n,e,d),5);
  });
  it("rejects unsupported dates, coordinates and heights",()=>{
    for(const [lat,lon,height,year] of [[91,0,0,2025],[0,181,0,2025],[0,0,601,2025],[0,0,0,2031],[NaN,0,0,2025]])
      expect(()=>igrf14(lat,lon,height,year)).toThrow();
  });
});

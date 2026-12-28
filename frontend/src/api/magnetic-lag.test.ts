import { describe, expect, it } from "vitest";
import { alignMagneticLag, lagHandoff, LAG_COLUMNS } from "./magnetic-lag";

const csv=(rows:Array<Array<string|number>>)=>LAG_COLUMNS.join(",")+"\n"+rows.map(r=>r.join(",")).join("\n");
describe("magnetic navigation lag",()=>{
  it("interpolates navigation only within a line and preserves field values",()=>{
    const input=csv([0,1,2,5].map((t,i)=>["F","flight",i,t,10*t,2*t,100+t,50+i]));
    const result=alignMagneticLag(input,.5,1);
    expect(result.excluded).toEqual([{row:0,reason:"outside_navigation"},{row:3,reason:"navigation_gap"}]);
    expect(result.rows[0]).toMatchObject({easting_m:5,sensor_height_m:100.5,value_nt:51});
    expect(lagHandoff(result.rows)).toContain('"5"');
  });
  it("rejects duplicate times and never interpolates between lines",()=>{
    const row=["F","flight",0,0,0,0,10,1];
    expect(()=>alignMagneticLag(csv([row,row]),0,1)).toThrow();
    expect(alignMagneticLag(csv([row,["T","tie",0,1,9,9,10,2]]),.5,2).rows).toHaveLength(0);
  });
  it("accepts surveys above the gravity station limit and rejects nonfinite interpolation",()=>{
    const rows=Array.from({length:10001},(_,i)=>["F","flight",i,i,i,0,10,50]);
    expect(alignMagneticLag(csv(rows),0,1).rows).toHaveLength(10001);
    expect(()=>alignMagneticLag(csv([["F","flight",0,0,-1e308,0,10,50],
      ["F","flight",1,1,1e308,0,10,50]]),.5,1)).toThrow(/Nonfinite/);
  });
});

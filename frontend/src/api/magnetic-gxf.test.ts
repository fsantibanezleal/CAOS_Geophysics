import { describe, expect, it } from "vitest";
import { compareMagneticGxf, parseMagneticGxf } from "./magnetic-gxf";

const gxf="#POINTS\n2\n#ROWS\n2\n#SENSE\n1\n#XORIGIN\n0\n#YORIGIN\n0\n#PTSEPARATION\n10\n#RWSEPARATION\n10\n#TRANSFORM\n2 1\n#DUMMY\n-999\n#GRID\n0 1\n2 3";
describe("magnetic GXF comparison",()=>{
  it("applies the value transform and bilinear interpolation in physical coordinates",()=>{
    const grid=parseMagneticGxf(gxf);
    const result=compareMagneticGxf(grid,[5],[5],[[7]],[[true]]);
    expect(result).toMatchObject({compared:1,excluded:0,mean:3,mae:3,rmse:3,differences:[[3]]});
  });
  it("excludes dummy cells and rejects unsupported geometry and malformed data",()=>{
    const grid=parseMagneticGxf(gxf.replace("2 3","2 -999"));
    expect(()=>compareMagneticGxf(grid,[5],[5],[[7]],[[true]])).toThrow(/overlapping/);
    expect(()=>parseMagneticGxf(gxf.replace("#SENSE\n1","#SENSE\n-1"))).toThrow();
    expect(()=>parseMagneticGxf(gxf+" 4")).toThrow();
    expect(()=>parseMagneticGxf(gxf.replace("2 3","2"))).toThrow();
  });
  it("accepts the specified comma-delimited nT transform and metre factor",()=>{
    const grid=parseMagneticGxf(gxf.replace("2 1",'0.01,56000,"nT"').replace("#GRID","#UNIT_LENGTH\nm,1.0\n#GRID"));
    expect(grid.values[3]).toBeCloseTo(56000.03);
    expect(()=>parseMagneticGxf(gxf.replace("#GRID","#GTYPE\n3\n#GRID"))).toThrow();
    expect(()=>parseMagneticGxf(gxf.replace("2 1",'2,1,"uT"'))).toThrow();
    expect(()=>parseMagneticGxf(gxf.replace("#GRID","#UNIT_LENGTH\nft,0.3048\n#GRID"))).toThrow();
  });
});

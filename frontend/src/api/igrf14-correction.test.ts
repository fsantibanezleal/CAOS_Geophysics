import { describe, expect, it } from "vitest";
import { correctWithIgrf14, IGRF14_INPUT_COLUMNS } from "./igrf14-correction";

const header=IGRF14_INPUT_COLUMNS.join(",");
const row="10,20,L1,flight,100,1,50000,50003,50000,1,2,2,4,0,0,0,2025";
describe("IGRF magnetic correction",()=>{
  it("evaluates the main field per observation and preserves model provenance",()=>{
    const result=correctWithIgrf14(header+"\n"+row,true);
    expect(result.rows[0].main_field_nt).toBeCloseTo(Math.hypot(27456.62176276022,-1926.54858286548,-15997.35290436313),5);
    expect(result.rows[0].anomaly_nt).toBeCloseTo(49997-result.rows[0].main_field_nt,8);
    expect(result.rows[0].sigma_nt).toBe(5);
    expect(result.model).toMatchObject({name:"IGRF-14",evaluations:[{latitude:0,longitude:0,heightKm:0,year:2025}]});
  });
  it("rejects missing location, invalid dates and undeclared covariance",()=>{
    expect(()=>correctWithIgrf14(header+"\n"+row.replace(",2025",",2031"),true)).toThrow();
    expect(()=>correctWithIgrf14(header+"\n"+row,false)).toThrow(/independent/);
    expect(()=>correctWithIgrf14(header+"\n"+row.replace(",0,0,0,2025",",,0,0,2025"),true)).toThrow(/latitude/);
  });
});

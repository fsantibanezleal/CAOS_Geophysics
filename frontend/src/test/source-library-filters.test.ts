import { describe, expect, it } from "vitest";
import { filterSources } from "../components/SourceLibrary";
import ledger from "../../../data/source-ledger.json";

describe("source catalogue facets", () => {
  it("combines physical quantity, format, acquisition and rights without losing records", () => {
    const all=filterSources("","all","all","all","all",false);
    expect(all).toHaveLength(ledger.sources.length);
    const first=ledger.sources.find(item=>item.quantity)!;
    const expected=all.filter(item=>item.quantity===first.quantity&&item.format===first.format&&item.acquisition===first.acquisition&&item.rights_decision===first.rights_decision);
    expect(filterSources("",first.rights_decision,first.quantity!,first.format,first.acquisition,false)).toEqual(expected);
  });
  it("matches separate terms and accented Spanish text without changing rights", () => {
    const matches=filterSources("simpeg gravedad","all","all","all","all",true);
    expect(matches.length).toBeGreaterThan(0);
    expect(filterSources("SIMPEG gravity","all","all","all","all",false).length).toBeGreaterThan(0);
    expect(filterSources("inexistenteXYZ","all","all","all","all",true)).toEqual([]);
    expect(matches.every(item=>item.provider.toLowerCase().includes("simpeg"))).toBe(true);
  });
  it("searches translated quantities and acquisition labels", () => {
    const rows = filterSources("anomalía Bouguer importación manual", "all", "all", "all", "all", true);
    expect(rows.map(r => r.source_id)).toContain("usgs-truxton-gravity");
    expect(rows.every(r => r.acquisition === "manual")).toBe(true);
  });
});

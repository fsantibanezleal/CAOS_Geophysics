import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ run: vi.fn(), hash: vi.fn() }));
vi.mock("../api/mt-local", () => ({ runMtLocal: mocks.run }));
vi.mock("../api/mt-file-identity", () => ({ hashSelectedEdi: mocks.hash }));
import { canExploreStation, nearestFrequency, screenMtCollection, type StationScreen } from "../api/mt-collection";
import type { MtLocalOptions } from "../api/mt-local";

const options: MtLocalOptions = { units: "mt", sign_convention: "+", variance_convention: "complex",
  rotation: "preserve", rotation_reference: null };
const hash = "a".repeat(64);
const file = (name: string) => new File([new Uint8Array(200)], name);
function preview(id: string) {
  const matrix = [[0, 1], [-1, 0]], sigma = [[1, 1], [1, 1]];
  return { schema: "caos/edi-preflight-preview/v1", id, one_d_inversion_eligible: false,
    frequencies_hz: [1, 10], tensor: { real: [matrix, matrix], imag: [matrix, matrix],
      sigma: [sigma, sigma], rotation_deg: [0, 0] },
    provenance: { source_sha256: hash, source_bytes: 200, official_parser_verified: false },
    compatibility: { xx_component_wrms: 0, yy_component_wrms: 0, antisymmetry_conservative_wrms: 0,
      threshold: 3, passes_screen: true },
    browser_execution: { lane: "browser-local-preliminary", original_sha256: hash,
      source_sha256: Object.fromEntries(["edi_preflight", "electromagnetics", "geology", "mt_local_inverse"]
        .map(k => [k, hash])) } };
}

beforeEach(() => { mocks.run.mockReset(); mocks.hash.mockReset().mockResolvedValue(hash); });
describe("local EDI collection", () => {
  it("retains each source, rejects duplicate station identities and keeps failed files", async () => {
    mocks.run.mockResolvedValueOnce(preview("S1")).mockResolvedValueOnce(preview("s1"))
      .mockRejectedValueOnce(new Error("invalid EDI"));
    const rows = await screenMtCollection([file("a.edi"), file("b.edi"), file("bad.edi")], options, new AbortController().signal);
    expect(rows.map(r => r.status)).toEqual(["duplicate_station", "duplicate_station", "error"]);
    expect(rows[2].error).toBe("invalid EDI");
    expect(rows.every(r => r.sha256 === hash)).toBe(true);
  });
  it("rejects worker identity substitution and canonical score disagreement", async () => {
    const wrong = preview("S1"); wrong.browser_execution.original_sha256 = "b".repeat(64);
    const badScore = preview("S2"); badScore.compatibility.xx_component_wrms = 2;
    mocks.run.mockResolvedValueOnce(wrong).mockResolvedValueOnce(badScore);
    const rows = await screenMtCollection([file("a.edi"), file("b.edi")], options, new AbortController().signal);
    expect(rows.map(r => r.status)).toEqual(["error", "error"]);
    expect(rows[0].error).toContain("identity");
    expect(rows[1].error).toContain("disagree");
  });
  it("aborts without returning partial results and enforces bounds", async () => {
    const controller = new AbortController(); controller.abort();
    await expect(screenMtCollection([file("a.edi"), file("b.edi")], options, controller.signal)).rejects.toThrow();
    await expect(screenMtCollection([file("a.edi")], options, new AbortController().signal)).rejects.toThrow();
    expect(mocks.run).not.toHaveBeenCalled();
  });
  it("links nearest original samples on irregular grids without interpolation", () => {
    expect(nearestFrequency([1, 4, 100], 15)).toBe(1);
    expect(nearestFrequency([1, 4, 100], 200)).toBe(2);
    expect(() => nearestFrequency([0, 1], 2)).toThrow();
  });
  it("admits only unique passing stations with the solver frequency budget", () => {
    const p = preview("S1");
    const row: StationScreen = { filename: "s.edi", sha256: hash, bytes: 200, status: "screened",
      preview: { ...p, frequencies_hz: Array.from({ length: 12 }, (_, i) => i + 1) }, scores: p.compatibility };
    expect(canExploreStation(row)).toBe(true);
    expect(canExploreStation({ ...row, status: "duplicate_station" })).toBe(false);
    expect(canExploreStation({ ...row, status: "error" })).toBe(false);
    expect(canExploreStation({ ...row, scores: { ...p.compatibility, passes_screen: false } })).toBe(false);
    for (const n of [2, 65]) expect(canExploreStation({ ...row,
      preview: { ...row.preview!, frequencies_hz: Array.from({ length: n }, (_, i) => i + 1) } })).toBe(false);
  });
});

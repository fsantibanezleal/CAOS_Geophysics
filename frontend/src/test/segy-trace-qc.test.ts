import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import { parseSegyTraceQc, segyTraceSamples, segySourceGathers, segyGatherRaster, type SegyDeclaration } from "../api/segy-trace-qc";
import fixtures from "./fixtures/segy-rev1-qc.json";

const hash = (bytes: ArrayBuffer) => createHash("sha256").update(new Uint8Array(bytes)).digest("hex");
const bytes = (base64: string): ArrayBuffer => Uint8Array.from(Buffer.from(base64, "base64")).buffer;
const declaration = (sha256: string): SegyDeclaration => ({ sha256, sources: 2, receivers: 2, intervalUs: 1000, samples: 4, scalar: -100 });

describe("SEG-Y rev1 Python reader parity", () => {
  it.each(fixtures)("links measured gathers to original trace samples for format $qc.sample_format_code", fixture => {
    const buffer = bytes(fixture.base64), digest = hash(buffer);
    const qc = parseSegyTraceQc(buffer, declaration(digest), digest), groups = segySourceGathers(qc);
    expect(groups).toHaveLength(2);
    expect(groups.flatMap(group => group.traces.map(trace => trace.index)).sort((a,b)=>a-b)).toEqual([0,1,2,3]);
    for (const group of groups) {
      const indices = group.traces.map(trace => trace.index);
      const raster = segyGatherRaster(buffer, qc, indices, 2);
      expect(raster.rows).toBe(2);
      for (let col = 0; col < indices.length; col++) {
        const samples = fixture.samples[indices[col]];
        for (let row = 0; row < 2; row++) {
          const bin = samples.slice(row * 2, row * 2 + 2);
          const peak = bin.reduce((best, value) => Math.abs(value) > Math.abs(best) ? value : best, 0);
          expect(raster.values[row * indices.length + col]).toBeCloseTo(peak, 5);
        }
      }
    }
    expect(() => segyGatherRaster(buffer, qc, [0, 0])).toThrow();
    expect(() => segyGatherRaster(buffer, qc, [qc.trace_count])).toThrow();
  });
  it.each(fixtures)("matches format $qc.sample_format_code and original samples", fixture => {
    const buffer = bytes(fixture.base64), digest = hash(buffer);
    const qc = parseSegyTraceQc(buffer, declaration(digest), digest);
    expect(qc).toEqual(fixture.qc);
    fixture.samples.forEach((samples, index) => expect(segyTraceSamples(buffer, qc, index)).toEqual(samples));
    expect(() => segyTraceSamples(buffer, qc, qc.trace_count)).toThrow();
  });
  it("rejects hash, declaration, header, geometry, sample and length mismatches", () => {
    const fixture = fixtures[2], original = bytes(fixture.base64), digest = hash(original), d = declaration(digest);
    expect(() => parseSegyTraceQc(original, d, "0".repeat(64))).toThrow();
    for (const change of [{ sources: 3 }, { receivers: 1 }, { intervalUs: 999 }, { samples: 5 }, { scalar: 0 }, { scalar: 100 }])
      expect(() => parseSegyTraceQc(original, { ...d, ...change }, digest)).toThrow();
    for (const [offset, value] of [[3500, 512], [3502, 0], [3504, 1], [3254, 2], [3224, 1], [3688, 2], [3714, 5]]) {
      const changed = original.slice(0); new DataView(changed).setUint16(offset, value, false);
      const sha = hash(changed); expect(() => parseSegyTraceQc(changed, declaration(sha), sha)).toThrow();
    }
    const nan = original.slice(0); new DataView(nan).setFloat32(3840, NaN, false);
    const nanHash = hash(nan); expect(() => parseSegyTraceQc(nan, declaration(nanHash), nanHash)).toThrow();
    const short = original.slice(0, -1), shortHash = hash(short);
    expect(() => parseSegyTraceQc(short, declaration(shortHash), shortHash)).toThrow();
    const duplicate = original.slice(0), view = new DataView(duplicate);
    for (let i = 0; i < 16; i++) view.setUint8(3600 + 256 + 72 + i, view.getUint8(3600 + 72 + i));
    const dupHash = hash(duplicate); expect(() => parseSegyTraceQc(duplicate, declaration(dupHash), dupHash)).toThrow();
  });
});

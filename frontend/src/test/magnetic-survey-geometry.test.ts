import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { buildMagneticSurveyLines, MagneticSurveyGeometry, measuredLineProfile, type MagneticSurveySample } from "../components/MagneticSurveyGeometry";

const sample = (row: number, line_id: string, role: "flight" | "tie", order: number, easting_m: number, northing_m: number, value: number): MagneticSurveySample => ({ row, line_id, role, sample_order: order, easting_m, northing_m, value, sensor_height_m: 100 + row });

describe("M03 measured acquisition geometry", () => {
  it("groups exact original samples and orders them by declared acquisition order", () => {
    const lines = buildMagneticSurveyLines([sample(2, "F1", "flight", 2, 6, 8, 32), sample(0, "F1", "flight", 0, 0, 0, 30), sample(1, "F1", "flight", 1, 3, 4, 31), sample(3, "T1", "tie", 0, 0, 8, 33)]);
    expect(lines.map(line => `${line.role}:${line.samples[0].line_id}`)).toEqual(["flight:F1", "tie:T1"]);
    expect(lines[0].samples.map(point => point.row)).toEqual([0, 1, 2]);
    expect(lines[0].samples.map(point => point.value)).toEqual([30, 31, 32]);
    expect(measuredLineProfile(lines[0]).map(point => point.distance_m)).toEqual([0, 5, 10]);
    expect(measuredLineProfile(lines[0]).map(point => point.row)).toEqual([0, 1, 2]);
  });

  it("rejects a duplicated declared sample order instead of drawing an ambiguous path", () => {
    expect(() => buildMagneticSurveyLines([sample(0, "F1", "flight", 1, 0, 0, 1), sample(1, "F1", "flight", 1, 1, 0, 2)])).toThrow("duplicate acquisition order");
  });

  it.each([false, true])("renders actual flight paths, tie-line symbology and measured profiles (Spanish=%s)", es => {
    const samples = [sample(0, "F1", "flight", 0, 0, 0, 30), sample(1, "F1", "flight", 1, 3, 4, 31), sample(2, "F1", "flight", 2, 6, 8, 32), sample(3, "T1", "tie", 0, 0, 8, 33)];
    const html = renderToStaticMarkup(createElement(MagneticSurveyGeometry, { samples, crs: "EPSG:26711", unit: "nT", es }));
    expect(html).toContain("magnetic-measured-map");
    expect(html).toContain("magnetic-line-profile");
    expect(html).toContain("stroke-dasharray=\"7 5\"");
    expect(html).toContain("EPSG:26711");
    expect(html).toContain(es ? "Geometría medida" : "Measured survey geometry");
    expect(html).toContain(es ? "fila fuente" : "source row");
    expect(html).toContain("F1");
  });
});

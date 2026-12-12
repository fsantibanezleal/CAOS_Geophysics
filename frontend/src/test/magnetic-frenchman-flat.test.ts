import { describe, expect, it } from "vitest";
import { cumulativeFrenchmanDistance, nonuniformProfileDerivative, parseFrenchmanProfileCsv } from "../api/magnetic-frenchman-flat";

const header = ["source_line_number", "survey_line_id", "source_date_section", "Diurnal_nT", "Mag_nT", "BaseMag_nT", "SensorHt_m", "Time_UTC", "x_UTMmNAD27", "y_UTMmNAD27", "DATE", "Notes", "Mag_nT_qc", "Diurnal_nT_qc"];

describe("Frenchman Flat measured profile contract", () => {
  it("parses exact source identities and provider missing markers without interpolation", () => {
    const rows = [
      [10, "A", "1999/01/02", "*", "50001", "50000", "3.2", "00:00:01", "1000", "2000", "01/02/99", 'note, "quoted"', "present", "missing_provider_marker"],
      [11, "A", "1999/01/02", "2", "50002", "50000", "3.3", "00:00:02", "1003", "2004", "01/02/99", "", "present", "present"],
    ];
    const csv = `${header.join(",")}\n${rows.map(row => row.map(value => {
      const text = String(value);
      return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
    }).join(",")).join("\n")}\n`;
    const parsed = parseFrenchmanProfileCsv(csv, "A", 2);
    expect(parsed.map(row => row.source_line_number)).toEqual([10, 11]);
    expect(parsed[0].Diurnal_nT).toBeNull();
    expect(parsed[0].Notes).toBe('note, "quoted"');
    expect(parsed[1].Diurnal_nT).toBe(2);
    expect(cumulativeFrenchmanDistance(parsed)).toEqual([0, 5]);
  });

  it("rejects rows reordered, assigned to another profile, or with the wrong count", () => {
    const csv = `${header.join(",")}\n10,A,1999/01/02,1,50001,50000,3,00:00:01,1000,2000,01/02/99,,present,present\n`;
    expect(() => parseFrenchmanProfileCsv(csv, "B", 1)).toThrow("identity or order");
    expect(() => parseFrenchmanProfileCsv(csv, "A", 2)).toThrow("row count");
    expect(() => parseFrenchmanProfileCsv(csv + "9,A,1999/01/02,1,50001,50000,3,00:00:01,1000,2000,01/02/99,,present,present\n", "A", 2)).toThrow("identity or order");
  });

  it("recovers an exact quadratic derivative at uneven spacing, including endpoints", () => {
    const x = [0, 1, 3, 7, 8];
    const derivative = nonuniformProfileDerivative(x, x.map(value => value * value + 2 * value + 4));
    derivative.forEach((value, i) => expect(value).toBeCloseTo([2, 4, 8, 16, 18][i], 12));
  });

  it("marks derivatives unsupported when the three-point stencil crosses a duplicate station or missing field", () => {
    expect(nonuniformProfileDerivative([0, 1, 1, 3], [0, 1, 2, 3])).toEqual([null, null, null, null]);
    expect(nonuniformProfileDerivative([0, 1, 3, 7, 8], [0, null, 9, 49, 64])).toEqual([null, null, null, 14, 16]);
    expect(() => nonuniformProfileDerivative([0, 2, 1], [0, 4, 1])).toThrow("nondecreasing");
  });

});

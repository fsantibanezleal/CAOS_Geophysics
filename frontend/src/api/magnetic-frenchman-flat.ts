import { gunzipSync } from "fflate";

export type FrenchmanProfileRef = {
  line_id: string; records: number; path: string; bytes: number; sha256: string;
  uncompressed_bytes: number; uncompressed_sha256: string;
};
export type FrenchmanProfileManifest = {
  schema: "inverse-earth.usgs-frenchman-flat-profile-bundle/v1";
  source_id: string; citation: string; source_url: string; rights_decision: string;
  source_bytes: number; source_sha256: string; normalized_csv_bytes: number; normalized_csv_sha256: string;
  records: number; profile_count: number; fields: string[]; profile_order: string;
  channel_closure: {
    equation: string; definition: string; closure_mean_nT: number; closure_mae_nT: number;
    closure_max_abs_nT: number; closure_within_0_01_nT: number; valid_closure_count: number;
  };
  profiles: FrenchmanProfileRef[];
  overview: { path: string; records: number };
  limitations: string[];
};
export type FrenchmanPreviewPoint = {
  source_row_index: number; line_id: string; easting_m: number; northing_m: number; diurnal_nT: number | null;
};
export type FrenchmanOverview = {
  schema: "inverse-earth.usgs-frenchman-flat-map-overview/v1";
  source_id: string; source_sha256: string; coordinate_reference: string; display_decimation: string;
  profiles: Array<{
    line_id: string; sample_count: number; preview_samples: FrenchmanPreviewPoint[];
    profile_path: string; profile_bytes: number; profile_sha256: string;
    closure_mean_nT: number | null; closure_mae_nT: number | null; closure_max_abs_nT: number;
    closure_within_0_01_nT: number; sensor_height_min_m: number | null; sensor_height_max_m: number | null;
  }>;
};
export type FrenchmanObservation = {
  source_line_number: number; survey_line_id: string; source_date_section: string;
  Diurnal_nT: number | null; Mag_nT: number | null; BaseMag_nT: number | null;
  SensorHt_m: number; Time_UTC: string; x_UTMmNAD27: number; y_UTMmNAD27: number;
  DATE: string; Notes: string; Mag_nT_qc: string; Diurnal_nT_qc: string;
};

function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], value = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { value += '"'; i++; }
      else if (ch === '"') quoted = false;
      else value += ch;
    } else if (ch === '"' && value.length === 0) quoted = true;
    else if (ch === ",") { row.push(value); value = ""; }
    else if (ch === "\n") { row.push(value.endsWith("\r") ? value.slice(0, -1) : value); rows.push(row); row = []; value = ""; }
    else value += ch;
  }
  if (quoted) throw new Error("Frenchman Flat profile CSV ends inside a quoted field.");
  if (value.length || row.length) { row.push(value.endsWith("\r") ? value.slice(0, -1) : value); rows.push(row); }
  return rows;
}

function numeric(value: string, field: string): number | null {
  if (value === "*") return null;
  const result = Number(value);
  if (!Number.isFinite(result)) throw new Error(`Frenchman Flat field ${field} is not finite.`);
  return result;
}

export function parseFrenchmanProfileCsv(text: string, expectedLine: string, expectedRows: number): FrenchmanObservation[] {
  const rows = parseCsv(text);
  const header = rows.shift();
  if (!header || new Set(header).size !== header.length || rows.length !== expectedRows) throw new Error("Frenchman Flat profile CSV has a wrong header or row count.");
  const index = new Map(header.map((field, i) => [field, i]));
  const required = ["source_line_number", "survey_line_id", "source_date_section", "Diurnal_nT", "Mag_nT", "BaseMag_nT", "SensorHt_m", "Time_UTC", "x_UTMmNAD27", "y_UTMmNAD27", "DATE", "Notes", "Mag_nT_qc", "Diurnal_nT_qc"];
  if (required.some(field => !index.has(field))) throw new Error("Frenchman Flat profile CSV is missing required source fields.");
  let lastSourceLine = 0;
  const output: FrenchmanObservation[] = [];
  for (const fields of rows) {
    if (fields.length !== header.length) throw new Error("Frenchman Flat profile row width differs from its CSV header.");
    const get = (name: string) => fields[index.get(name)!];
    const sourceLine = numeric(get("source_line_number"), "source_line_number");
    if (!Number.isSafeInteger(sourceLine) || sourceLine! <= lastSourceLine || get("survey_line_id") !== expectedLine) throw new Error("Frenchman Flat source-row identity or order is invalid.");
    lastSourceLine = sourceLine!;
    const height = numeric(get("SensorHt_m"), "SensorHt_m"), east = numeric(get("x_UTMmNAD27"), "x_UTMmNAD27"), north = numeric(get("y_UTMmNAD27"), "y_UTMmNAD27");
    if (height === null || east === null || north === null) throw new Error("Frenchman Flat coordinate or sensor-height values are missing.");
    output.push({ source_line_number: sourceLine!, survey_line_id: expectedLine,
      source_date_section: get("source_date_section"), Diurnal_nT: numeric(get("Diurnal_nT"), "Diurnal_nT"),
      Mag_nT: numeric(get("Mag_nT"), "Mag_nT"), BaseMag_nT: numeric(get("BaseMag_nT"), "BaseMag_nT"),
      SensorHt_m: height, Time_UTC: get("Time_UTC"), x_UTMmNAD27: east, y_UTMmNAD27: north,
      DATE: get("DATE"), Notes: get("Notes"), Mag_nT_qc: get("Mag_nT_qc"), Diurnal_nT_qc: get("Diurnal_nT_qc") });
  }
  return output;
}

export function cumulativeFrenchmanDistance(points: Pick<FrenchmanObservation, "x_UTMmNAD27" | "y_UTMmNAD27">[]): number[] {
  const distance = new Array<number>(points.length).fill(0);
  for (let i = 1; i < points.length; i++) {
    distance[i] = distance[i - 1] + Math.hypot(points[i].x_UTMmNAD27 - points[i - 1].x_UTMmNAD27,
      points[i].y_UTMmNAD27 - points[i - 1].y_UTMmNAD27);
  }
  return distance;
}

/** Three-point Lagrange first derivative on measured, nonuniform cumulative distance. */
export function nonuniformProfileDerivative(x: number[], y: Array<number | null>): Array<number | null> {
  if (x.length !== y.length) throw new Error("Profile coordinate and field arrays must have equal lengths.");
  if (x.some((value, i) => !Number.isFinite(value) || (i > 0 && value < x[i - 1]))) throw new Error("Cumulative profile distance must be finite and nondecreasing.");
  if (y.some(value => value !== null && !Number.isFinite(value))) throw new Error("Profile field values must be finite or missing.");
  const n = x.length, result: Array<number | null> = new Array(n).fill(null);
  if (n < 3) return result;
  const derivative = (indices: [number, number, number], at: number): number | null => {
    const [i0, i1, i2] = indices, h0 = x[i1] - x[i0], h1 = x[i2] - x[i1];
    const a = y[i0], b = y[i1], c = y[i2];
    if (h0 <= 0 || h1 <= 0 || a === null || b === null || c === null) return null;
    if (at === i0) return (-(2 * h0 + h1) * a / (h0 * (h0 + h1)) + (h0 + h1) * b / (h0 * h1) - h0 * c / (h1 * (h0 + h1)));
    if (at === i2) return (h1 * a / (h0 * (h0 + h1)) - (h0 + h1) * b / (h0 * h1) + (h0 + 2 * h1) * c / (h1 * (h0 + h1)));
    return (-h1 * a / (h0 * (h0 + h1)) + (h1 - h0) * b / (h0 * h1) + h0 * c / (h1 * (h0 + h1)));
  };
  for (let i = 0; i < n; i++) {
    const indices: [number, number, number] = i === 0 ? [0, 1, 2] : i === n - 1 ? [n - 3, n - 2, n - 1] : [i - 1, i, i + 1];
    result[i] = derivative(indices, i);
  }
  return result;
}

export function decompressProfile(bytes: Uint8Array): string {
  const plain = bytes[0] === 0x1f && bytes[1] === 0x8b ? gunzipSync(bytes) : bytes;
  return new TextDecoder("utf-8", { fatal: true }).decode(plain);
}

export async function verifyFrenchmanProfilePayload(
  received: Uint8Array, ref: FrenchmanProfileRef, maximumUncompressedBytes: number,
): Promise<string> {
  if (!Number.isSafeInteger(maximumUncompressedBytes) || maximumUncompressedBytes <= 0 ||
      !Number.isSafeInteger(ref.uncompressed_bytes) || ref.uncompressed_bytes <= 0 ||
      ref.uncompressed_bytes > maximumUncompressedBytes) {
    throw new Error("Frenchman Flat profile exceeds its reviewed decoded-size limit.");
  }
  const receivedSha = await crypto.subtle.digest("SHA-256", received.slice().buffer);
  const digest = [...new Uint8Array(receivedSha)].map(value => value.toString(16).padStart(2, "0")).join("");
  if (received.byteLength === ref.bytes && digest === ref.sha256) {
    const text = decompressProfile(received);
    const decoded = new TextEncoder().encode(text);
    const decodedHash = await crypto.subtle.digest("SHA-256", decoded.buffer);
    const decodedDigest = [...new Uint8Array(decodedHash)].map(value => value.toString(16).padStart(2, "0")).join("");
    if (decoded.byteLength !== ref.uncompressed_bytes || decodedDigest !== ref.uncompressed_sha256) {
      throw new Error("Frenchman Flat compressed profile does not match its pinned decoded identity.");
    }
    return text;
  }
  if (received.byteLength === ref.uncompressed_bytes && digest === ref.uncompressed_sha256) {
    return new TextDecoder("utf-8", { fatal: true }).decode(received);
  }
  throw new Error("Frenchman Flat profile failed its compressed or transparently decoded byte identity check.");
}

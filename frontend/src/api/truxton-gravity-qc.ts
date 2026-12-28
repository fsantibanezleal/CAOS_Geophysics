export const TRUXTON_QC_SHA256 = "1483dcf20c5a972913d4d5c225e43b0ddea853ee7cd94588dc16e0775b0036b9";
export const TRUXTON_QC_PATH = "data/field/truxton/browser.json";

export type TruxtonStation = {
  station: string; source_index: number; cba_mgal: number; station_gravity_sd_mgal: number;
  latitude_deg: number; longitude_deg: number; utm_e_m: number; utm_n_m: number;
  ellipsoid_height_m: number; navd88_height_m: number;
  enu_e_m: number; enu_n_m: number; enu_u_m: number; cba_closure_mgal: number; coordinate_check_delta_m: number;
};
export type TruxtonQc = {
  schema: "geophysics.truxton-gravity-qc/v1";
  source: { id: string; doi: string; attribution: string; fgdc_citation: string; rights: string; csv_sha256: string; xml_sha256: string };
  frame: { horizontal: string; ellipsoid: string; orthometric: string; enu_origin_lat_lon_ellipsoid_m: number[] };
  coordinate_check: { from_epsg: number; to_epsg: number; mean_difference_m: number; max_difference_m: number; interpretation: string };
  screen: { stations: number; model_eligible: boolean; inversion_performed: boolean };
  stations: TruxtonStation[];
  limits: string[];
};

const numeric = ["source_index", "cba_mgal", "station_gravity_sd_mgal", "latitude_deg", "longitude_deg",
  "utm_e_m", "utm_n_m", "ellipsoid_height_m", "navd88_height_m", "enu_e_m", "enu_n_m", "enu_u_m",
  "cba_closure_mgal", "coordinate_check_delta_m"] as const;

export function parseTruxtonQc(value: unknown): TruxtonQc {
  const v = value as TruxtonQc;
  if (!v || v.schema !== "geophysics.truxton-gravity-qc/v1" || v.source?.rights !== "CC0 1.0" ||
      v.source.csv_sha256 !== "fc0e69d40ace42806259d28a2af2a643f92d5d337e598c2d286ba63bb16eadaa" ||
      v.source.xml_sha256 !== "4c891947a8134ea1fa18da7edb6ae05fbeffafc03f3d2a6620ba6b12c045ab45" ||
      v.screen?.model_eligible !== false || v.screen.inversion_performed !== false ||
      !Array.isArray(v.stations) || v.stations.length !== 149 || v.screen.stations !== 149) {
    throw new Error("Invalid Truxton QC contract");
  }
  const ids = new Set<string>();
  for (const [i, r] of v.stations.entries()) {
    if (!r || typeof r.station !== "string" || !r.station || ids.has(r.station) || r.source_index !== i ||
        numeric.some(k => !Number.isFinite(r[k])) || r.station_gravity_sd_mgal <= 0 ||
        Math.abs(r.latitude_deg) > 90 || Math.abs(r.longitude_deg) > 180) throw new Error("Invalid Truxton station");
    ids.add(r.station);
  }
  return v;
}

export async function loadTruxtonQc(url: string, signal: AbortSignal): Promise<TruxtonQc> {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error("Truxton QC data unavailable");
  const bytes = await response.arrayBuffer();
  const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))]
    .map(v => v.toString(16).padStart(2, "0")).join("");
  if (hash !== TRUXTON_QC_SHA256) throw new Error("Truxton QC data hash mismatch");
  return parseTruxtonQc(JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)));
}

export function plotExtent(values: number[]): [number, number] {
  const min = Math.min(...values), max = Math.max(...values);
  return min === max ? [min - 0.5, max + 0.5] : [min, max];
}

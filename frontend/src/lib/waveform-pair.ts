import type { RawAsset } from "../api/contracts";

/** Resolve the immutable companion declared at upload, using only owned project receipts. */
export function waveformPair(assets: RawAsset[], projectId: string, assetId: string):
  { waveform: RawAsset; response: RawAsset } | null {
  const waveform = assets.find(a => a.asset_id === assetId && a.project_id === projectId && a.detected_format === "miniseed");
  if (!waveform) return null;
  const companion = waveform.physical_metadata.geometry.stationxml_asset_id;
  if (typeof companion !== "string") return null;
  const response = assets.find(a => a.asset_id === companion && a.project_id === projectId &&
    a.owner_id === waveform.owner_id && a.detected_format === "stationxml");
  if (!response) return null;
  const eligible = (a: RawAsset, cap: number) => a.byte_count >= 1 && a.byte_count <= cap &&
    a.source_id === a.source.source_id && a.sha256 === a.source.sha256 &&
    a.source.private_storage_permission === "attested" && a.source.rights_decision !== "forbidden";
  return eligible(waveform, 16777216) && eligible(response, 2097152) ? { waveform, response } : null;
}

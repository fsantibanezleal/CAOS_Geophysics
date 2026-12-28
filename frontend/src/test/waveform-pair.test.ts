import { describe, expect, it } from "vitest";
import type { RawAsset } from "../api/contracts";
import { waveformPair } from "../lib/waveform-pair";

function assets(): RawAsset[] {
  const row = (id: string, format: string, geometry: Record<string, unknown> = {}) => ({
    asset_id:id, project_id:"p", owner_id:"u", detected_format:format, byte_count:100,
    source_id:`s-${id}`, sha256:`hash-${id}`, physical_metadata:{geometry},
    source:{source_id:`s-${id}`,sha256:`hash-${id}`,private_storage_permission:"attested",rights_decision:"provider-link-only"}
  }) as unknown as RawAsset;
  return [row("m","miniseed",{stationxml_asset_id:"x"}),row("x","stationxml"),row("other","stationxml")];
}

describe("immutable waveform source pair", () => {
  it("resolves only the companion declared on the selected MiniSEED", () => {
    const rows=assets();
    expect(waveformPair(rows,"p","m")).toEqual({waveform:rows[0],response:rows[1]});
    expect(waveformPair(rows,"other-project","m")).toBeNull();
    expect(waveformPair(rows.slice(0,1),"p","m")).toBeNull();
  });
  it.each(["owner","project","format","rights","permission","hash","size"])("rejects invalid %s", problem => {
    const rows=assets(), response=rows[1];
    if(problem==="owner") response.owner_id="other";
    if(problem==="project") response.project_id="other";
    if(problem==="format") response.detected_format="miniseed";
    if(problem==="rights") response.source.rights_decision="forbidden";
    if(problem==="permission") response.source.private_storage_permission=null;
    if(problem==="hash") response.source.sha256="changed";
    if(problem==="size") response.byte_count=2097153;
    expect(waveformPair(rows,"p","m")).toBeNull();
  });
});

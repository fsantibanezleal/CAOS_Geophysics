import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import ledger from "../../../data/source-ledger.json";
import { browserDownloadTarget, downloadVerifiedSource, type DownloadSource } from "../lib/source-download";

const source: DownloadSource = {
  source_id: "bartlett-fgdc", acquisition: "fetch", rights_decision: "mirror",
  rights_statement: "CC0 metadata", citation: "USGS citation",
  object_url: "https://data.usgs.gov/datacatalog/metadata/USGS.64188a2ed34eb496d1d1d359.xml",
  expected_bytes: 3, sha256: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
};

afterEach(() => vi.unstubAllGlobals());

describe("reviewed browser source downloads", () => {
  it("refuses unreviewed rights, endpoints, modes and bounds before fetching", async () => {
    const fetcher = vi.fn();
    vi.stubGlobal("fetch", fetcher);
    for (const change of [{ rights_decision: "derivative-only" }, { rights_decision: "provider-link-only" },
      { source_id: "other" }, { object_url: "https://example.org/file" }, { acquisition: "manual" },
      { expected_bytes: 2_000_000 }, { sha256: null }]) {
      const invalid = { ...source, ...change };
      expect(browserDownloadTarget(invalid)).toBeNull();
      await expect(downloadVerifiedSource(invalid, new AbortController().signal)).rejects.toThrow("not approved");
    }
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("returns verified bytes and attribution receipt with a constrained request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response("abc"));
    vi.stubGlobal("fetch", fetcher);
    const signal = new AbortController().signal;
    const result = await downloadVerifiedSource(source, signal);
    expect(fetcher).toHaveBeenCalledWith(browserDownloadTarget(source)!.asset, { signal, mode: "same-origin", credentials: "omit", redirect: "error" });
    expect(await result.blob.text()).toBe("abc");
    expect(result.filename).toBe("bartlett-fgdc.xml");
    expect(result.receipt).toMatchObject({ source_id: source.source_id, sha256: source.sha256,
      bytes: 3, citation: source.citation, rights_statement: source.rights_statement, transformation: "none" });
  });

  it("rejects wrong lengths, digest drift and redirects without returning bytes", async () => {
    for (const response of [new Response("ab"), new Response("abcd"), new Response("abd"),
      new Response("abc", { headers: { "content-length": "9" } }), new Response(null, { status: 403 })]) {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
      await expect(downloadVerifiedSource(source, new AbortController().signal)).rejects.toThrow();
    }
    const redirected = new Response("abc");
    Object.defineProperty(redirected, "redirected", { value: true });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(redirected));
    await expect(downloadVerifiedSource(source, new AbortController().signal)).rejects.toThrow("redirected");
  });
});

it("binds the published CC0 metadata asset to the actual ledger", async () => {
  const pin = ledger.sources.find(s => s.source_id === "bartlett-fgdc")!;
  const bytes = readFileSync(new URL("../assets/bartlett-fgdc.xml", import.meta.url));
  expect(browserDownloadTarget(pin)?.filename).toBe("bartlett-fgdc.xml");
  expect(bytes.length).toBe(pin.expected_bytes);
  expect(createHash("sha256").update(bytes).digest("hex")).toBe(pin.sha256);
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new Uint8Array(bytes))));
  const result = await downloadVerifiedSource(pin, new AbortController().signal);
  expect(result.receipt.object_url).toBe(pin.object_url);
  expect(result.receipt.sha256).toBe(pin.sha256);
});

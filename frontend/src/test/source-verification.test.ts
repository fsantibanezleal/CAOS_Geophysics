import { describe, expect, it } from "vitest";
import { BROWSER_SOURCE_LIMIT, verifyLocalSource } from "../lib/source-verification";

const hash = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
describe("local source identity", () => {
  it("checks actual bytes and distinguishes size and hash failures", async () => {
    const pin = { expected_bytes: 3, sha256: hash };
    expect(await verifyLocalSource(new File(["abc"], "a"), pin)).toBe("verified");
    expect(await verifyLocalSource(new File(["abd"], "a"), pin)).toBe("hash_mismatch");
    expect(await verifyLocalSource(new File(["ab"], "a"), pin)).toBe("size_mismatch");
  });
  it("refuses absent pins and oversized files before reading", async () => {
    const file = { size: BROWSER_SOURCE_LIMIT + 1, arrayBuffer: () => { throw Error("read"); } } as unknown as File;
    expect(await verifyLocalSource(file, { expected_bytes: file.size, sha256: hash })).toBe("unsupported");
    expect(await verifyLocalSource(file, {})).toBe("unsupported");
  });
});

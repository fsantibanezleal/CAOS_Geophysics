import { gzipSync } from "fflate";
import { expect, it } from "vitest";
import { nonuniformProfileDerivative, verifyFrenchmanProfilePayload } from "../api/magnetic-frenchman-flat";

it("adversarial: verifies compressed and transparently decoded bytes against both pinned identities", async () => {
  const plain = new TextEncoder().encode("source_line_number,survey_line_id\n10,A\n");
  const compressed = gzipSync(plain, { mtime: 0 });
  const sha = async (bytes: Uint8Array) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes.slice().buffer))]
    .map(value => value.toString(16).padStart(2, "0")).join("");
  const ref = { line_id: "A", records: 1, path: "profiles/A.csv.gz", bytes: compressed.length,
    sha256: await sha(compressed), uncompressed_bytes: plain.length, uncompressed_sha256: await sha(plain) };
  expect(await verifyFrenchmanProfilePayload(compressed, ref, 1024)).toBe(new TextDecoder().decode(plain));
  expect(await verifyFrenchmanProfilePayload(plain, ref, 1024)).toBe(new TextDecoder().decode(plain));
  const changedCompressed = compressed.slice(); changedCompressed[changedCompressed.length - 5] ^= 1;
  const changedPlain = plain.slice(); changedPlain[changedPlain.length - 2] ^= 1;
  await expect(verifyFrenchmanProfilePayload(changedCompressed, ref, 1024)).rejects.toThrow("identity check");
  await expect(verifyFrenchmanProfilePayload(changedPlain, ref, 1024)).rejects.toThrow("identity check");
  await expect(verifyFrenchmanProfilePayload(plain, ref, plain.length - 1)).rejects.toThrow("size limit");
});

it("adversarial: refuses derivative support across duplicate stations or missing samples", () => {
  expect(nonuniformProfileDerivative([0, 1, 1, 3], [0, 1, 2, 3])).toEqual([null, null, null, null]);
  expect(nonuniformProfileDerivative([0, 1, 3, 7], [0, null, 9, 49])).toEqual([null, null, null, null]);
});

import { describe, expect, it, vi } from "vitest";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { previewJointDevelopment } from "../api/joint-development-preview";
import { inspectJointInputs, type JointInput, type JointInputMember, type JointRole } from "../api/joint-input";
import { jointSha } from "../api/joint-result";

async function fixture(overrides: Record<string, number[]> = {}) {
  const arrays: Record<string, ["<f8" | "<i8" | "|b1", number[]]> = {
    mesh_origin: ["<f8", [0, 0, 0]], mesh_hx: ["<f8", [1, 1]], mesh_hy: ["<f8", [1, 1]], mesh_hz: ["<f8", [1, 1]],
    mesh_active: ["|b1", Array(8).fill(1)],
  };
  for (const [m, shift] of [["gravity", 0], ["magnetic", 3]] as const) {
    arrays[`${m}_receivers`] = ["<f8", [0, 0, 3, 1, 0, 3, 2, 0, 3]];
    arrays[`${m}_mask`] = ["|b1", [0, 0, 0]];
    arrays[`${m}_groups`] = ["<i8", [shift, shift + 1, shift + 2]];
    arrays[`${m}_partition`] = ["<i8", [0, 1, 2]];
  }
  const members: JointInputMember[] = [];
  for (const [name, [dtype, original]] of Object.entries(arrays)) {
    const data = overrides[name] ?? original, width = dtype === "|b1" ? 1 : 8;
    const literal = `{'descr': '${dtype}', 'fortran_order': False, 'shape': (${data.length},), }\n`;
    const header = new TextEncoder().encode(literal), bytes = new Uint8Array(10 + header.length + data.length * width);
    bytes.set([147, 78, 85, 77, 80, 89, 1, 0]); const view = new DataView(bytes.buffer);
    view.setUint16(8, header.length, true); bytes.set(header, 10); const offset = 10 + header.length;
    data.forEach((v, i) => { if (dtype === "<f8") view.setFloat64(offset + i * 8, v, true);
      else if (dtype === "<i8") view.setBigInt64(offset + i * 8, BigInt(v), true); else view.setUint8(offset + i, v); });
    const sha256 = await jointSha(bytes);
    members.push({ role: "development", name: `${name}.npy`, sha256,
      descriptor: { dtype, shape: [data.length], file_bytes: bytes.length, file_sha256: sha256, data_sha256: await jointSha(bytes.subarray(offset)) },
      file: { path: `development/${name}.npy`, size: bytes.length, read: vi.fn(async () => bytes) } });
  }
  const sealedRead = vi.fn(async () => { throw new Error("sealed read"); });
  members.push({ role: "sealed", name: "gravity_observed.npy", sha256: "a".repeat(64), descriptor: null,
    file: { path: "sealed/gravity_observed.npy", size: 1, read: sealedRead } });
  const survey = { frame: { kind: "local_cartesian", axes: ["east", "north", "up"], length_unit: "m", vertical_positive: "up",
    reference_id: "local", horizontal_datum: "declared H", vertical_datum: "declared V" },
    gravity: { reference_id: "local", missing_reasons: ["", "", ""] }, magnetic: { reference_id: "local", missing_reasons: ["", "", ""] } };
  const input = { members, bytes: 0, scientific_values_decoded: false, manifests: { development: { survey }, sealed: {} } } as unknown as JointInput;
  return { input, sealedRead };
}

describe("development geometry preview", () => {
  const root = process.env.GEOPHYSICS_JOINT_MATRIX_FIXTURE;
  it.skipIf(!root)("previews a complete external native case without reopening sealed members", async () => {
    const files = (["development", "sealed"] as JointRole[]).flatMap(role => {
      const directory = join(root!, "joint-control-00", role);
      return readdirSync(directory).map(name => {
        const path = join(directory, name);
        return { path: `${role}/${name}`, size: statSync(path).size, read: vi.fn(async () => new Uint8Array(readFileSync(path))) };
      });
    });
    const input = await inspectJointInputs(files);
    for (const f of files) vi.mocked(f.read).mockClear();
    const p = await previewJointDevelopment(input);
    expect(p.activeCells).toBeGreaterThan(0);
    expect(p.receivers.gravity.length).toBeGreaterThanOrEqual(3);
    for (const f of files.filter(f => f.path.startsWith("sealed/") || /_(observed|noise)\.npy$/.test(f.path)))
      expect(f.read).not.toHaveBeenCalled();
  });
  it("binds coordinates and global splits without reading sealed values", async () => {
    const { input, sealedRead } = await fixture();
    const p = await previewJointDevelopment(input);
    expect(p.bounds).toEqual([[0, 2], [0, 2], [0, 2]]);
    expect(p.receivers.magnetic[1]).toMatchObject({ row: 1, east: 1, up: 3, group: "4", partition: 1, masked: false });
    expect(sealedRead).not.toHaveBeenCalled();
  });
  it("rejects global group leakage and receivers on the closed mesh", async () => {
    await expect(previewJointDevelopment((await fixture({ magnetic_groups: [0, 4, 5], magnetic_partition: [1, 1, 2] })).input)).rejects.toThrow("global acquisition");
    await expect(previewJointDevelopment((await fixture({ gravity_receivers: [0, 0, 2, 1, 0, 3, 2, 0, 3] })).input)).rejects.toThrow("closed mesh");
  });
  it("rejects changed bytes and cancellation", async () => {
    const { input } = await fixture();
    const member = input.members[0], bytes = await member.file.read(); bytes[bytes.length - 1] ^= 1;
    await expect(previewJointDevelopment(input)).rejects.toThrow("original changed");
    const controller = new AbortController(); controller.abort();
    await expect(previewJointDevelopment(input, controller.signal)).rejects.toThrow();
  });
});

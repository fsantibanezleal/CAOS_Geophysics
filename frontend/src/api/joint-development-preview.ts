import { type JointInput, type JointInputMember } from "./joint-input";
import { jointSha, obj, type Json } from "./joint-result";

type Modality = "gravity" | "magnetic";
export type DevelopmentReceiver = { row: number; east: number; north: number; up: number; group: string;
  partition: number; masked: boolean; reason: string };
export type JointDevelopmentPreview = { reference: string; horizontalDatum: string; verticalDatum: string;
  bounds: [number, number][]; activeCells: number; receivers: Record<Modality, DevelopmentReceiver[]> };

function requireValue(value: unknown, message: string): asserts value {
  if (!value) throw new Error(`Joint development preview: ${message}`);
}

/** Read only geometry and split metadata from reverified development members. Never read sealed or observed arrays. */
export async function previewJointDevelopment(input: JointInput, signal?: AbortSignal): Promise<JointDevelopmentPreview> {
  async function values(name: string, dtype: "<f8" | "<i8" | "|b1"): Promise<(number | bigint)[]> {
    signal?.throwIfAborted();
    const member: JointInputMember | undefined = input.members.find(m => m.role === "development" && m.name === `${name}.npy`);
    const d = member?.descriptor;
    requireValue(member && d && d.dtype === dtype, "missing typed development member");
    const bytes = await member.file.read(); signal?.throwIfAborted();
    requireValue(bytes.length === d.file_bytes && await jointSha(bytes) === d.file_sha256, "original changed");
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const offset = 10 + view.getUint16(8, true), count = d.shape.reduce((a, b) => a * b, 1);
    requireValue(offset + count * (dtype === "|b1" ? 1 : 8) === bytes.length &&
      await jointSha(bytes.subarray(offset)) === d.data_sha256, "array identity");
    signal?.throwIfAborted();
    return Array.from({ length: count }, (_, i) => dtype === "<f8" ? view.getFloat64(offset + i * 8, true) :
      dtype === "<i8" ? view.getBigInt64(offset + i * 8, true) : view.getUint8(offset + i));
  }
  const floats = async (name: string) => {
    const a = await values(name, "<f8");
    requireValue(a.every(v => typeof v === "number" && Number.isFinite(v)), "nonfinite geometry");
    return a as number[];
  };
  const bools = async (name: string) => {
    const a = await values(name, "|b1");
    requireValue(a.every(v => v === 0 || v === 1), "invalid mask"); return a.map(Boolean);
  };
  const survey = obj(input.manifests.development.survey), frame = obj(survey.frame);
  requireValue(frame.kind === "local_cartesian" && JSON.stringify(frame.axes) === '["east","north","up"]' &&
    frame.length_unit === "m" && frame.vertical_positive === "up", "unsupported coordinate frame");
  for (const key of ["reference_id", "horizontal_datum", "vertical_datum"])
    requireValue(typeof frame[key] === "string" && frame[key], "missing frame declaration");
  const origin = await floats("mesh_origin"), widths = [await floats("mesh_hx"), await floats("mesh_hy"), await floats("mesh_hz")];
  requireValue(origin.length === 3 && widths.every(w => w.length >= 2 && w.length <= 64 &&
    w.every(v => v >= .001 && v <= 100000) && w.reduce((a, b) => a + b, 0) <= 100000), "invalid mesh widths");
  const bounds = widths.map((w, i): [number, number] => [origin[i], origin[i] + w.reduce((a, b) => a + b, 0)]);
  requireValue(bounds.every(b => b.every(v => Math.abs(v) <= 1e7)), "mesh bounds");
  const active = await bools("mesh_active");
  requireValue(active.length === widths.reduce((n, w) => n * w.length, 1) && active.some(Boolean), "active mesh");
  const groups = new Map<string, number>();
  const receivers = {} as JointDevelopmentPreview["receivers"];
  for (const modality of ["gravity", "magnetic"] as const) {
    const declaration = obj(survey[modality]);
    requireValue(declaration.reference_id === frame.reference_id && Array.isArray(declaration.missing_reasons), "frame or reasons");
    const reasons = declaration.missing_reasons as Json[];
    const xyz = await floats(`${modality}_receivers`), mask = await bools(`${modality}_mask`);
    const group = await values(`${modality}_groups`, "<i8"), partition = await values(`${modality}_partition`, "<i8");
    requireValue(xyz.length === mask.length * 3 && group.length === mask.length && partition.length === mask.length &&
      reasons.length === mask.length && mask.length >= 3 && mask.length <= 2048, "receiver dimensions");
    const seen = new Set<string>(), counts = [0, 0, 0];
    receivers[modality] = mask.map((masked, row) => {
      const point = xyz.slice(row * 3, row * 3 + 3), key = point.join(",");
      requireValue(point.every(v => Math.abs(v) <= 1e7) && point.some((v, i) => v < bounds[i][0] || v > bounds[i][1]) &&
        !seen.has(key), "receiver inside closed mesh or duplicate"); seen.add(key);
      const g = group[row], p = partition[row], reason = reasons[row];
      requireValue(typeof g === "bigint" && g >= 0 && typeof p === "bigint" && p >= 0 && p <= 2 &&
        typeof reason === "string" && Boolean(reason) === masked, "invalid group, partition or missing reason");
      const id = g.toString(), part = Number(p);
      requireValue(!groups.has(id) || groups.get(id) === part, "global acquisition group crosses partitions");
      groups.set(id, part); if (!masked) counts[part]++;
      return { row, east: point[0], north: point[1], up: point[2], group: id, partition: part, masked, reason };
    });
    requireValue(counts.every(n => n > 0), "empty unmasked partition");
  }
  return { reference: frame.reference_id as string, horizontalDatum: frame.horizontal_datum as string,
    verticalDatum: frame.vertical_datum as string, bounds, activeCells: active.filter(Boolean).length, receivers };
}

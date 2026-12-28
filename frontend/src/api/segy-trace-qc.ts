export const SEGY_MAX_BYTES = 200 * 1024 * 1024;
export const SEGY_MAX_TRACES = 100000;
export type SegyDeclaration = { sha256: string; sources: number; receivers: number; intervalUs: number; samples: number; scalar: number };
export type SegyTrace = { index: number; field_record: number; trace_in_record: number; source_xy_m: number[]; receiver_xy_m: number[]; minimum: number; maximum: number; rms: number };
export type SegyQc = { schema: "geophysics.segy-trace-qc/v1"; source_sha256: string; sample_format_code: number; interval_us: number; samples_per_trace: number; coordinate_scalar: number; coordinate_units: "metres"; trace_count: number; traces: SegyTrace[]; inversion_eligible: false; amplitude_units: "not inferred"; truth: null };
const formats: Record<number, number> = { 2: 4, 3: 2, 5: 4, 8: 1 };
const reject = (): never => { throw new Error("Unsupported or inconsistent SEG-Y source"); };
const positive = (n: number) => Number.isSafeInteger(n) && n > 0;
function sample(view: DataView, offset: number, format: number): number {
  switch (format) {
    case 2: return view.getInt32(offset, false);
    case 3: return view.getInt16(offset, false);
    case 5: return view.getFloat32(offset, false);
    case 8: return view.getInt8(offset);
    default: return reject();
  }
}

/** Mirrors the Python rev1 fixed-length subset. The caller measures SHA-256 over the original bytes. */
export function parseSegyTraceQc(buffer: ArrayBuffer, d: SegyDeclaration, measuredSha256: string): SegyQc {
  if (buffer.byteLength <= 3600 || buffer.byteLength > SEGY_MAX_BYTES ||
      !/^[0-9a-f]{64}$/.test(d.sha256) || measuredSha256 !== d.sha256 ||
      ![d.sources, d.receivers, d.intervalUs, d.samples].every(positive) ||
      !Number.isSafeInteger(d.scalar) || d.scalar === 0 || Math.abs(d.scalar) > 32767) reject();
  const v = new DataView(buffer), u16 = (offset: number) => v.getUint16(offset, false);
  if (u16(3500) !== 0x100 || u16(3502) !== 1 || u16(3504) !== 0 || u16(3254) !== 1) reject();
  const dt = u16(3216), ns = u16(3220), fmt = u16(3224), width = formats[fmt];
  if (dt !== d.intervalUs || ns !== d.samples || !width) reject();
  const stride = 240 + ns * width, payload = buffer.byteLength - 3600;
  if (payload % stride !== 0 || payload / stride < 1 || payload / stride > SEGY_MAX_TRACES) reject();
  const traces: SegyTrace[] = [], sources = new Set<string>(), receivers = new Set<string>(), pairs = new Set<string>();
  const factor = d.scalar > 0 ? d.scalar : 1 / Math.abs(d.scalar);
  for (let offset = 3600; offset < buffer.byteLength; offset += stride) {
    if (u16(offset + 114) !== ns || u16(offset + 116) !== dt ||
        v.getInt16(offset + 70, false) !== d.scalar || u16(offset + 88) !== 1) reject();
    const xy = (start: number) => [v.getInt32(offset + start, false) * factor, v.getInt32(offset + start + 4, false) * factor];
    const source = xy(72), receiver = xy(80), sk = JSON.stringify(source), rk = JSON.stringify(receiver);
    const pair = JSON.stringify([source, receiver]);
    if (pairs.has(pair)) reject();
    sources.add(sk); receivers.add(rk); pairs.add(pair);
    let min = Infinity, max = -Infinity, sum = 0;
    for (let i = 0; i < ns; i++) {
      const value = sample(v, offset + 240 + i * width, fmt);
      if (!Number.isFinite(value)) reject();
      min = Math.min(min, value); max = Math.max(max, value); sum += value * value;
    }
    traces.push({ index: traces.length, field_record: v.getInt32(offset + 8, false),
      trace_in_record: v.getInt32(offset + 12, false), source_xy_m: source, receiver_xy_m: receiver,
      minimum: min, maximum: max, rms: Math.sqrt(sum / ns) });
  }
  if (sources.size !== d.sources || receivers.size !== d.receivers) reject();
  return { schema: "geophysics.segy-trace-qc/v1", source_sha256: measuredSha256, sample_format_code: fmt,
    interval_us: dt, samples_per_trace: ns, coordinate_scalar: d.scalar, coordinate_units: "metres",
    trace_count: traces.length, traces, inversion_eligible: false, amplitude_units: "not inferred", truth: null };
}

export function segyTraceSamples(buffer: ArrayBuffer, qc: SegyQc, index: number): number[] {
  if (!Number.isInteger(index) || index < 0 || index >= qc.trace_count) return reject();
  const width = formats[qc.sample_format_code], ns = qc.samples_per_trace;
  if (!width) return reject();
  const start = 3600 + index * (240 + ns * width) + 240, view = new DataView(buffer);
  return Array.from({ length: ns }, (_, i) => sample(view, start + i * width, qc.sample_format_code));
}

/** Exact trace identities for a source gather, ordered by horizontal offset. */
export function segySourceGathers(qc: SegyQc) {
  const groups = new Map<string, { source: number[]; traces: { index: number; offset: number }[] }>();
  for (const trace of qc.traces) {
    const key = JSON.stringify(trace.source_xy_m);
    let group = groups.get(key);
    if (!group) { group = { source: trace.source_xy_m, traces: [] }; groups.set(key, group); }
    group.traces.push({ index: trace.index, offset: Math.hypot(
      trace.receiver_xy_m[0] - trace.source_xy_m[0], trace.receiver_xy_m[1] - trace.source_xy_m[1]) });
  }
  return [...groups.values()].map(group => ({ ...group,
    traces: group.traces.sort((a, b) => a.offset - b.offset || a.index - b.index) }));
}

/** Signed peak per time bin preserves short arrivals when the display is decimated.
 * Columns are recorded traces in offset order, never interpolated receiver positions. */
export function segyGatherRaster(buffer: ArrayBuffer, qc: SegyQc, indices: readonly number[], maxRows = 320) {
  if (!Number.isInteger(maxRows) || maxRows < 1 || maxRows > 1024 || !indices.length ||
      indices.length > Math.min(256, qc.trace_count) || new Set(indices).size !== indices.length) return reject();
  const rows = Math.min(maxRows, qc.samples_per_trace), view = new DataView(buffer);
  const width = formats[qc.sample_format_code];
  if (!width) return reject();
  const values = new Float32Array(rows * indices.length);
  let peak = 0;
  indices.forEach((index, column) => {
    if (!Number.isInteger(index) || index < 0 || index >= qc.trace_count) return reject();
    const start = 3600 + index * (240 + qc.samples_per_trace * width) + 240;
    for (let i = 0; i < qc.samples_per_trace; i++) {
      const value = sample(view, start + i * width, qc.sample_format_code);
      const row = Math.min(rows - 1, Math.floor(i * rows / qc.samples_per_trace));
      const at = row * indices.length + column;
      if (Math.abs(value) > Math.abs(values[at])) values[at] = value;
      peak = Math.max(peak, Math.abs(value));
    }
  });
  return { values, rows, columns: indices.length, peak, samples: qc.samples_per_trace };
}

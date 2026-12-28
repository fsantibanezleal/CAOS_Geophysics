import { useEffect, useRef, useState } from "react";
import { type JointInput } from "../api/joint-input";
import { previewJointDevelopment, type JointDevelopmentPreview } from "../api/joint-development-preview";

/** Optional local QC of development geometry. No upload or sealed observation access. */
export function JointDevelopmentGeometry({ input, es }: { input: JointInput; es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [preview, setPreview] = useState<JointDevelopmentPreview | null>(null);
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [modality, setModality] = useState<"gravity" | "magnetic">("gravity"), [row, setRow] = useState(0);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { active.current?.abort(); }, [input]);
  async function inspect() {
    active.current?.abort(); const controller = new AbortController(); active.current = controller;
    setBusy(true); setError(""); setPreview(null);
    try {
      const result = await previewJointDevelopment(input, controller.signal);
      if (!controller.signal.aborted) { setPreview(result); setRow(0); }
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : String(e));
    } finally { if (!controller.signal.aborted) { setBusy(false); active.current = null; } }
  }
  const rows = preview?.receivers[modality] ?? [], selected = rows[row];
  const partition = (p: number) => [t("Training", "Entrenamiento"), t("Validation", "Validación"), t("Sealed partition", "Partición reservada")][p];
  const extent = (key: "east" | "north") => [Math.min(...rows.map(r => r[key])), Math.max(...rows.map(r => r[key]))];
  const x = extent("east"), y = extent("north");
  const px = (v: number, a: number[]) => 25 + 350 * (a[1] === a[0] ? .5 : (v - a[0]) / (a[1] - a[0]));
  return <section className="project-note" aria-label={t("Development geometry QC", "QC de geometría de desarrollo")}>
    <h3>{t("Development geometry and split QC", "QC de geometría y particiones de desarrollo")}</h3>
    <p>{t("Inspect receiver coordinates, masks and acquisition groups locally. Sealed observations and noise are never decoded here. This is not a solver or a full native validation.",
      "Inspeccione localmente coordenadas, máscaras y grupos de adquisición. Aquí nunca se decodifican observaciones ni ruido reservados. No es un solver ni una validación nativa completa.")}</p>
    <button className="btn" disabled={busy} onClick={() => void inspect()}>{busy ? t("Inspecting geometry", "Inspeccionando geometría") : t("Inspect development geometry", "Inspeccionar geometría de desarrollo")}</button>
    {error && <p role="alert">{error}</p>}
    {preview && <>
      <p>{preview.reference} · {preview.horizontalDatum} · {preview.verticalDatum} · {preview.activeCells} {t("active cells", "celdas activas")}</p>
      <p>{t("Closed mesh bounds E / N / U [m]", "Límites cerrados E / N / U [m]")}: {preview.bounds.map(b => b.join(" to ")).join(" / ")}</p>
      <label className="select-control"><span>{t("Development modality", "Modalidad de desarrollo")}</span>
        <select value={modality} onChange={e => { setModality(e.target.value as typeof modality); setRow(0); }}>
          <option value="gravity">{t("Gravity", "Gravedad")}</option><option value="magnetic">{t("Magnetic", "Magnética")}</option>
        </select></label>
      <table><thead><tr><th>{t("Partition", "Partición")}</th><th>{t("Unmasked", "Sin máscara")}</th><th>{t("Masked", "Con máscara")}</th></tr></thead>
        <tbody>{[0, 1, 2].map(p => <tr key={p}><th>{partition(p)}</th><td>{rows.filter(r => r.partition === p && !r.masked).length}</td>
          <td>{rows.filter(r => r.partition === p && r.masked).length}</td></tr>)}</tbody></table>
      <svg viewBox="0 0 400 220" role="img" aria-label={t("Receiver east north plan", "Plano este norte de receptores")}>
        <path d="M25 10 V190 H390" fill="none" stroke="currentColor" />
        {rows.map(r => <circle key={r.row} cx={px(r.east, x)} cy={190 - (px(r.north, y) - 25) * 170 / 350}
          r={r.row === row ? 6 : 3} fill={r.masked ? "gray" : ["#2878b5", "#a66b13", "#8b58af"][r.partition]}/>)}
        <text x="180" y="214" fontSize="12" fill="currentColor">E [m]</text><text x="2" y="12" fontSize="12" fill="currentColor">N</text>
      </svg>
      <p>{t("Blue: training, ochre: validation, purple: sealed partition, gray: masked. Only coordinates and split labels are shown.",
        "Azul: entrenamiento, ocre: validación, morado: partición reservada, gris: con máscara. Solo se muestran coordenadas y etiquetas.")}</p>
      <label className="select-control"><span>{t("Development receiver row", "Fila receptora de desarrollo")}</span>
        <select value={row} onChange={e => setRow(Number(e.target.value))}>{rows.map(r => <option key={r.row} value={r.row}>{r.row}</option>)}</select></label>
      {selected && <output>{t("E / N / U [m]", "E / N / U [m]")}: {selected.east} / {selected.north} / {selected.up} · {t("Group", "Grupo")} {selected.group} · {partition(selected.partition)} · {selected.masked ? selected.reason : t("Unmasked", "Sin máscara")}</output>}
    </>}
  </section>;
}

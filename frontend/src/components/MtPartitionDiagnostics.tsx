import type { MtResult } from "../api/mt-contracts";
import { formatForCurrentLocale as format } from "../lib/number-format";
import { mtPartitionDiagnostics } from "./mt-partition-diagnostics";

export function MtPartitionDiagnostics({ result, es, onInspect }: {
  result: MtResult; es: boolean; onInspect: (index: number) => void;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const rows = mtPartitionDiagnostics(result);
  return <section aria-label={t("Residuals by partition", "Residuos por partición")}>
    <h3>{t("Residuals by component and partition", "Residuos por componente y partición")}</h3>
    <p>{t("These diagnostics use the returned final prediction and original marginal SDs. Only XY was fitted. The −YX comparison uses the same prediction and does not influence selection.",
      "Estos diagnósticos usan la predicción final y las DE marginales originales. Solo se ajustó XY. La comparación −YX usa la misma predicción y no influye en la selección.")}</p>
    <div className="processing-station-table"><table className="cmp-table">
      <thead><tr><th>{t("Component", "Componente")}</th><th>{t("Partition", "Partición")}</th>
        <th>N</th><th>WRMS [1]</th><th>{t("Largest frequency score [1]", "Mayor puntuación por frecuencia [1]")}</th>
        <th>{t("Inspect frequency", "Inspeccionar frecuencia")}</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.component + row.partition}>
        <th>{row.component === "xy" ? "XY" : "−YX"}</th>
        <td>{row.partition === "training" ? t("Training", "Entrenamiento") : t("Held out", "Reservada")}</td>
        <td>{row.count}</td><td>{row.componentWrms === null ? "—" : format(row.componentWrms)}</td>
        <td>{row.worstFrequencyScore === null ? "—" : format(row.worstFrequencyScore)}</td>
        <td>{row.worstIndex === null ? "—" : <button className="btn" type="button"
          onClick={() => onInspect(row.worstIndex!)}>{format(result.frequency_hz[row.worstIndex])} Hz</button>}</td>
      </tr>)}</tbody>
    </table></div>
    <p className="plot-note">{t("WRMS is the root mean square of standardized real and imaginary residuals. The frequency score is √((ΔRe/σ)² + (ΔIm/σ)²)/√2. Inspection leaves the frozen partition unchanged.",
      "WRMS es la raíz media cuadrática de residuos reales e imaginarios estandarizados. La puntuación por frecuencia es √((ΔRe/σ)² + (ΔIm/σ)²)/√2. La inspección conserva la partición congelada.")}</p>
  </section>;
}

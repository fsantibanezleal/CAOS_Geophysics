import { useState } from "react";
import { useShellLang } from "@fasl-work/caos-app-shell";
import data from "../../../docs/validation/mimir-heldout-paired-2026-12-13.json";
import { Plot } from "./ScientificPlots";
import { mimirSeedReceipt } from "../lib/mimir-comparison";

const names = ["gaussian_anomaly", "layered", "curvefault_lookalike"] as const;
type Benchmark = typeof names[number];
const labels: Record<Benchmark, [string, string]> = {
  gaussian_anomaly: ["Gaussian anomaly", "Anomalía gaussiana"],
  layered: ["Layered", "Estratificado"],
  curvefault_lookalike: ["Curved fault", "Falla curva"],
};

export function MimirComparison() {
  const es = useShellLang() === "es";
  const t = (en: string, sp: string) => es ? sp : en;
  const [benchmark, setBenchmark] = useState<Benchmark>("layered");
  const rows = data.benchmarks[benchmark].seed_rows;
  const [selected, setSelected] = useState(0);
  const row = rows[selected];
  const seeds = rows.map(r => r.seed);
  const metrics = data.benchmarks[benchmark].metrics;
  const exportSeed = () => {
    const blob = new Blob([JSON.stringify(mimirSeedReceipt(benchmark, row.seed), null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = `mimir-${benchmark}-${row.seed}.json`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 30_000);
  };
  return <section className="project-note">
    <h2>{t("MIMIR and classical tomography", "MIMIR y tomografía clásica")}</h2>
    <p>{t("Five paired synthetic seeds per benchmark. Both models are evaluated with the same independent fast-marching operator. Velocity error uses synthetic truth after checkpoint selection.",
      "Cinco semillas sintéticas pareadas por conjunto. Ambos modelos se evalúan con el mismo operador independiente de marcha rápida. El error de velocidad usa la verdad sintética después de seleccionar el punto de control.")}</p>
    <label className="select-control"><span>{t("Benchmark", "Conjunto")}</span>
      <select className="select" aria-label={t("Benchmark", "Conjunto")} value={benchmark} onChange={e => { setBenchmark(e.target.value as Benchmark); setSelected(0); }}>
        {names.map(n => <option key={n} value={n}>{labels[n][es ? 1 : 0]}</option>)}
      </select></label>
    <label className="select-control"><span>{t("Paired seed", "Semilla pareada")}</span>
      <select className="select" aria-label={t("Paired seed", "Semilla pareada")} value={selected} onChange={e => setSelected(Number(e.target.value))}>
        {seeds.map((seed, i) => <option key={seed} value={i}>{seed}</option>)}
      </select></label>
    <Plot title={t("Independent travel-time error", "Error independiente de tiempo de viaje")}
      x={seeds} xLabel={t("Seed", "Semilla")} yLabel="RMSE [ms]" interactive selectedIndex={selected} onSelect={setSelected}
      series={[{ name: "MIMIR", values: rows.map(r => r.mimir_test_fmm_rmse_s * 1000), points: true },
        { name: t("Classical", "Clásico"), values: rows.map(r => r.classical_test_fmm_rmse_s * 1000), points: true }]} />
    <Plot title={t("Post-selection velocity error", "Error de velocidad tras la selección")}
      x={seeds} xLabel={t("Seed", "Semilla")} yLabel="RMSE [km/s]" interactive selectedIndex={selected} onSelect={setSelected}
      series={[{ name: "MIMIR", values: rows.map(r => r.mimir_velocity_rmse_km_s), points: true },
        { name: t("Classical", "Clásico"), values: rows.map(r => r.classical_velocity_rmse_km_s), points: true }]} />
    <div aria-live="polite"><h3>{t("Selected run", "Ejecución seleccionada")} · {row.seed}</h3>
      <div className="table-scroll"><table className="cmp-table"><thead><tr><th>{t("Measure", "Magnitud")}</th><th>MIMIR</th><th>{t("Classical", "Clásico")}</th></tr></thead>
      <tbody>
        <tr><th>{t("Selected iteration", "Iteración seleccionada")}</th><td>{row.mimir_selected_iteration}</td><td>{row.classical_selected_iteration}</td></tr>
        <tr><th>{t("Elapsed [s]", "Tiempo [s]")}</th><td>{row.mimir_elapsed_s.toFixed(2)}</td><td>{row.classical_elapsed_s.toFixed(2)}</td></tr>
        <tr><th>{t("Peak host RSS [MiB]", "RSS máximo [MiB]")}</th><td>{(row.mimir_host_peak_rss_bytes / 1048576).toFixed(1)}</td><td>{(row.classical_host_peak_rss_bytes / 1048576).toFixed(1)}</td></tr>
        <tr><th>{t("Peak GPU allocated [MiB]", "GPU asignada máxima [MiB]")}</th><td>{(row.mimir_gpu_peak_allocated_bytes / 1048576).toFixed(1)}</td><td>N/A</td></tr>
      </tbody></table></div>
      <button className="btn" type="button" onClick={exportSeed}>{t("Export paired seed and protocol", "Exportar semilla pareada y protocolo")}</button>
    </div>
    <div className="table-scroll"><table className="cmp-table">
      <caption>{t("Paired ratios of means · MIMIR / classical", "Razones de medias pareadas · MIMIR / clásico")}</caption>
      <thead><tr><th>{t("Metric", "Métrica")}</th><th>{t("Ratio", "Razón")}</th><th>{t("Descriptive 95% interval", "Intervalo descriptivo del 95%")}</th></tr></thead>
      <tbody>{([
        [t("Independent travel time", "Tiempo de viaje independiente"), metrics.independent_fmm_test_tt_rmse_s.paired],
        [t("Post-selection velocity", "Velocidad tras la selección"), metrics.post_selection_velocity_rmse_km_s.paired],
      ] as const).map(([label, metric]) => <tr key={label}><th scope="row">{label}</th>
        <td>{metric.ratio_of_means.toFixed(4)}</td>
        <td>[{metric.bootstrap_percentile_95_low.toFixed(4)}, {metric.bootstrap_percentile_95_high.toFixed(4)}]</td></tr>)}</tbody>
    </table></div>
    <p>{t("The neural straight-ray diagnostic uses a different operator. Five seeds give imprecise intervals and do not establish field performance.",
      "El diagnóstico neural de rayos rectos usa otro operador. Cinco semillas producen intervalos imprecisos y no establecen rendimiento de campo.")}</p>
  </section>;
}

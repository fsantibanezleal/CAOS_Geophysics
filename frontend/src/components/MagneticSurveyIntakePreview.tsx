import { useEffect, useRef, useState } from "react";

type Preview = {
  schema: "magnetic-survey-preview-1"; inputs: { metadata_sha256: string; table_sha256: string };
  source_id: string; source_kind: string; rights: string; scope: string; quantity: string;
  crs: string; vertical_datum: string; rows: number; usable_rows: number; excluded_rows: number;
  group_count: number; group_block_units: number; usable_extent_enu_m: number[][] | null;
  preliminary_blockers: string[]; local_processing_declared: boolean; partition_validated: false;
  inversion_run: false; field_source_verified: false; online_admitted: false; method_accepted: false;
};

export function MagneticSurveyIntakePreview({ es }: { es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [metadata, setMetadata] = useState<File | null>(null), [table, setTable] = useState<File | null>(null);
  const [result, setResult] = useState<Preview | null>(null), [error, setError] = useState("");
  const [stage, setStage] = useState<"" | "runtime" | "preview">("");
  const worker = useRef<Worker | null>(null), timer = useRef<number | undefined>(undefined), epoch = useRef(0);
  const stop = () => { epoch.current++; worker.current?.terminate(); worker.current = null; window.clearTimeout(timer.current); };
  useEffect(() => () => { epoch.current++; worker.current?.terminate(); window.clearTimeout(timer.current); }, []);
  const reset = () => { stop(); setStage(""); setResult(null); setError(""); };

  async function inspect() {
    if (!metadata || !table) return;
    reset();
    const token = epoch.current;
    if (!metadata.size || metadata.size > 1048576 || !table.size || table.size > 4194304) {
      setError(t("Use metadata up to 1 MiB and CSV up to 4 MiB.", "Use metadatos de hasta 1 MiB y CSV de hasta 4 MiB.")); return;
    }
    setStage("runtime");
    try {
      const [m, c] = await Promise.all([metadata.arrayBuffer(), table.arrayBuffer()]);
      if (epoch.current !== token) return;
      const job = new Worker(new URL("../workers/magnetic-survey-preview.worker.ts", import.meta.url), { type: "module" });
      worker.current = job;
      const finish = () => { stop(); setStage(""); };
      job.onmessage = ({ data }: MessageEvent<{ stage?: "runtime" | "preview"; result?: Preview; error?: string }>) => {
        if (epoch.current !== token) return;
        if (data.stage) { setStage(data.stage); return; }
        if (data.error) setError(data.error);
        else if (data.result?.schema === "magnetic-survey-preview-1") setResult(data.result);
        else setError(t("Invalid preview response.", "Respuesta de vista previa inválida."));
        finish();
      };
      job.onerror = () => { if (epoch.current === token) { setError(t("Preview worker failed.", "Falló el proceso de vista previa.")); finish(); } };
      timer.current = window.setTimeout(() => {
        if (epoch.current === token) { setError(t("Preview timed out. Check the runtime connection.", "La vista previa agotó el tiempo. Revise la conexión al entorno.")); finish(); }
      }, 90000);
      job.postMessage({ metadata: m, table: c }, [m, c]);
    } catch (reason) {
      if (epoch.current === token) { setError(reason instanceof Error ? reason.message : String(reason)); stop(); setStage(""); }
    }
  }

  function download() {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }));
    const link = document.createElement("a"); link.href = url; link.download = "magnetic-survey-preview.json"; link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  return <details className="processing-provenance"><summary>{t("Preview your M04 survey intake", "Previsualizar la entrada de su levantamiento M04")}</summary>
    <p>{t("Choose the metadata JSON and acquisition CSV used by the local M04 intake. The preview checks source declarations, coordinates, QC flags, uncertainty and group/block geometry. It runs locally in a browser worker.", "Seleccione el JSON de metadatos y el CSV de adquisición de la entrada M04 local. La vista previa revisa las declaraciones, coordenadas, marcas QC, incertidumbre y geometría de grupos y bloques. Se ejecuta en un proceso del navegador.")}</p>
    <p>{t("Limits are 1 MiB metadata, 4 MiB CSV and 2,048 rows. Use local ENU metres with an explicit vertical datum. The runtime loads from jsDelivr on first use.", "Los límites son 1 MiB de metadatos, 4 MiB de CSV y 2.048 filas. Use ENU local en metros con datum vertical explícito. El entorno se carga desde jsDelivr en el primer uso.")}</p>
    <label className="select-control"><span>{t("M04 intake metadata JSON", "JSON de metadatos de entrada M04")}</span><input type="file" accept=".json,application/json" onChange={e => { reset(); setMetadata(e.target.files?.[0] ?? null); }} /></label>
    <label className="select-control"><span>{t("M04 acquisition CSV", "CSV de adquisición M04")}</span><input type="file" accept=".csv,text/csv" onChange={e => { reset(); setTable(e.target.files?.[0] ?? null); }} /></label>
    <button className="btn" disabled={!metadata || !table || !!stage} onClick={() => void inspect()}>{t("Preview geometry", "Previsualizar geometría")}</button>
    {stage && <><p role="status">{stage === "runtime" ? t("Loading browser runtime…", "Cargando el entorno…") : t("Checking survey geometry…", "Revisando la geometría…")}</p><button className="btn" onClick={reset}>{t("Cancel preview", "Cancelar vista previa")}</button></>}
    {error && <p role="alert">{error}</p>}
    {result && <section aria-label={t("Intake preview", "Vista previa de entrada")}>
      <h3>{result.source_id} · {result.quantity}</h3>
      <dl><div><dt>{t("Source and rights", "Fuente y derechos")}</dt><dd>{result.source_kind} · {result.rights} · {result.scope}</dd></div>
        <div><dt>{t("Frame and datum", "Marco y datum")}</dt><dd>{result.crs} · {result.vertical_datum}</dd></div>
        <div><dt>{t("Usable / excluded rows", "Filas utilizables / excluidas")}</dt><dd>{result.usable_rows} / {result.excluded_rows}</dd></div>
        <div><dt>{t("Groups / connected group-block units", "Grupos / unidades conectadas de grupo y bloque")}</dt><dd>{result.group_count} / {result.group_block_units}</dd></div>
        {result.usable_extent_enu_m && <div><dt>{t("Usable ENU extent [m]", "Extensión ENU utilizable [m]")}</dt><dd>{result.usable_extent_enu_m.map(pair => pair.map(v => v.toPrecision(8)).join(" – ")).join(" · ")}</dd></div>}</dl>
      <p>{result.preliminary_blockers.length ? `${t("Preliminary blockers", "Bloqueos preliminares")}: ${result.preliminary_blockers.join(", ")}` : t("Preliminary geometry checks passed.", "Las comprobaciones geométricas preliminares pasaron.")}</p>
      <p>{t("Partition buffers and rank still require local validation. No inversion was run and field suitability remains unverified.", "Los buffers y el rango de las particiones aún requieren validación local. No se ejecutó una inversión y la aptitud de campo sigue sin verificar.")}</p>
      <button className="btn" onClick={download}>{t("Export preview receipt", "Exportar recibo de vista previa")}</button>
    </section>}
    <p>{t("The CLI example exports synthetic input templates. Adapt every physical declaration to your survey before using it.", "El ejemplo de la CLI exporta plantillas sintéticas. Adapte cada declaración física a su levantamiento antes de usarla.")}</p>
    <pre><code>{"python scripts/export_m04_intake_example.py --output-dir <new-data-dir>\npython data-pipeline/run_magnetic_survey.py intake --metadata <metadata.json> --table <acquisition.csv> --output-dir <new-intake-dir>\npython data-pipeline/run_magnetic_survey.py validate --request <new-intake-dir>/request.json --original <new-intake-dir>/observations.csv --output <new-geometry.json>"}</code></pre>
  </details>;
}

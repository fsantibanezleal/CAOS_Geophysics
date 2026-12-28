import { useEffect, useRef, useState } from "react";
import { Download } from "lucide-react";
import { ApiClient } from "../api/client";
import { fetchPhysicalLineage } from "../api/physical-lineage";
import type { PhysicalJob } from "../api/processing-contracts";

export function PhysicalLineageExport({ projectId, ownerId, jobs, api, es, onError }: {
  projectId: string; ownerId: string; jobs: PhysicalJob[]; api: ApiClient; es: boolean; onError: (error: unknown) => void;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false), [done, setDone] = useState(false);
  const pending = useRef<AbortController | null>(null);
  const job = jobs.find(item => item.job_id === selected) ?? jobs.at(-1);
  useEffect(() => () => { pending.current?.abort(); }, []);
  const change = (id: string) => {
    pending.current?.abort(); pending.current = null;
    setSelected(id); setBusy(false); setDone(false);
  };
  const download = async () => {
    if (!job || job.state !== "succeeded" || pending.current) return;
    const controller = new AbortController(); pending.current = controller;
    setBusy(true); setDone(false);
    try {
      const blob = await fetchPhysicalLineage(api, projectId, job, ownerId, controller.signal);
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(blob), link = document.createElement("a");
      link.href = url; link.download = `physical-lineage-${job.job_id}.zip`; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 30_000); setDone(true);
    } catch (error) { if (!controller.signal.aborted) onError(error); }
    finally { if (pending.current === controller) { pending.current = null; setBusy(false); } }
  };
  if (!jobs.length) return null;
  return <section className="processing-provenance" aria-label={t("Physical lineage export", "Exportación de linaje físico")}>
    <h3>{t("Physical lineage export", "Exportación de linaje físico")}</h3>
    <label className="select-control"><span>{t("Physical job", "Trabajo físico")}</span>
      <select className="select" value={job?.job_id ?? ""} onChange={e => change(e.target.value)}>
        {jobs.map(item => <option key={item.job_id} value={item.job_id}>{item.method_id} · {item.job_id} · {item.state}</option>)}
      </select>
    </label>
    <p>{t("Includes derived ancestors and producer records. Original raw bytes are excluded.", "Incluye ancestros derivados y registros de producción. Excluye los bytes originales.")}</p>
    <button type="button" className="btn" disabled={busy || job?.state !== "succeeded"} onClick={() => void download()}>
      <Download size={14} /> {t("Verify and download lineage ZIP", "Verificar y descargar ZIP de linaje")}
    </button>
    {done && <p role="status">{t("Lineage hashes and selected job identity verified.", "Hashes de linaje e identidad del trabajo verificados.")}</p>}
  </section>;
}

import { useState } from "react";
import { methodName } from "../data/metrics";
import { pairedModelError } from "../data/paired-benchmark";
import { appBase, format, type Case } from "../science";

export function PairedBenchmark({ cases, es }: { cases: Case[]; es: boolean }) {
  const [caseId, setCaseId] = useState("");
  const [conditionId, setConditionId] = useState("");
  const [baselineId, setBaselineId] = useState("");
  const [contenderId, setContenderId] = useState("");
  const t = (en: string, sp: string) => es ? sp : en;
  const selectedCase = cases.find(c => c.id === caseId) ?? cases[0];
  const variant = selectedCase?.variants.find(v => v.id === conditionId) ?? selectedCase?.variants[0];
  if (!selectedCase || !variant) return null;
  const methods = Object.keys(variant.methods);
  const baseline = methods.includes(baselineId) ? baselineId : methods[0] ?? "";
  const contender = methods.includes(contenderId) ? contenderId : methods.find(m => m !== baseline) ?? baseline;
  const comparison = pairedModelError(variant, baseline, contender);
  const reasons = {
    "same-method": t("Choose two different methods.", "Seleccione dos métodos distintos."),
    "missing-target": t("Target metadata is unavailable for one or both methods.", "Faltan metadatos del objetivo en uno o ambos métodos."),
    "different-target": t("Targets differ in quantity, units, dimensionality or provenance. A paired delta is unavailable.", "Los objetivos difieren en cantidad, unidades, dimensión o procedencia. No hay diferencia pareada válida."),
    "missing-metric": t("Model RMSE is unavailable for one or both methods.", "El RMSE del modelo no está disponible en uno o ambos métodos."),
  };
  return <section aria-label={t("Paired case comparison", "Comparación pareada por caso")}>
    <h2>{t("Paired case comparison", "Comparación pareada por caso")}</h2>
    <p className="measure">{t("Compare model error within one exported case and condition. Differences use contender minus baseline on the same declared target.", "Compare el error del modelo en un caso y condición exportados. La diferencia resta la referencia al método comparado sobre el mismo objetivo declarado.")}</p>
    <div className="benchmark-controls">
      <label className="select-control">{t("Comparison case", "Caso de comparación")}
        <select className="select" value={selectedCase.id} onChange={e => { setCaseId(e.target.value); setConditionId(""); }}>
          {cases.map(c => <option key={c.id} value={c.id}>{es ? c.name_es : c.name}</option>)}
        </select>
      </label>
      <label className="select-control">{t("Comparison condition", "Condición de comparación")}
        <select className="select" value={variant.id} onChange={e => setConditionId(e.target.value)}>
          {selectedCase.variants.map(v => <option key={v.id} value={v.id}>{es ? v.name_es : v.name}</option>)}
        </select>
      </label>
      {([ [t("Comparison baseline", "Referencia de comparación"), baseline, setBaselineId],
          [t("Comparison contender", "Método comparado"), contender, setContenderId] ] as const).map(([label, value, set]) =>
        <label className="select-control" key={label}>{label}
          <select className="select" value={value} onChange={e => set(e.target.value)}>
            {methods.map(m => <option key={m} value={m}>{methodName(m, es)}</option>)}
          </select>
        </label>)}
    </div>
    <div aria-live="polite" data-testid="paired-benchmark-result">
      {comparison.reason === "comparable" ? <>
        <p>{comparison.target.quantity} · {comparison.target.units} · {typeof comparison.target.dimensionality === "number" ? `${comparison.target.dimensionality}D` : comparison.target.dimensionality}</p>
        <dl>
          <dt>{t("Baseline RMSE", "RMSE de referencia")}</dt><dd>{format(comparison.reference)}</dd>
          <dt>{t("Contender RMSE", "RMSE comparado")}</dt><dd>{format(comparison.value)}</dd>
          <dt>{t("Difference", "Diferencia")}</dt><dd>{format(comparison.delta)}</dd>
          <dt>{t("Contender / baseline", "Comparado / referencia")}</dt><dd>{comparison.ratio === null ? t("Undefined (zero baseline)", "Indefinido (referencia cero)") : format(comparison.ratio)}</dd>
        </dl>
      </> : <p>{reasons[comparison.reason]}</p>}
      <p>{t("Selected result", "Resultado seleccionado")}: {selectedCase.id} / {variant.id}</p>
      <a href={appBase + "data/v2/" + variant.path}>{t("Download exact case result", "Descargar resultado exacto del caso")}</a>
      <p className="small">SHA-256 {variant.sha256}</p>
    </div>
  </section>;
}

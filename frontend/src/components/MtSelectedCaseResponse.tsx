import { useState } from "react";
import type { Curves, Run } from "../science";
import { formatForCurrentLocale as format } from "../lib/number-format";
import { Plot } from "./ScientificPlots";

type Quantity = keyof Curves;
type Props = { run: Run; fitted: Curves; index: number; onIndex: (index: number) => void; es: boolean };

/** Differences in phase follow the shortest signed angular distance. */
export function mtResponseDifference(quantity: Quantity, observed: number, fitted: number) {
  const difference = observed - fitted;
  return quantity === "phase" ? ((difference + 180) % 360 + 360) % 360 - 180 : difference;
}

export function MtFrequencyPicker({ run, fitted, index, onIndex, es, quantity = "apparent" }: Props & { quantity?: Quantity }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const frequencies = run.frequencies ?? [];
  const observed = run.observed as Curves;
  const i = Math.min(Math.max(0, index), frequencies.length - 1);
  if (i < 0 || !observed?.[quantity] || !fitted?.[quantity]) return null;
  const units = { apparent: "Ω m", phase: "°", real: "Ω", imag: "Ω" };
  const names = { apparent: t("Apparent resistivity", "Resistividad aparente"), phase: t("Impedance phase", "Fase de impedancia"),
    real: t("Real impedance", "Impedancia real"), imag: t("Imaginary impedance", "Impedancia imaginaria") };
  return <div className="processing-view-controls" data-testid="mt-frequency-selection">
    <label className="select-control"><span>{t("Selected frequency [Hz]", "Frecuencia seleccionada [Hz]")}</span>
      <select className="select" value={i} onChange={event => onIndex(Number(event.target.value))}>
        {frequencies.map((frequency, j) => <option key={j} value={j}>{format(frequency)}</option>)}
      </select>
    </label>
    <p role="status">{format(frequencies[i])} Hz · {run.active ? (run.active[i] ? t("Fitted frequency", "Frecuencia ajustada") : t("Excluded from fit", "Excluida del ajuste")) : t("Fit mask unavailable", "Máscara de ajuste no disponible")}</p>
    <strong>{names[quantity]} · {units[quantity]}</strong>
    <dl className="parameter-ledger">
      <div><dt>{t("Observed", "Observado")}</dt><dd>{format(observed[quantity][i])} {units[quantity]}</dd></div>
      <div><dt>{t("Final prediction", "Predicción final")}</dt><dd>{format(fitted[quantity][i])} {units[quantity]}</dd></div>
      <div><dt>{t("Observed − predicted", "Observado − predicho")}</dt><dd>{format(mtResponseDifference(quantity, observed[quantity][i], fitted[quantity][i]))} {units[quantity]}</dd></div>
    </dl>
  </div>;
}

export function MtSelectedCaseResponse(props: Props) {
  const { run, fitted, index, onIndex, es } = props;
  const t = (en: string, sp: string) => es ? sp : en;
  const [quantity, setQuantity] = useState<Quantity>("apparent");
  const labels = { apparent: t("Apparent resistivity", "Resistividad aparente"), phase: t("Impedance phase", "Fase de impedancia"),
    real: t("Real impedance", "Impedancia real"), imag: t("Imaginary impedance", "Impedancia imaginaria") };
  const units = { apparent: "Ω m", phase: "°", real: "Ω", imag: "Ω" };
  const frequencies = run.frequencies ?? [], observed = run.observed as Curves;
  if (!frequencies.length || !observed?.[quantity] || !fitted?.[quantity]) return null;
  const differences = observed[quantity].map((value, i) => mtResponseDifference(quantity, value, fitted[quantity][i]));
  const linked = { x: frequencies, logX: true, interactive: true, selectedIndex: Math.min(index, frequencies.length - 1), onSelect: onIndex,
    xLabel: t("Frequency · Hz", "Frecuencia · Hz"), yLabel: units[quantity] };
  return <section aria-label={t("Linked MT frequency response", "Respuesta MT vinculada por frecuencia")}>
    <label className="select-control"><span>{t("Response quantity", "Magnitud de respuesta")}</span>
      <select className="select" value={quantity} onChange={event => setQuantity(event.target.value as Quantity)}>
        {(Object.keys(labels) as Quantity[]).map(key => <option key={key} value={key}>{labels[key]} · {units[key]}</option>)}
      </select>
    </label>
    <MtFrequencyPicker {...props} quantity={quantity} />
    <div className="two-plots">
      <Plot {...linked} title={labels[quantity]} logY={quantity === "apparent"} series={[
        { name: t("Observed", "Observado"), values: observed[quantity], points: true },
        { name: t("Final prediction", "Predicción final"), values: fitted[quantity] },
      ]} />
      <Plot {...linked} title={t("Signed residual · observed − predicted", "Residuo firmado · observado − predicho")}
        zeroCentered series={[{ name: t("Residual", "Residuo"), values: differences }]} />
    </div>
    <p className="plot-note">{t("Residuals are differences of the displayed quantities. Phase uses the shortest signed angular difference. Predictions belong to the final model.",
      "Los residuos son diferencias de las magnitudes mostradas. La fase usa la menor diferencia angular firmada. Las predicciones corresponden al modelo final.")}</p>
  </section>;
}

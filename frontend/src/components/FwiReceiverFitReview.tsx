import { useMemo } from "react";
import { FWI_METHODS, type FwiAdmission } from "../api/fwi-local-contracts";
import { fwiReceiverFit } from "../api/fwi-receiver-fit";
import { formatForCurrentLocale } from "../lib/number-format";

/** Receiver selection is shared with the terminal gather and trace views. */
export function FwiReceiverFitReview({ admitted, shot, receiver, onReceiver, es }: {
  admitted: FwiAdmission; shot: number; receiver: number; onReceiver: (index: number) => void; es: boolean;
}) {
  const t = (en: string, sp: string) => es ? sp : en;
  const fit = useMemo(() => fwiReceiverFit(admitted, shot), [admitted, shot]);
  const number = (v: number | null) => v === null ? "n/a" : formatForCurrentLocale(v, { maximumSignificantDigits: 5 });
  return <section aria-label={t("Terminal receiver fit", "Ajuste terminal por receptor")}>
    <h3>{t("Terminal receiver fit", "Ajuste terminal por receptor")}</h3>
    <p>{t("Source x", "Fuente x")} {fit.sourceX} m. {t("Relative MSE is squared observed-minus-predicted error divided by observed energy. Zero-energy traces are n/a. Select a receiver to update linked views.", "El MSE relativo divide el error cuadrático observado menos predicho por la energía observada. Las trazas sin energía son n/a. Seleccione un receptor para actualizar las vistas vinculadas.")}</p>
    {FWI_METHODS.map(method => <p key={method}>{method} · {t("Pooled fitted", "Ajuste conjunto")}: {number(fit.pooled[method].fitted)} · {t("Pooled withheld", "Reserva conjunta")}: {number(fit.pooled[method].withheld)}</p>)}
    <div className="table-scroll"><table className="cmp-table"><thead><tr>
      <th>{t("Receiver x [m]", "Receptor x [m]")}</th><th>{t("Role", "Rol")}</th>
      {FWI_METHODS.map(method => <th key={method}>{method} · MSE [1]</th>)}
    </tr></thead><tbody>{fit.rows.map(row => <tr key={row.receiver}>
      <th scope="row"><button className="btn" aria-pressed={receiver === row.receiver} onClick={() => onReceiver(row.receiver)}>{row.receiver} · {row.x} m</button></th>
      <td>{row.fitted ? t("Fitted", "Ajustado") : t("Withheld", "Reservado")}</td>
      {FWI_METHODS.map(method => <td key={method}>{number(row.methods[method].relativeMse)}</td>)}
    </tr>)}</tbody></table></div>
    <p>{t("Mean signed residual on selected receiver [point-source-amplitude]", "Residual medio con signo del receptor seleccionado [amplitud de fuente puntual]")}: {FWI_METHODS.map(method => `${method} ${number(fit.rows[receiver]?.methods[method].meanSignedResidual ?? null)}`).join(" · ")}</p>
  </section>;
}

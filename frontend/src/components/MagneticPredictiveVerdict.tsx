import type { MagneticLocalView } from "../api/magnetic-local-result";

/** Display the stored split scores without selecting or retuning a model. */
export function MagneticPredictiveVerdict({ view, es }: { view: MagneticLocalView; es: boolean }) {
  const t = (en: string, sp: string) => es ? sp : en;
  const development = Number((view.metrics.development as Record<string, unknown>).rms_nT);
  const outer = Number((view.metrics.outer as Record<string, unknown>).rms_nT);
  const format = (value: number) => new Intl.NumberFormat(es ? "es-CL" : "en-US", { maximumSignificantDigits: 7 }).format(value);
  const comparison = outer > development
    ? t("Outer RMS exceeds development RMS.", "El RMS externo supera al RMS de desarrollo.")
    : outer < development
      ? t("Outer RMS is lower than development RMS.", "El RMS externo es menor que el RMS de desarrollo.")
      : t("Outer and development RMS are equal.", "Los RMS externo y de desarrollo son iguales.");
  return <section className="project-note" data-testid="m04-predictive-verdict">
    <h2>{t("Predictive verdict", "Veredicto predictivo")}</h2>
    <p><strong>{t("Scientific acceptance not established", "Aceptación científica no establecida")}</strong></p>
    <p>{t("Development RMS", "RMS de desarrollo")} {format(development)} nT · {t("Outer RMS", "RMS externo")} {format(outer)} nT</p>
    <p>{comparison} {t("These stored scores do not establish field validity or authorize online use.", "Estos puntajes guardados no establecen validez de campo ni autorizan el uso en línea.")}</p>
  </section>;
}

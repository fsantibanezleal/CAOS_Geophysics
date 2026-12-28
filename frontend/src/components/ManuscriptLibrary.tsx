import { useShellLang } from "@fasl-work/caos-app-shell";
import report from "../../../manuscripts/inverse-earth-studio-report-0.04.003/main.pdf?url";
import paper from "../../../manuscripts/geometry-normalized-traveltime-refinement-v001/main.pdf?url";
import reportCoverage from "../../../manuscripts/inverse-earth-studio-report-0.04.003/coverage.json";
import paperCoverage from "../../../manuscripts/geometry-normalized-traveltime-refinement-v001/coverage.json";

const base = "https://github.com/fsantibanezleal/CAOS_Geophysics/blob/main/manuscripts/";
const records = [
  { title: "Inverse Earth Studio: a reproducible geophysical workbench for processing, forward modelling, inversion, and scientific review",
    folder: "inverse-earth-studio-report-0.04.003", pdf: report, coverage: reportCoverage },
  { title: "Geometry-normalized residual learning for first-arrival traveltime tomography: a controlled synthetic comparison",
    folder: "geometry-normalized-traveltime-refinement-v001", pdf: paper, coverage: paperCoverage },
];

/** Published files are not implied by the presence of a repository PDF. */
export function ManuscriptLibrary() {
  const es = useShellLang() === "es";
  const t = (en: string, sp: string) => es ? sp : en;
  return <section className="method-article" aria-labelledby="manuscript-library-title">
    <h2 id="manuscript-library-title">{t("Technical report and research manuscript", "Informe técnico y manuscrito de investigación")}</h2>
    {records.map((record, i) => <article key={record.folder} className="method-article">
      <h3>{record.title}</h3>
      <p>{i === 0 ? t("Technical report · English", "Informe técnico · Inglés")
        : t("Research manuscript · English · Synthetic comparison with a negative primary result", "Manuscrito · Inglés · Comparación sintética con resultado principal negativo")}</p>
      <p>{t("Repository version. DOI not assigned; independent publication review remains pending.",
        "Versión del repositorio. Sin DOI asignado; la revisión independiente para publicación sigue pendiente.")}</p>
      <p><a className="btn" href={record.pdf} target="_blank" rel="noreferrer">{t("Read PDF", "Leer PDF")}</a>{" "}
        <a className="btn" href={base + record.folder + "/main.tex"}>{t("LaTeX source", "Fuente LaTeX")}</a>{" "}
        <a className="btn" href={base + record.folder + "/coverage.json"}>{t("Coverage map", "Mapa de cobertura")}</a></p>
      <details><summary>{t("Declared coverage", "Cobertura declarada")}</summary>
        <ul>{Object.keys(record.coverage.claims ?? {}).map(id => <li key={id}>{id}</li>)}
        {"methods" in record.coverage && Object.keys(record.coverage.methods).map(id => <li key={id}>{id}</li>)}
        {"contracts" in record.coverage && Object.keys(record.coverage.contracts).map(id => <li key={id}>{id}</li>)}</ul>
      </details>
    </article>)}
  </section>;
}

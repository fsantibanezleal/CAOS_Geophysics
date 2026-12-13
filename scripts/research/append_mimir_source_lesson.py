"""Add the pinned MIMIR source-reproduction experiment to the existing M12 lesson.

The script is idempotent and keeps the bilingual lesson mirrored. It reads the
committed source receipt when executed through the normal notebook runner; it
does not train, download data, or present oracle-selected scores as held-out
evidence.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NOTEBOOK = "08-learning/05-m12-velocity-checkpoint.ipynb"
SOURCES = [
    "https://arxiv.org/abs/2605.09960",
    "https://github.com/ISAO9/mimir/tree/c7fb9c6a5839662ad2dd4a60869dec2dd74927a0",
    "https://github.com/ISAO9/mimir/blob/c7fb9c6a5839662ad2dd4a60869dec2dd74927a0/scripts/40_train_tgv.py",
]
DATA = [
    "docs/validation/mimir-source-reproduction-2026-12-13.json",
    "docs/validation/mimir-heldout-paired-2026-12-13.json",
    "docs/validation/mimir-heldout-paired-2026-12-13.md",
    "docs/research/m12-mimir-tgv2-source-audit-2026-11-06.md",
]

LESSON = {
    "en": {
        "context": """### External method reproduction: faithful code is not held-out evidence

The pinned MIMIR-TGV² author run answers a reproducibility question. It replays the published configuration and all 15 benchmark/seed pairs from one immutable source commit. The authors' trainer receives the exact synthetic velocity grid and selects its checkpoint by velocity error against that grid. Consequently, its reported best-epoch metrics are oracle-selected; the label “validation” does not make them observation-only validation. Read this reproduction beside, never pooled with, this notebook's family/acquisition-disjoint results.

The data-loss operator also differs from the observation generator: training integrates along straight rays, while synthetic arrivals come from fast marching. That mismatch is retained in the author-protocol result. The separate leakage-safe runner selects checkpoints using validation source gathers and scores untouched test gathers; it is a different experiment and has its own acceptance gate. The source audit records geometry, licensing and transfer limits.""",
        "plot_intro": "The points are the five author-protocol seeds per synthetic benchmark. Dark circles show our recomputed means and population standard deviations from the individual receipt rows; orange squares and bars reproduce the rounded paper Table 1 values. The spread remains visible when the means are close.",
        "after_plot": "The reproduced means are close to the paper's rounded means, while the curved-fault population spread is larger locally. Table 1 does not identify the standard-deviation denominator, so the receipt preserves both population and sample estimates. These bars describe seed dispersion, not confidence intervals. Similarity supports source-level reproducibility only: oracle checkpoint selection and the straight-ray/FMM mismatch prevent interpreting this plot as an unbiased held-out comparison or evidence of field transfer.",
        "objective": "- Audit one pinned SOTA source reproduction and distinguish it from the product M-12 outer evaluation.",
        "data": "The machine-readable receipt records the exact source commit, synthetic archive hashes, checkpoint hashes, all 15 seed outcomes, hardware, package versions, run settings and paper-table values. The linked source audit explains oracle checkpoint selection, forward-operator mismatch, acquisition geometry and transfer limits.",
        "summary": "The source reproduction is useful for auditing the implementation and the published table. It is not a second independent method comparison because it reuses the paper protocol, selects on truth and evaluates only generated cases. A close mean does not erase the changed spread or fix selection leakage. Keep this result separate from M-12 test metrics and from the observation-only follow-up.",
        "comparison": "### Matched held-out comparison against the classical control\n\nFive source-grouped runs were completed for each of three synthetic cases. Both methods use identical train, validation and untouched test source gathers. The classical control uses the pinned fast-marching, curved-ray Jacobian and regularized LSMR baseline. Each method selects its iterate using validation travel-time RMSE, then both are scored with an independent fast-marching operator. Truth-based velocity errors remain separate post-selection synthetic diagnostics.\n\nFor Gaussian, layered and curved-fault cases, mean independent test travel-time RMSE ratios (MIMIR/classical) are 1.003, 0.955 and 1.004. Post-selection velocity-RMSE ratios are 1.155, 0.557 and 0.611. Five paired seeds make the bootstrap intervals descriptive; they are not significance tests. The figure shows every paired seed. Neither metric establishes transfer to field surveys.",
        "refs": "- Kurosawa, *Total Generalized Variation regularization closes the gap between neural-field and classical methods in seismic travel-time tomography*, arXiv:2605.09960 v1: https://arxiv.org/abs/2605.09960\n- Pinned MIMIR source, commit `c7fb9c6a5839662ad2dd4a60869dec2dd74927a0`: https://github.com/ISAO9/mimir/tree/c7fb9c6a5839662ad2dd4a60869dec2dd74927a0\n- Pinned author training script: https://github.com/ISAO9/mimir/blob/c7fb9c6a5839662ad2dd4a60869dec2dd74927a0/scripts/40_train_tgv.py",
    },
    "es": {
        "context": """### Reproducción del método externo: código fiel no equivale a evaluación retenida

La ejecución fijada de MIMIR-TGV² responde una pregunta de reproducibilidad. Repite la configuración publicada y los 15 pares modelo/semilla desde un único commit inmutable. El entrenador de los autores recibe la grilla exacta de velocidad sintética y selecciona el checkpoint por el error de velocidad contra esa grilla. Por tanto, las métricas de su mejor época se seleccionan con conocimiento oracular; llamarlas “validación” no las convierte en validación basada solo en observaciones. Lee esta reproducción junto a los resultados M-12 de esta lección, pero nunca los combines.

El operador de la pérdida también difiere del generador de observaciones: el entrenamiento integra por rayos rectos y las llegadas sintéticas se generan con marcha rápida. Ese desacuerdo se conserva en el protocolo original. El ejecutor separado sin filtración selecciona checkpoints con grupos de fuentes de validación y evalúa grupos de prueba intactos; es otro experimento y tiene su propia puerta de aceptación. La auditoría documenta geometría, licencia y límites de transferencia.""",
        "plot_intro": "Los puntos representan las cinco semillas del protocolo de los autores por cada modelo sintético. Los círculos oscuros muestran las medias y desviaciones poblacionales recalculadas desde las filas individuales del recibo; los cuadrados naranjas y sus barras reproducen los valores redondeados de la Tabla 1. La dispersión se mantiene visible aunque las medias sean cercanas.",
        "after_plot": "Las medias reproducidas son cercanas a las medias redondeadas del artículo, mientras que la dispersión poblacional de la falla curva es mayor en nuestra ejecución. La Tabla 1 no identifica el denominador de la desviación estándar; por eso el recibo conserva tanto la estimación poblacional como la muestral. Estas barras describen dispersión entre semillas, no intervalos de confianza. La similitud solo respalda reproducibilidad del código: seleccionar checkpoints con la verdad y la diferencia entre rayo recto y marcha rápida impiden interpretar la figura como comparación retenida imparcial o como transferencia a terreno.",
        "objective": "- Auditar una reproducción fijada de un método SOTA y distinguirla de la evaluación externa M-12 del producto.",
        "data": "El recibo legible por máquina registra el commit exacto, hashes de los archivos sintéticos y checkpoints, los 15 resultados por semilla, hardware, versiones de paquetes, parámetros y valores publicados. La auditoría enlazada explica la selección oracular, la diferencia entre operadores, la geometría de adquisición y los límites de transferencia.",
        "summary": "La reproducción sirve para auditar la implementación y la tabla publicada. No es una segunda comparación independiente de métodos: reutiliza el protocolo del artículo, selecciona con la verdad y evalúa solo casos generados. Una media cercana no elimina la diferencia de dispersión ni corrige la filtración de selección. Mantén este resultado separado de las métricas de prueba M-12 y del experimento posterior con selección solo por observaciones.",
        "comparison": "### Comparación retenida y emparejada con el control clásico\n\nSe completaron cinco ejecuciones agrupadas por fuente para cada uno de tres casos sintéticos. Ambos métodos usan las mismas fuentes de entrenamiento, validación y prueba intacta. El control clásico usa el método fijado de marcha rápida, Jacobiano de rayos curvos y mínimos cuadrados regularizados por LSMR. Cada método selecciona su iteración con RMSE de tiempos de viaje de validación; luego ambos se evalúan con un operador independiente de marcha rápida. Los errores de velocidad contra la verdad son diagnósticos sintéticos separados y posteriores a la selección.\n\nPara los casos gaussiano, estratificado y falla curva, las razones de RMSE medio de tiempos de viaje de prueba independientes (MIMIR/clásico) son 1.003, 0.955 y 1.004. Las razones de RMSE de velocidad posterior a la selección son 1.155, 0.557 y 0.611. Cinco semillas emparejadas hacen que los intervalos bootstrap sean descriptivos, no pruebas de significancia. La figura muestra cada semilla emparejada. Ninguna métrica demuestra transferencia a estudios de terreno.",
        "refs": "- Kurosawa, *Total Generalized Variation regularization closes the gap between neural-field and classical methods in seismic travel-time tomography*, arXiv:2605.09960 v1: https://arxiv.org/abs/2605.09960\n- Código MIMIR fijado, commit `c7fb9c6a5839662ad2dd4a60869dec2dd74927a0`: https://github.com/ISAO9/mimir/tree/c7fb9c6a5839662ad2dd4a60869dec2dd74927a0\n- Script de entrenamiento fijado de los autores: https://github.com/ISAO9/mimir/blob/c7fb9c6a5839662ad2dd4a60869dec2dd74927a0/scripts/40_train_tgv.py",
    },
}

SUMMARY_CODE = '''# Recompute the pinned author-protocol summary from the seed-level receipt.
from pathlib import Path
import json
import pandas as pd

name = "docs/validation/mimir-source-reproduction-2026-12-13.json"
root = next(p for p in (Path.cwd(), *Path.cwd().parents) if (p / name).is_file())
receipt = json.loads((root / name).read_text(encoding="utf-8"))
assert receipt["status"] == "completed_source_reproduction_not_leakage_safe_evaluation"
assert receipt["protocol"]["runs"] == 15 and receipt["protocol"]["selection_is_oracle"]
rows = pd.DataFrame(receipt["per_seed_metrics"])
assert len(rows) == 15 and rows.groupby("benchmark")["seed"].nunique().eq(5).all()
local = rows.groupby("benchmark")["truth_selected_velocity_rmse_km_s"].agg(
    n="count", local_mean_km_s="mean",
    local_population_sd=lambda x: x.std(ddof=0), local_sample_sd="std").reset_index()
items = receipt["published_table_comparison"]["benchmarks"]
paper = pd.DataFrame([
    {"benchmark": k, "paper_mean_km_s_rounded": v["paper_table_1"]["best_rmse_mean"],
     "paper_sd_rounded": v["paper_table_1"]["best_rmse_std"]}
    for k, v in items.items()])
summary = local.merge(paper, on="benchmark", validate="one_to_one")
if NOTEBOOK_LOCALE == "es":
    summary = summary.rename(columns={"benchmark": "modelo", "local_mean_km_s": "media_local_km_s",
        "local_population_sd": "desv_poblacional_local", "local_sample_sd": "desv_muestral_local",
        "paper_mean_km_s_rounded": "media_articulo_redondeada", "paper_sd_rounded": "desv_articulo_redondeada"})
display(summary.round(4))
print("Pinned MIMIR:", receipt["source"]["commit"], "| oracle selection:",
      receipt["protocol"]["selection_is_oracle"], "| independent test:",
      receipt["protocol"]["metrics_are_independent_test_metrics"])
'''

PLOT_CODE = '''# Plot every author-protocol seed beside the recomputed and published aggregates.
import matplotlib.pyplot as plt, numpy as np

cases = receipt["protocol"]["benchmarks"]
es = NOTEBOOK_LOCALE == "es"
labels = ["Anomalía", "Estratificado", "Falla curva"] if es else ["Gaussian", "Layered", "Curved"]
local_label = "Media local ± DE poblacional" if es else "Local mean ± population SD"
paper_label = "Tabla 1 del artículo (redondeada)" if es else "Paper Table 1 (rounded)"
fig, ax = plt.subplots(figsize=(9.5, 5.2), constrained_layout=True)
for x, case in enumerate(cases):
    values = rows.loc[rows["benchmark"] == case,
                      "truth_selected_velocity_rmse_km_s"].to_numpy()
    ax.scatter(x + np.linspace(-0.10, 0.10, len(values)), values, s=46,
               color="#6e9292", edgecolor="white", linewidth=0.7, zorder=3)
    local = receipt["recomputed_summary"][case]["best_rmse"]
    ax.errorbar(x - 0.15, local["mean"], yerr=local["population_std"],
                fmt="o", color="#244d59", capsize=4, markersize=7,
                linewidth=1.8, zorder=5,
                label=local_label if x == 0 else None)
    paper = receipt["published_table_comparison"]["benchmarks"][case]["paper_table_1"]
    ax.errorbar(x + 0.15, paper["best_rmse_mean"], yerr=paper["best_rmse_std"],
                fmt="s", color="#c06a43", capsize=4, markersize=6,
                linewidth=1.6, zorder=5,
                label=paper_label if x == 0 else None)
ax.set_xticks(range(len(cases)), labels)
ax.set_ylabel("RMSE de velocidad (km/s)" if es else "Velocity RMSE (km/s)")
ax.set_title("MIMIR-TGV²: reproducción del código fijado" if es else "MIMIR-TGV²: pinned source reproduction")
ax.grid(axis="y", alpha=0.24)
ax.legend(frameon=False)
plt.show()
'''

PAIRED_PLOT_CODE = '''# Plot all paired held-out seed results from the common comparison artifact.
import matplotlib.pyplot as plt, numpy as np

comparison = json.loads((root / "docs/validation/mimir-heldout-paired-2026-12-13.json").read_text(encoding="utf-8"))
cases = list(comparison["benchmarks"])
es = NOTEBOOK_LOCALE == "es"
labels = ["Gaussiano", "Estratificado", "Falla curva"] if es else ["Gaussian", "Layered", "Curved fault"]
model_a, model_b = "MIMIR", ("Rayos curvos + LSMR" if es else "Curved ray + LSMR")
fig, axes = plt.subplots(1, 2, figsize=(12, 5.3), constrained_layout=True)
panels = (
    ("mimir_test_fmm_rmse_s", "classical_test_fmm_rmse_s", "RMSE de tiempo (s)" if es else "Travel-time RMSE (s)"),
    ("mimir_velocity_rmse_km_s", "classical_velocity_rmse_km_s",
     "RMSE de velocidad (km/s)" if es else "Velocity RMSE (km/s)"),
)
for ax, (field_a, field_b, ylabel) in zip(axes, panels, strict=True):
    for x, case in enumerate(cases):
        seeds = comparison["benchmarks"][case]["seed_rows"]
        a = np.array([row[field_a] for row in seeds])
        b = np.array([row[field_b] for row in seeds])
        for av, bv in zip(a, b, strict=True):
            ax.plot([x - .11, x + .11], [av, bv], color="#9ca7aa", alpha=.55, linewidth=1)
        ax.scatter(np.full(len(a), x - .11), a, color="#245b70", label=model_a if x == 0 else None, zorder=3)
        ax.scatter(np.full(len(b), x + .11), b, color="#c06a43", marker="s",
                   label=model_b if x == 0 else None, zorder=3)
    ax.set_xticks(range(len(cases)), labels)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=.24)
    ax.legend(frameon=False)
axes[0].set_title("Prueba con operador común" if es else "Common-operator test")
axes[1].set_title("Diagnóstico sintético posterior" if es else "Post-selection synthetic diagnostic")
plt.show()
'''


def markdown_cell(cell_id: str, text: str) -> dict[str, object]:
    return {"cell_type": "markdown", "id": cell_id, "metadata": {},
            "source": (text + "\n").splitlines(keepends=True)}


def code_cell(cell_id: str, source: str) -> dict[str, object]:
    return {"cell_type": "code", "id": cell_id, "metadata": {},
            "source": source.splitlines(keepends=True), "execution_count": None,
            "outputs": []}


def build(language: str) -> Path:
    path = ROOT / "notebooks" / language / NOTEBOOK
    notebook = json.loads(path.read_text(encoding="utf-8"))
    lesson = LESSON[language]
    cells = notebook["cells"]
    first = "".join(cells[0]["source"])
    if lesson["objective"] not in first:
        cells[0]["source"] = (first.rstrip() + "\n\n" + lesson["objective"] + "\n").splitlines(keepends=True)
    data_heading = "## Data" if language == "en" else "## Datos"
    data_cell = next(cell for cell in cells if cell["cell_type"] == "markdown"
                     and data_heading in "".join(cell["source"]))
    data_text = "".join(data_cell["source"])
    marker = "machine-readable receipt" if language == "en" else "recibo legible por máquina"
    if marker not in data_text:
        data_cell["source"] = (data_text.rstrip() + "\n\n" + lesson["data"] + "\n").splitlines(keepends=True)
    summary_cell = next(cell for cell in cells if cell["cell_type"] == "markdown"
                        and ("## Summary" if language == "en" else "## Resumen") in "".join(cell["source"]))
    summary_text = "".join(summary_cell["source"])
    if lesson["summary"] not in summary_text:
        summary_cell["source"] = (summary_text.rstrip() + "\n\n" + lesson["summary"] + "\n").splitlines(keepends=True)
    refs_heading = "## References" if language == "en" else "## Referencias"
    refs_cell = next(cell for cell in cells if cell["cell_type"] == "markdown" and refs_heading in "".join(cell["source"]))
    refs_text = "".join(refs_cell["source"])
    if SOURCES[0] not in refs_text:
        refs_cell["source"] = (refs_text.rstrip() + "\n\n" + lesson["refs"] + "\n").splitlines(keepends=True)
    metadata = notebook["metadata"]["caos"]
    metadata["data"] = list(dict.fromkeys(metadata["data"] + DATA))
    metadata["sources"] = list(dict.fromkeys(metadata["sources"] + SOURCES))
    section_id = f"{language}-mimir-source-context"
    if not any(cell.get("id") == section_id for cell in cells):
        results_heading = "## Results" if language == "en" else "## Resultados"
        result_index = next(i for i, cell in enumerate(cells)
                            if cell["cell_type"] == "markdown"
                            and results_heading in "".join(cell["source"]))
        additions = [
            markdown_cell(section_id, lesson["context"]),
            code_cell(f"{language}-mimir-source-recompute",
                      f"NOTEBOOK_LOCALE = {language!r}\n" + SUMMARY_CODE),
            markdown_cell(f"{language}-mimir-source-plot-intro", lesson["plot_intro"]),
            code_cell(f"{language}-mimir-source-plot",
                      f"NOTEBOOK_LOCALE = {language!r}\n" + PLOT_CODE),
            markdown_cell(f"{language}-mimir-source-plot-reading", lesson["after_plot"]),
            markdown_cell(f"{language}-mimir-paired-comparison-context", lesson["comparison"]),
            code_cell(f"{language}-mimir-paired-comparison-plot",
                      f"NOTEBOOK_LOCALE = {language!r}\n" + PAIRED_PLOT_CODE),
        ]
        cells[result_index:result_index] = additions
    paired_context_id = f"{language}-mimir-paired-comparison-context"
    if not any(cell.get("id") == paired_context_id for cell in cells):
        plot_reading_id = f"{language}-mimir-source-plot-reading"
        plot_reading_index = next(i for i, cell in enumerate(cells)
                                  if cell.get("id") == plot_reading_id)
        cells[plot_reading_index + 1:plot_reading_index + 1] = [
            markdown_cell(paired_context_id, lesson["comparison"]),
            code_cell(f"{language}-mimir-paired-comparison-plot",
                      f"NOTEBOOK_LOCALE = {language!r}\n" + PAIRED_PLOT_CODE),
        ]
    localized_code = {
        f"{language}-mimir-source-recompute": f"NOTEBOOK_LOCALE = {language!r}\n" + SUMMARY_CODE,
        f"{language}-mimir-source-plot": f"NOTEBOOK_LOCALE = {language!r}\n" + PLOT_CODE,
        f"{language}-mimir-paired-comparison-plot": f"NOTEBOOK_LOCALE = {language!r}\n" + PAIRED_PLOT_CODE,
    }
    for cell_id, source in localized_code.items():
        cell = next(cell for cell in cells if cell.get("id") == cell_id)
        new_source = source.splitlines(keepends=True)
        if cell["source"] != new_source:
            cell["source"] = new_source
            cell["execution_count"] = None
            cell["outputs"] = []
    path.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    for locale in ("en", "es"):
        print(build(locale).relative_to(ROOT))

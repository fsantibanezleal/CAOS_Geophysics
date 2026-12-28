import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { createElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import control from "../../../docs/design/features/m07-slagdump-ert/synthetic-control.json";
import { ertLessons, flatWenner, lessonPosition } from "../data/ert-scientific-course";
import { ErtScientificCourse } from "../components/ErtScientificCourse";

const language = vi.hoisted(() => ({ value: "en" }));
vi.mock("@fasl-work/caos-app-shell", () => ({
  useShellLang: () => language.value,
  Equation: ({ tex }: { tex: string }) => createElement("div", null, tex),
  Callout: ({ children }: { children: ReactNode }) => createElement("aside", null, children),
}));

function renderLesson(id: string, view: "theory" | "implementation") {
  return renderToStaticMarkup(createElement(MemoryRouter, {
    initialEntries: ["/?ert-lesson=" + id],
    children: createElement(ErtScientificCourse, { view }),
  }));
}

describe("M07 interactive scientific course", () => {
  it("calculates the signed flat Wenner response and rejects invalid inputs", () => {
    expect(flatWenner(2, 3).factor).toBeCloseTo(4 * Math.PI);
    expect(flatWenner(2, -3).apparentResistivity).toBeCloseTo(-12 * Math.PI);
    expect(() => flatWenner(0, 1)).toThrow(RangeError);
    expect(() => flatWenner(1, Infinity)).toThrow(RangeError);
  });

  it("binds the exercise to the synthetic receipt and recomputes its held-out score", () => {
    const path = "../../../docs/design/features/m07-slagdump-ert/synthetic-control.json";
    const bytes = readFileSync(new URL(path, import.meta.url));
    const digest = createHash("sha256").update(bytes).digest("hex");
    expect(digest).toBe(readFileSync(new URL(path + ".sha256", import.meta.url), "utf8").trim());
    expect(control.experiment.is_field_data).toBe(false);
    const rows = control.split.heldout_rows;
    expect(rows.every(row => !control.split.training_rows.includes(row))).toBe(true);
    const rmse = Math.sqrt(rows.reduce((sum, row) => sum +
      (Math.log(control.inverse.predicted_r_ohm[row]) - Math.log(control.inverse.observed_r_ohm[row])) ** 2, 0) / rows.length);
    expect(rmse).toBeCloseTo(control.inverse.heldout_log_r_rmse, 10);
    expect(control.inverse.model_cell_center_xz_m.length).toBe(control.inverse.model_resistivity_ohm_m.length);
    expect(control.inverse.coverage_log10_sensitivity_per_cell.length).toBe(control.inverse.mesh_cells);
  });

  it.each(["en", "es"])("renders each lesson and its localized controls in %s", lang => {
    language.value = lang;
    for (const [index, lesson] of ertLessons.entries()) {
      const html = renderLesson(lesson.id, "implementation");
      expect(html).toContain(lesson.title[lang === "es" ? 1 : 0]);
      expect(html).toContain(lesson.command);
      expect(html).toContain('aria-expanded="false"');
      expect(lessonPosition(lesson.id)).toBe(index);
    }
    expect(renderLesson("measurement", "theory")).toContain('type="checkbox"');
    expect(renderLesson("geometry", "theory")).toContain('type="range"');
    expect(renderLesson("validation", "theory")).toContain('type="range"');
    expect(renderLesson("interpretation", "theory")).toContain("<svg");
    expect(lessonPosition("unknown")).toBe(0);
  });
});


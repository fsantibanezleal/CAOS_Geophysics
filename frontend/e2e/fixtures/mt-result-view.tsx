import { createRoot } from "react-dom/client";
import { CitationsProvider } from "@fasl-work/caos-app-shell";
import "@fasl-work/caos-app-shell/styles.css";
import "@fasl-work/caos-app-shell/chart.css";
import "../../src/styles.css";
import { parseMtResult } from "../../src/api/mt-contracts";
import { MtScientificInstrument } from "../../src/components/MtScientificInstrument";
import { CITATIONS } from "../../src/data/citations";
import actual from "../../src/test/fixtures/mt-actual.json";

// Recorded parser-verified test results, with no API or simulated solver.
const result = parseMtResult(location.search.includes("qc") ? actual.m05 : actual.m06);
createRoot(document.getElementById("root")!).render(<CitationsProvider items={CITATIONS}><MtScientificInstrument result={result} es={false}/></CitationsProvider>);

import { createRoot } from "react-dom/client";
import { CitationsProvider } from "@fasl-work/caos-app-shell";
import { JointProjectWorkbench } from "../../src/components/JointProjectWorkbench";
import { CITATIONS } from "../../src/data/citations";

createRoot(document.getElementById("root")!).render(
  <CitationsProvider items={CITATIONS}>
    <JointProjectWorkbench projectId="22222222-2222-4222-8222-222222222222" es={false} onManage={() => {}} onCurated={() => {}} />
  </CitationsProvider>,
);

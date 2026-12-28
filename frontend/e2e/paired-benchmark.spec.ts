import { expect, test } from "@playwright/test";

test("paired benchmark follows the selected case, condition and target", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("caos.lang", "en"));
  await page.goto("/benchmark");
  const panel = page.getByRole("region", { name: "Paired case comparison" });
  await expect(panel).toBeVisible({ timeout: 30_000 });
  await expect(panel.getByTestId("paired-benchmark-result")).toContainText("Difference");
  await panel.getByLabel("Comparison condition").selectOption("noise");
  await expect(panel.getByTestId("paired-benchmark-result")).toContainText("/ noise");
  await expect(panel.getByRole("link", { name: "Download exact case result" })).toHaveAttribute("href", /\/noise\.json$/);
  await page.getByLabel("Family", { exact: true }).selectOption("learned");
  await panel.getByLabel("Comparison contender").selectOption("cnn");
  await expect(panel.getByTestId("paired-benchmark-result")).toContainText("Targets differ");
  await expect(panel.getByTestId("paired-benchmark-result")).not.toContainText("Difference");
});

import { expect, test } from "@playwright/test";

test("recorded playback stops at the end and pauses on view, visibility and motion changes", async ({ page }) => {
  await page.goto("/app?case=FWI_LAYERED");
  await expect(page.locator(".wave-stage canvas").first()).toBeVisible({ timeout: 60_000 });
  await page.getByRole("button", { name: "Experiment controls", exact: true }).click();
  await page.getByRole("button", { name: "Replay", exact: true }).click();
  await page.getByLabel("Animation process", { exact: true }).selectOption("wave");
  const slider = page.getByLabel("Replay frame", { exact: true });
  const last = Number(await slider.getAttribute("max"));
  expect(last).toBeGreaterThan(1);
  await slider.fill(String(last - 1));
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(slider).toHaveValue(String(last));
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.getByRole("tab", { name: "Data", exact: true }).click();
  await page.getByRole("tab", { name: "Model", exact: true }).click();
  await page.getByRole("button", { name: "Experiment controls", exact: true }).click();
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeVisible();
  const paused = await slider.inputValue();
  await page.waitForTimeout(350);
  await expect(slider).toHaveValue(paused);

  await page.getByRole("button", { name: "Play", exact: true }).click();
  await page.evaluate(() => {
    Object.defineProperty(document, "hidden", { configurable: true, value: true });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeDisabled();
  await page.evaluate(() => {
    Reflect.deleteProperty(document, "hidden");
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(page.getByRole("button", { name: "Play", exact: true })).toBeDisabled();
  await slider.fill("4");
  await expect(slider).toHaveValue("4");
});

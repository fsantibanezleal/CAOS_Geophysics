import { expect, test } from "@playwright/test";

test("owned project instrument follows browser history and rejects public case routes", async ({ page }) => {
  const project = "11111111-1111-4111-8111-111111111111";
  await page.goto(`/app?project=${project}&instrument=frenchman-flat`);
  const instrument = page.getByRole("combobox", { name: "Project method", exact: true });
  await expect(instrument).toHaveValue("gravity");
  await instrument.selectOption("mt");
  await expect(page).toHaveURL(new RegExp(`project=${project}.*instrument=mt`));
  await instrument.selectOption("profiles");
  await expect(instrument).toHaveValue("profiles");
  await page.goBack();
  await expect(instrument).toHaveValue("mt");
  await page.goForward();
  await expect(instrument).toHaveValue("profiles");
  await expect(page).toHaveURL(new RegExp(`project=${project}.*instrument=profiles`));
});

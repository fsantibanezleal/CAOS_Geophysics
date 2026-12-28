import { test, expect } from "@playwright/test";

test("Boulder source explorer switches original flights and lines", async ({ page }) => {
  await page.goto("/app?instrument=boulder-uas");
  await expect(page.getByRole("heading", { name: "UAS magnetic repeat survey" })).toBeVisible();
  await expect(page.getByRole("img", { name: "UTM flight lines colored by TMI" })).toBeVisible();
  await page.getByRole("combobox", { name: "Flight", exact: true }).selectOption("F40b");
  await page.getByRole("combobox", { name: "Original line", exact: true }).selectOption("L110");
  await expect(page.getByRole("status").filter({ hasText: "F40b" })).toHaveCount(0);
  await expect(page.locator("header.processing-status")).toContainText("F40b · L110");
  await expect(page.getByText("Matched repeat pairs", { exact: false })).toBeVisible();
  await expect(page.getByRole("link", { name: /Phelps, G./ })).toHaveAttribute("href", /data.usgs.gov/);
});

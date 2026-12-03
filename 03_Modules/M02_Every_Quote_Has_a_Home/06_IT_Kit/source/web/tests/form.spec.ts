// W05: the quote form works with a keyboard and a screen reader and meets WCAG 2.2 AA.
import AxeBuilder from "@axe-core/playwright";
import { expect, Page, test } from "@playwright/test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const MAIL = join(process.env.EQ_E2E_DATA as string, "mail");
const CUSTOMER = "john.doe@alpha-model.example";
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

function mails(prefix: string, recipient: string, since: number): string[] {
  let files: string[] = [];
  try {
    files = readdirSync(MAIL).filter((name: string) => name.startsWith(prefix));
  } catch {
    return [];
  }
  return files
    .map((name) => join(MAIL, name))
    .filter((path) => statSync(path).mtimeMs >= since)
    .map((path) => readFileSync(path, "utf8"))
    .filter((text) => text.includes(`To: ${recipient}`));
}

async function code(recipient: string, since: number): Promise<string> {
  let found: string[] = [];
  await expect.poll(() => (found = mails("CODE_", recipient, since)).length, { timeout: 10_000 }).toBeGreaterThan(0);
  return /verification code is (\d{6})/.exec(found[found.length - 1])?.[1] as string;
}

async function axe(page: Page, label: string): Promise<void> {
  const result = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(result.violations.map((item) => `${label}: ${item.id} · ${item.help}`)).toEqual([]);
}

async function focused(page: Page): Promise<string> {
  return page.evaluate(() => {
    let element = document.activeElement;
    while (element?.shadowRoot?.activeElement) element = element.shadowRoot.activeElement;
    if (!element) return "";
    return element.id || element.getAttribute("name") || element.textContent?.trim() || element.tagName;
  });
}

// Moves focus with Tab only, as a keyboard user would.
async function tabTo(page: Page, target: string, limit = 20): Promise<void> {
  for (let step = 0; step < limit; step += 1) {
    if ((await focused(page)) === target) return;
    await page.keyboard.press("Tab");
  }
  throw new Error(`Tab never reached ${target}; focus is on ${await focused(page)}`);
}

function watchCsp(page: Page): string[] {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error" && /Content Security Policy|Refused to/.test(message.text())) problems.push(message.text());
  });
  return problems;
}

const form = (page: Page) => page.locator("eq-quote-form");

test("a customer gets a firm quote and books it with the keyboard alone", async ({ page }) => {
  const csp = watchCsp(page);
  const since = Date.now() - 1000;
  await page.goto("/");
  await expect(form(page).getByRole("heading", { name: "Get a quote in seconds" })).toBeVisible();
  await axe(page, "door");

  await tabTo(page, "eq-door-customer");
  await tabTo(page, "Continue");
  await page.keyboard.press("Enter");
  await expect(form(page).getByRole("heading", { name: "Confirm your account" })).toBeFocused();
  await axe(page, "customer");

  await tabTo(page, "eq-customerCode");
  await page.keyboard.type("ALPHA-24017");
  await page.keyboard.press("Tab");
  await page.keyboard.type(CUSTOMER);
  await page.keyboard.press("Enter");
  await expect(form(page).getByRole("heading", { name: "Enter your code" })).toBeFocused();
  await axe(page, "verify");

  await tabTo(page, "eq-code");
  await page.keyboard.type(await code(CUSTOMER, since));
  await page.keyboard.press("Enter");
  await expect(form(page).getByRole("heading", { name: "Your shipment" })).toBeFocused();
  await expect(form(page).getByText("Step 4 of 4 · Alpha Model Industries (test)")).toBeVisible();
  await axe(page, "request");

  await tabTo(page, "eq-product");
  await page.keyboard.press("ArrowDown");
  await expect(form(page).getByLabel("Shipment")).toHaveValue("HAM-HOU-FCL-PORT");
  await tabTo(page, "eq-units");
  await page.keyboard.press("Control+A");
  await page.keyboard.type("2");
  await page.keyboard.press("Enter");

  const price = form(page).getByRole("heading", { name: "$4,370.00" });
  await expect(price).toBeFocused();
  await expect(form(page).getByText("Archived in the system of record and read back")).toBeVisible();
  await expect(page.locator("eq-quote-form").locator('[role="status"]')).toContainText("$4,370.00");
  await axe(page, "firm result");

  await tabTo(page, "eq-purchaseOrder");
  await page.keyboard.type("PO-7781");
  await page.keyboard.press("Enter");
  await expect(form(page).getByRole("heading", { name: /^Booking MODEL-CW-BKG-\d{6} is confirmed$/ })).toBeFocused();
  await axe(page, "booked");

  await expect.poll(() => mails("QUOTE_", CUSTOMER, since).length).toBe(1);
  const email = mails("QUOTE_", CUSTOMER, since)[0];
  expect(email).toContain("Content-Type: application/pdf");
  expect(email).toContain("USD 4,370.00");
  expect(csp).toEqual([]);
});

test("a guest gets the standard tariff, follows the alternative and is sent to onboarding", async ({ page }) => {
  const csp = watchCsp(page);
  const guest = "ana.planner@gamma-model.example";
  const since = Date.now() - 1000;
  await page.goto("/");
  await form(page).getByLabel("Continue as a guest").check();
  await form(page).getByRole("button", { name: "Continue" }).click();
  await form(page).getByLabel("Your name").fill("Ana Planner");
  await form(page).getByLabel("Company").fill("Gamma Model Projects");
  await form(page).getByLabel("Work email").fill(guest);
  await form(page).getByLabel(/Kinward Freight may use these details/).check();
  await axe(page, "guest");
  await form(page).getByRole("button", { name: "Send code" }).click();
  await form(page).getByLabel("Six-digit code").fill(await code(guest, since));
  await form(page).getByRole("button", { name: "Confirm" }).click();

  await form(page).getByLabel("Shipment").selectOption("HAM-HOU-FCL-DOOR");
  await form(page).getByLabel("Number of containers").fill("2");
  await form(page).getByRole("button", { name: "Get my quote" }).click();
  await expect(form(page).getByRole("heading", { name: "We cannot price this shipment online yet" })).toBeFocused();
  await expect(form(page).getByText("no approved destination delivery rate")).toBeVisible();
  await axe(page, "unavailable");

  await form(page).getByRole("button", { name: /Get a quote for FCL 40HC · port to port/ }).click();
  await expect(form(page).getByRole("heading", { name: "$4,470.00" })).toBeFocused();
  await expect(form(page).getByText("Firm quote · standard tariff")).toBeVisible();
  await form(page).getByRole("button", { name: "Request booking" }).click();
  await expect(form(page).getByRole("heading", { name: "Kinward Freight opens your customer account" })).toBeFocused();
  await axe(page, "onboarding");
  expect(csp).toEqual([]);
});

test("mistakes are named, linked to their fields and announced", async ({ page }) => {
  const since = Date.now() - 1000;
  await page.goto("/");
  await form(page).getByRole("button", { name: "Continue" }).click();
  await form(page).getByRole("button", { name: "Send code" }).click();
  const alert = form(page).getByRole("alert");
  await expect(alert).toHaveText("Please correct the 2 fields marked below.");
  const field = form(page).getByLabel("Customer code");
  await expect(field).toBeFocused();
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveAccessibleDescription(/Enter the customer code from your Kinward Freight documents/);
  await axe(page, "errors");

  await field.fill("ALPHA-24017");
  await form(page).getByLabel("Work email").fill(CUSTOMER);
  await form(page).getByRole("button", { name: "Send code" }).click();
  const right = await code(CUSTOMER, since);
  await form(page).getByLabel("Six-digit code").fill(right === "000000" ? "111111" : "000000");
  await form(page).getByRole("button", { name: "Confirm" }).click();
  await expect(form(page).getByRole("alert")).toHaveText("That code did not work. Check the email or request a new code.");
  await expect(form(page).getByRole("alert")).toBeFocused();
});

test("on a phone, the project budget fits the screen without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const guest = "pat.phone@delta-model.example";
  const since = Date.now() - 1000;
  await page.goto("/");
  await form(page).getByLabel("Continue as a guest").check();
  await form(page).getByRole("button", { name: "Continue" }).click();
  await form(page).getByLabel("Your name").fill("Pat Phone");
  await form(page).getByLabel("Company").fill("Delta Model Works");
  await form(page).getByLabel("Work email").fill(guest);
  await form(page).getByLabel(/Kinward Freight may use these details/).check();
  await form(page).getByRole("button", { name: "Send code" }).click();
  await form(page).getByLabel("Six-digit code").fill(await code(guest, since));
  await form(page).getByRole("button", { name: "Confirm" }).click();
  await form(page).getByLabel("Shipment").selectOption("RUHR-HOU-PROJECT");
  await expect(form(page).getByLabel("End of the delivery window (optional)")).toBeVisible();
  await form(page).getByLabel("Pickup date").fill("2027-04-15");
  await form(page).getByLabel("Number of modules").fill("2");
  await form(page).getByRole("button", { name: "Get my quote" }).click();
  await expect(form(page).getByRole("heading", { name: "$24,000.00 to $32,000.00" })).toBeFocused();
  await expect(form(page).getByText("Budget range · not a bookable price")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await axe(page, "budget on a phone");
});

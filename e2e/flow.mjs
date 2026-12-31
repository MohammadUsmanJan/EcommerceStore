// End-to-end browser check: guest purchase, account, admin fulfilment. Needs a seeded dev stack.
import { chromium } from "playwright";

const BASE = process.env.BASE_URL || "http://localhost:3000";
const SHOTS = process.env.SHOTS || "/tmp/e2e";
const ADMIN = [process.env.SEED_ADMIN_EMAIL || "admin@example.com", process.env.SEED_ADMIN_PASSWORD];
const problems = [];
const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined });
const step = (s) => console.log("✓", s);

async function session(width = 1366, height = 860) {
  const page = await (await browser.newContext({ viewport: { width, height } })).newPage();
  page.on("pageerror", (e) => problems.push(`${page.url()} pageerror ${e.message}`));
  page.on("console", (m) => m.type() === "error" && problems.push(`${page.url()} console ${m.text()}`));
  page.on("response", (r) => r.status() >= 500 && problems.push(`${r.status()} ${r.url()}`));
  page.on("dialog", (d) => d.accept("QA reason"));
  return page;
}

const shopper = await session();
await shopper.goto(BASE, { waitUntil: "networkidle" });
await shopper.screenshot({ path: `${SHOTS}/home.png` });
await shopper.goto(`${BASE}/shop?sort=price_asc`, { waitUntil: "networkidle" });
await shopper.screenshot({ path: `${SHOTS}/shop.png` });
step("home and catalogue");
await shopper.goto(`${BASE}/category/ghutras`, { waitUntil: "networkidle" });
await shopper.getByRole("button", { name: "Quick view" }).first().click({ force: true });
await shopper.getByRole("dialog").getByRole("button", { name: "Add to bag" }).click();
await shopper.getByRole("link", { name: "Bag (1)" }).waitFor();
step("quick view add to bag");
await shopper.goto(`${BASE}/products/jamawar-paisley-shawl`, { waitUntil: "networkidle" });
await shopper.getByPlaceholder("PIN code").fill("110001");
await shopper.getByRole("button", { name: "Check" }).click();
await shopper.getByText("Delivery between").waitFor();
await shopper.screenshot({ path: `${SHOTS}/product.png` });
await shopper.getByRole("button", { name: "Buy now" }).click();
await shopper.waitForURL("**/checkout");
step("product page, PIN check, buy now");
await shopper.getByLabel("Email for order updates").fill("guest@example.com");
for (const [label, value] of [["Full name", "Asha Rao"], ["Mobile number", "9876543210"], ["Address", "14 Weaver Lane"], ["City", "Delhi"], ["State", "Delhi"], ["PIN / postal code", "110001"]])
  await shopper.getByLabel(label, { exact: true }).fill(value);
await shopper.getByText("Estimated delivery").waitFor();
await shopper.screenshot({ path: `${SHOTS}/checkout.png`, fullPage: true });
await shopper.getByRole("button", { name: "Pay now" }).click();
await shopper.waitForURL("**/order/**");
await shopper.getByRole("button", { name: "Pay now" }).click();
await shopper.getByRole("button", { name: "Simulate failure" }).click();
await shopper.getByText("Payment did not go through").waitFor();
await shopper.getByRole("button", { name: "Simulate success" }).click();
await shopper.getByText("your order is confirmed").waitFor();
await shopper.screenshot({ path: `${SHOTS}/order.png`, fullPage: true });
const number = new URL(shopper.url()).pathname.split("/").pop();
step(`guest online order ${number}: failure, retry, success`);
await shopper.goto(`${BASE}/track`, { waitUntil: "networkidle" });
await shopper.getByLabel("Order number").fill(number);
await shopper.getByLabel("Email or mobile used on the order").fill("guest@example.com");
await shopper.getByRole("button", { name: "Track" }).click();
await shopper.waitForURL("**/order/**");
step("order tracking");

const member = await session(390, 844);
await member.goto(`${BASE}/register`, { waitUntil: "networkidle" });
await member.getByLabel("First name").fill("Meera");
await member.getByLabel("Email or mobile number").fill(`meera${Date.now()}@example.com`);
await member.getByLabel("Password").fill("Loom-thread-42");
await member.getByRole("button", { name: "Create account" }).click();
await member.getByRole("button", { name: "Do this later" }).click();
await member.waitForURL("**/account");
await member.goto(`${BASE}/products/noor-modal-stole`, { waitUntil: "networkidle" });
await member.getByRole("button", { name: "♡ Add to wishlist" }).click();
await member.getByRole("button", { name: "♥ In your wishlist" }).waitFor();
await member.getByRole("button", { name: "Add to bag" }).click();
await member.getByRole("link", { name: "Bag (1)" }).waitFor();
await member.screenshot({ path: `${SHOTS}/mobile-product.png` });
await member.goto(`${BASE}/cart`, { waitUntil: "networkidle" });
await member.getByPlaceholder("Coupon code").fill("WELCOME10");
await member.getByRole("button", { name: "Apply" }).click();
await member.getByText("Coupon discount").waitFor();
await member.screenshot({ path: `${SHOTS}/mobile-cart.png`, fullPage: true });
await member.goto(BASE, { waitUntil: "networkidle" });
const overflow = await member.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
if (overflow > 0) problems.push(`home overflows by ${overflow}px on mobile`);
await member.screenshot({ path: `${SHOTS}/mobile-home.png` });
step("mobile: register, wishlist, coupon");

const admin = await session();
await admin.goto(`${BASE}/login?next=/admin`, { waitUntil: "networkidle" });
await admin.getByLabel("Email or mobile number").fill(ADMIN[0]);
await admin.getByLabel("Password").fill(ADMIN[1]);
await admin.getByRole("button", { name: "Sign in" }).click();
await admin.getByRole("heading", { name: "Dashboard" }).waitFor();
await admin.getByText("Total revenue").waitFor();
await admin.screenshot({ path: `${SHOTS}/admin.png`, fullPage: true });
await admin.goto(`${BASE}/admin/orders/${number}`, { waitUntil: "networkidle" });
await admin.getByRole("button", { name: "Mark Packed" }).click();
await admin.getByLabel("Carrier").fill("Delhivery");
await admin.getByLabel("Tracking number").fill("QA123456");
await admin.getByRole("button", { name: "Save tracking" }).click();
try {
  await admin.getByRole("button", { name: "Mark Shipped" }).click();
  await admin.getByText("shipment In Transit").waitFor();
  await admin.getByRole("button", { name: "Mark Delivered" }).click();
  await admin.getByText("shipment Delivered").waitFor();
} catch (e) {
  await admin.screenshot({ path: `${SHOTS}/fail.png`, fullPage: true });
  console.log(problems.join("\n"), await admin.locator("main").innerText().catch(() => ""));
  throw e;
}
step("admin fulfilment");
for (const path of ["orders", "returns", "products", "catalogue", "inventory", "customers", "support", "marketing", "settings"]) {
  await admin.goto(`${BASE}/admin/${path}`, { waitUntil: "networkidle" });
  await admin.getByRole("heading", { level: 1 }).waitFor();
}
await admin.goto(`${BASE}/admin/products`, { waitUntil: "networkidle" });
await admin.getByRole("link", { name: "Noor Modal Stole" }).click();
await admin.getByRole("heading", { name: "Variants" }).waitFor();
await admin.getByRole("button", { name: "Save" }).first().click();
await admin.getByText("Saved").waitFor();
await admin.screenshot({ path: `${SHOTS}/admin-product.png` });
step("every admin screen, product save");

await shopper.reload({ waitUntil: "networkidle" });
await shopper.getByPlaceholder("Reason").fill("Colour differs");
await shopper.getByRole("button", { name: "Request return" }).click();
await shopper.getByText("Return: Requested").waitFor();
step("return request");

for (const path of ["about", "craftsmanship", "faq", "shipping-policy", "returns-policy", "privacy", "terms", "care", "contact", "collections/festive", "sitemap.xml", "robots.txt"]) {
  const r = await shopper.goto(`${BASE}/${path}`);
  if (r.status() !== 200) problems.push(`${path} ${r.status()}`);
}
step("content pages");
await browser.close();
console.log(problems.length ? `PROBLEMS:\n${problems.join("\n")}` : "No page, console or server errors.");
if (problems.length) process.exit(1);

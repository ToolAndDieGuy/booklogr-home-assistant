// Opens BookLogr the way Home Assistant's sidebar does, at computer and phone size. Run it after end_to_end.py.
//   node tests/page.js [folder for screenshots]
const assert = require("node:assert");
const { chromium } = require("playwright");

const HOME = "http://172.30.32.2/api/hassio_ingress/pretend-Token_1/";
const shots = process.argv[2];

(async () => {
  const browser = await chromium.launch({ args: ["--no-proxy-server"] });
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2 });
  // Covers and fonts come from the internet. Not here.
  await context.route((url) => url.hostname !== "172.30.32.2", (route) => route.abort());
  const page = await context.newPage();
  // BookLogr answers 404 when there are no export files yet.
  const lost = [];
  page.on("response", (answer) => answer.status() >= 400 && !answer.url().endsWith("/v1/files") && lost.push(`${answer.status()} ${answer.url()}`));
  page.on("pageerror", (error) => lost.push(String(error)));
  const shot = async (name) => shots && page.screenshot({ path: `${shots}/${name}.png` });
  // The other tabs are on the page too, out of sight.
  const cards = page.locator("a:visible > h5");
  const count = async (n) => {
    for (let tries = 0; tries < 50 && (await cards.count()) !== n; tries++) await page.waitForTimeout(200);
    assert.equal(await cards.count(), n);
  };

  await page.goto(HOME);
  await page.waitForURL(`${HOME}library`);
  await count(25);
  assert.match(await page.locator("footer").innerText(), /BookLogr by Andreas Backström and contributors\. Modified, unofficial version/);
  await page.locator("footer").scrollIntoViewIfNeeded();
  await shot("credit");
  await page.evaluate(() => scrollTo(0, 0));
  await shot("library");

  const find = page.getByLabel("Find in your books");
  await find.fill("herbert living");
  await count(1);
  assert.match(await cards.first().innerText(), /Dune/);
  await page.locator("[data-testid=flowbite-badge]:visible", { hasText: "Living room, top" }).waitFor();
  await find.fill("");
  await count(25);
  await page.getByLabel("Shelf", { exact: true }).selectOption({ label: "Living room, top" });
  await count(4);
  await shot("one-shelf");
  await page.getByLabel("Shelf", { exact: true }).selectOption({ label: "No shelf yet" });
  await count(1);

  await cards.first().click();
  await page.getByRole("heading", { name: "The Odyssey" }).waitFor();
  assert.ok(page.url().startsWith(`${HOME}books/`));
  await shot("one-book");
  await page.reload();
  await page.getByRole("heading", { name: "The Odyssey" }).waitFor();

  await page.goto(`${HOME}settings`);
  await page.getByText("Fields", { exact: true }).first().click();
  await page.getByText("Shelf", { exact: true }).waitFor();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${HOME}library`);
  await count(25);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "wider than a phone");
  await shot("phone");

  await browser.close();
  assert.deepEqual(lost, []);
  console.log("The page works in the sidebar, at computer and phone size");
})().catch((error) => { console.error(error); process.exit(1); });

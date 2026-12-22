import assert from "node:assert/strict";
import { chromium } from "playwright-core";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    for (const name of ["overview", "products", "forecast", "inventory", "suppliers"]) {
      await page.goto("http://127.0.0.1:8000/#" + name);
      await page.locator('nav a[aria-current="page"][href="#' + name + '"]').waitFor();
      await page.locator('#view[aria-busy="false"] section').first().waitFor();
      assert.match(await page.locator("#source").innerText(), /Synthetic demo/i);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        name + " exceeds the " + width + "px viewport");
      assert.deepEqual(errors, []);
      await page.screenshot({path: 'screens/' + name + '-' + width + '.png', fullPage: true});
      console.log(name, width, "OK");
    }
    await page.close();
  }
} finally {
  await browser.close();
}

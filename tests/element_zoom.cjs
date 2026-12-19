const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME });
  try {
    const p = await b.newPage({ viewport: { width: 1360, height: 860 } });
    p.setDefaultTimeout(14000);
    p.on("pageerror", console.error);
    await p.goto("http://localhost:8731");
    await p.locator(".row").filter({ hasText: "detail_faze" }).first().click();
    await p
      .locator(".viewCard")
      .filter({ hasText: "GROUND FLOOR PLAN" })
      .click();
    await p.locator(".candidate").first().waitFor();
    const svg = p.locator(".planCrop > svg");
    const box = () =>
      svg.evaluate((el) => {
        let { x, y, width, height } = el.viewBox.baseVal;
        return { x, y, width, height };
      });
    const rect = await svg.boundingBox();
    const x = Math.round(rect.x + rect.width * 0.55),
      y = Math.round(rect.y + rect.height * 0.37);
    const cadPoint = () =>
      svg.evaluate(
        (el, [x, y]) => {
          const v = new DOMPoint(x, y).matrixTransform(
            el.getScreenCTM().inverse(),
          );
          return [v.x, v.y];
        },
        [x, y],
      );
    const home = await box(),
      anchor = await cadPoint();
    await p.mouse.move(x, y);
    await p.mouse.wheel(0, -420);
    await p.waitForFunction(
      (w) => document.querySelector(".planCrop svg").viewBox.baseVal.width < w,
      home.width,
    );
    const after = await cadPoint();
    assert(Math.hypot(after[0] - anchor[0], after[1] - anchor[1]) < 0.01);
    const beforePan = await box();
    const selected = await p.locator(".objectName").innerText();
    await p.mouse.down();
    await p.mouse.move(x + 65, y + 44, { steps: 6 });
    await p.mouse.up();
    const pan = await box();
    assert(pan.x < beforePan.x && pan.y < beforePan.y);
    assert.equal(await p.locator(".objectName").innerText(), selected);
    await p
      .locator(".planTools")
      .getByRole("button", { name: "نمای کامل", exact: true })
      .click();
    assert.deepEqual(await box(), home);
    await p
      .locator(".planTools")
      .getByRole("button", { name: "بزرگ‌نمایی", exact: true })
      .click();
    assert((await box()).width < home.width);
    await svg.press("Home");
    assert.deepEqual(await box(), home);
    await p.mouse.dblclick(x, y);
    assert((await box()).width < home.width);
    await p.locator(".inspect select").selectOption("door");
    await p.getByText("نمای نزدیک", { exact: true }).click();
    const door = await box();
    assert(door.height < home.height / 3);
    await p.locator(".objectList button").last().click();
    assert.notDeepEqual(await box(), door);
    console.log(
      "Desktop wheel anchor, pan, selection, buttons, keyboard, double click and close-up passed",
    );
    await p.setViewportSize({ width: 390, height: 840 });
    await p
      .locator(".planTools")
      .getByRole("button", { name: "نمای کامل", exact: true })
      .click();
    await svg.scrollIntoViewIfNeeded();
    await p.waitForFunction(
      () =>
        document.querySelector(".planCrop svg").getBoundingClientRect()
          .height >= 300,
    );
    await p.evaluate(
      () =>
        new Promise((r) =>
          requestAnimationFrame(() => requestAnimationFrame(r)),
        ),
    );
    const mobile = await box();
    const m = await svg.boundingBox();
    const cx = Math.floor(m.x + m.width / 2),
      cy = Math.floor(m.y + m.height / 2);
    const cdp = await p.context().newCDPSession(p);
    await cdp.send("Emulation.setTouchEmulationEnabled", {
      enabled: true,
      maxTouchPoints: 5,
    });
    const pinch = async (type, r) =>
      cdp.send("Input.dispatchTouchEvent", {
        type,
        touchPoints: r
          ? [
              { x: cx - r, y: cy, id: 1 },
              { x: cx + r, y: cy, id: 2 },
            ]
          : [],
      });
    await pinch("touchStart", 35);
    await pinch("touchMove", 65);
    await pinch("touchMove", 105);
    await pinch("touchEnd");
    await p.waitForFunction(
      (w) =>
        document.querySelector(".planCrop svg").viewBox.baseVal.width < w / 2,
      mobile.width,
    );
    assert(
      await p
        .locator(".reviewGrid")
        .evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
    console.log("Touch pinch and mobile layout passed");
  } finally {
    await b.close();
  }
})();

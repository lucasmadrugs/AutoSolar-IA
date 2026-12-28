import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));

test("prancha interativa · seleção, movimento, preferência e tela cheia nativa ou expandida", async () => {
  const { outputFiles } = await build({
    stdin: {
      contents: `
        import {createRoot} from "react-dom/client";
        import {DiagramViewport} from "./src/components/cad/DiagramViewport";
        const zones = [{zone_id:"gerador", label:"Gerador", state:"ativo", z_index:1,
          bbox:{x:.4,y:.4,w:.2,h:.2}}];
        createRoot(document.getElementById("root")).render(
          <DiagramViewport svg='<svg xmlns="http://www.w3.org/2000/svg"/>' ratio={1.4}
            zones={zones} alt="Prancha" />
        );
      `,
      loader: "tsx",
      resolveDir: root,
    },
    define: { "process.env": "{}", "process.env.NODE_ENV": '"production"' },
    jsx: "automatic",
    bundle: true,
    write: false,
    tsconfig: root + "tsconfig.json",
  });
  const css = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app",
    onDependency: () => {},
  });
  const tokens = readFileSync(root + "src/components/cad/DiagramViewport.tsx", "utf8").split(/[\s'"`]+/);
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 750 }, hasTouch: true });
    page.setDefaultTimeout(6000);
    await page.route("**/*", (route) =>
      route.fulfill({ contentType: "text/html", body: '<div id="root" style="height:580px"></div>' }),
    );
    const mount = async () => {
      await page.goto("http://localhost/");
      await page.addStyleTag({ content: css.build(tokens) });
      await page.addScriptTag({ content: outputFiles[0].text });
      await page.locator("[data-zone]").waitFor();
    };
    await mount();
    const button = (name) => page.getByRole("button", { name, exact: true });
    const pref = page.getByLabel("Zoom automático");
    const zone = button("Gerador");
    const pct = page.getByTitle("Voltar a 100%");
    const zoom = async () => parseInt(await pct.innerText());
    const duration = () => zone.evaluate((el) => getComputedStyle(el.parentElement).transitionDuration);
    assert.ok(await pref.isChecked());
    assert.notEqual(await duration(), "0s");
    await zone.tap();
    assert.equal(await zone.getAttribute("aria-pressed"), "true");
    assert.ok((await zoom()) > 100);
    await zone.tap();
    assert.equal(await zoom(), 100);
    await page.emulateMedia({ reducedMotion: "reduce" });
    assert.equal(await duration(), "0s");
    await pref.uncheck();
    await mount();
    assert.equal(await pref.isChecked(), false);
    await zone.click();
    assert.equal(await zoom(), 100);
    assert.equal(await zone.getAttribute("aria-pressed"), "true");
    await pref.check();
    await button("Tela cheia").click();
    await button("Sair da tela cheia").waitFor();
    assert.ok(await page.evaluate(() => !!document.fullscreenElement));
    await zone.click();
    assert.ok((await zoom()) > 100);
    await page.keyboard.press("Escape");
    await button("Tela cheia").waitFor();
    assert.equal(await zoom(), 100);
    await button("Tela cheia").click();
    await button("Sair da tela cheia").click();
    await button("Tela cheia").waitFor();
    await page.evaluate(() => {
      Element.prototype.requestFullscreen = undefined;
    });
    await button("Tela cheia").click();
    await button("Sair do modo expandido").waitFor();
    await page.keyboard.press("+");
    assert.equal(await zoom(), 125);
    await pct.tap();
    assert.equal(await zoom(), 100);
    await page.keyboard.press("Escape");
    await button("Tela cheia").waitFor();
  } finally {
    await browser.close();
  }
});

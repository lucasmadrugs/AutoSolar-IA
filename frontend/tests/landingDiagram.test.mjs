import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));

test("prancha da landing mantém módulos, leitura e ampliação nos dois temas", async () => {
  const { outputFiles } = await build({
    stdin: {
      resolveDir: root,
      loader: "tsx",
      contents: `
        import { createRoot } from "react-dom/client";
        import { ProjectDemo } from "./src/components/landing/ProjectDemo";
        import { ProjectPreview } from "./src/components/landing/ProjectPreview";
        import s from "./src/components/landing/landing.module.css";
        createRoot(document.querySelector("main")).render(
          <div className={s.landing}><ProjectDemo hasSession={false}><ProjectPreview /></ProjectDemo></div>
        );`,
    },
    jsx: "automatic",
    bundle: true,
    write: false,
    outdir: "out",
    define: { "process.env.NODE_ENV": '"production"' },
  });
  const styles = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app", onDependency() {},
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ reducedMotion: "reduce" });
    await page.setContent('<html lang="pt-BR"><title>Prévia</title><main></main></html>');
    await page.addStyleTag({ content: styles.build([]) + outputFiles.find(f => f.path.endsWith(".css")).text });
    await page.addScriptTag({ content: outputFiles.find(f => f.path.endsWith(".js")).text });
    await page.addScriptTag({ path: root + "node_modules/axe-core/axe.min.js" });
    const figure = page.locator("figure");
    const paper = figure.locator("[data-document-paper]");
    const open = figure.getByRole("button", { name: "Ver diagrama unifilar" });
    for (const theme of ["light", "dark"]) {
      await page.evaluate((mode) => {
        document.documentElement.dataset.theme = mode;
        document.documentElement.dataset.landingTheme = mode;
      }, theme);
      for (const width of [320, 680]) {
        await page.setViewportSize({ width, height: 900 });
        await paper.getByRole("img", { name: /Prévia ilustrativa.*17 módulos.*10,54 kWp/ }).waitFor();
        assert.equal(await paper.locator('use[href="#projeto-module"]').count(), 17);
        assert.equal(await paper.evaluate(el => getComputedStyle(el).backgroundColor), "rgb(255, 253, 249)");
        assert.ok(await paper.evaluate(el => el.scrollWidth <= el.clientWidth));
        const violations = await figure.evaluate(async el => (await window.axe.run(el)).violations.map(v => v.id));
        assert.deepEqual(violations, [], theme + " / " + width);
        await open.press("Enter");
        const dialog = page.getByRole("dialog");
        const sheet = dialog.locator("#prancha-demo");
        assert.ok(await sheet.evaluate(el => el.scrollWidth <= el.clientWidth));
        await dialog.getByRole("button", { name: "Ampliar prancha" }).press("Enter");
        await dialog.getByRole("button", { name: "Ajustar à tela" }).waitFor();
        assert.ok(await sheet.evaluate(el => el.scrollWidth > el.clientWidth && el.tabIndex === 0));
        await page.keyboard.press("Escape");
        await dialog.waitFor({ state: "hidden" });
        assert.ok(await open.evaluate(el => el === document.activeElement));
      }
    }
  } finally {
    await browser.close();
  }
});

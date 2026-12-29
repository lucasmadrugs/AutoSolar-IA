import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import { compile } from "@tailwindcss/node";

const root = fileURLToPath(new URL("../", import.meta.url));
const label = "Confirmo a conferência do portal e os nomes originais dos documentos necessários ao protocolo";
const item = {
  id: "portal",
  code: "ESS_PORTAL",
  title: "Portal WSGPE",
  text: "Conferi o portal.",
  choices: { confirmar: label },
  confirmed: false,
};
const report = {
  fingerprint: "a".repeat(64),
  sources: { norm: "NDU 013", vigencia: "Vigência pendente" },
  allocation_errors: ["A soma dos percentuais supera 100%."],
  notices: [],
  notice: "Somente estudo",
  items: [item],
};

test("ESS em 320 px · teclado, envio, conflito, recarga, foco, cancelamento e toque", async () => {
  const { outputFiles } = await build({
    stdin: {
      contents: `
      import {createRoot} from "react-dom/client";
      import {useState} from "react";
      import {EssReview} from "./src/components/guided-flow/EssReview";
      function Host(){
        const [state,set] = useState(window.initial);
        return <EssReview projectId="fixture" report={state} deadlines={[]} onFlowUpdated={f=>set(f.ess_review)}/>;
      }
      createRoot(document.getElementById("root")).render(<Host/>)
    `,
      loader: "tsx",
      resolveDir: root,
    },
    define: { "process.env.NEXT_PUBLIC_API_URL": '""', "process.env.NODE_ENV": '"production"' },
    jsx: "automatic",
    bundle: true,
    write: false,
    tsconfig: root + "tsconfig.json",
  });
  const css = await compile(readFileSync(root + "src/app/globals.css", "utf8"), {
    base: root + "src/app",
    onDependency: () => {},
  });
  const tokens = ["guided-flow/EssReview", "ui/button", "ui/card"].flatMap((name) =>
    readFileSync(root + "src/components/" + name + ".tsx", "utf8").split(/[\s'"`]+/),
  );
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ viewport: { width: 320, height: 640 }, hasTouch: true });
    page.setDefaultTimeout(10000);
    page.on("dialog", (d) => d.accept());
    let attempts = 0;
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    await page.route("**/*", async (route) => {
      if (route.request().resourceType() === "document")
        return route.fulfill({
          contentType: "text/html",
          body: '<meta name="viewport" content="width=device-width"><div id="root"></div>',
        });
      if (route.request().method() === "GET")
        return route.fulfill({ json: { ess_review: { ...report, fingerprint: "b".repeat(64) } } });
      attempts++;
      if (attempts === 1) {
        await gate;
        return route.fulfill({ status: 409, json: { detail: "Atualize" } });
      }
      assert.equal(route.request().postDataJSON().fingerprint, "b".repeat(64));
      return route.fulfill({
        json: {
          ess_review: {
            ...report,
            fingerprint: "b".repeat(64),
            items: [
              {
                ...item,
                confirmed: true,
                choice: "confirmar",
                by: "id-sintetico",
                actor_name: "Conta de teste",
                reference: "REF-TESTE",
                at: "2026-12-26T00:00:00Z",
              },
            ],
          },
        },
      });
    });
    await page.goto("http://localhost/fixture");
    await page.evaluate((initial) => {
      window.initial = initial;
    }, report);
    await page.addStyleTag({ content: css.build(tokens) });
    await page.addScriptTag({ content: outputFiles[0].text });
    const button = (name) => page.getByRole("button", { name });
    const confirm = button(label);
    await confirm.waitFor();
    assert.equal(await page.getByRole("alert").filter({ hasText: "supera 100%" }).count(), 1);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320);
    assert.ok((await confirm.boundingBox()).height >= 44);
    await confirm.focus();
    await page.keyboard.press("Enter");
    await page.waitForSelector("button:disabled");
    assert.ok(await confirm.isDisabled());
    // O primeiro quadro com a ação de recuperação já deve permitir Enter.
    await page.evaluate(() => {
      const observer = new MutationObserver(() => {
        const reload = document.querySelector("[data-reload]:enabled");
        if (!reload) return;
        window.reloadFocusedOnMount = document.activeElement === reload;
        observer.disconnect();
      });
      observer.observe(document.querySelector('[data-ess="portal"]'), {
        childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"],
      });
    });
    release();
    const reload = button("Recarregar revisão");
    await reload.waitFor();
    assert.equal(await page.evaluate(() => window.reloadFocusedOnMount), true, "Foco ao exibir a ação do 409");
    await page.waitForSelector("[data-reload]:focus");
    await page.keyboard.press("Enter");
    await page.waitForSelector("button:enabled");
    await page.waitForSelector('[data-ess="portal"] h3:focus');
    await confirm.tap();
    await button("Rever declaração").waitFor();
    await page.waitForSelector('[data-ess="portal"] h3:focus');
    assert.match(await page.locator("body").innerText(), /Conta de teste/);
    assert.match(await page.locator("body").innerText(), /REF-TESTE/);
    assert.match(await page.evaluate(() => document.activeElement.textContent), /Portal WSGPE/);
    await button("Rever declaração").tap();
    await button("Cancelar").tap();
    assert.ok(await button("Rever declaração").isVisible());
    assert.equal(attempts, 2);
  } finally {
    await browser.close();
  }
});

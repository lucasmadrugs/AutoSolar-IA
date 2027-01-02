import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));

test("revisão interna · comentário como texto, confirmação da versão salva e conflito no autosave", async () => {
  const { outputFiles } = await build({
    stdin: {
      contents: `
        import { createRoot } from "react-dom/client";
        import { ProjectReview } from "./src/components/ProjectReview";
        const coordinator = {
          projectId: "p1", versao: 3, getVersao: () => window.version ?? 3,
          flushAll: async () => true, enqueueWrite: task => task(), isBlockedByConflictOrTab: () => false,
        };
        createRoot(document.querySelector("main")).render(<ProjectReview code="FV-1" coordinator={coordinator} />);
      `,
      loader: "tsx", resolveDir: root,
    },
    bundle: true, write: false, jsx: "automatic", tsconfig: root + "tsconfig.json",
    define: { "process.env.NEXT_PUBLIC_API_URL": '""' },
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage({ reducedMotion: "reduce", viewport: { width: 375, height: 740 } });
    page.setDefaultTimeout(10000);
    const requests = [];
    const events = [];
    const base = "/api/v1/projects/p1/review";
    await page.route("**/*", async route => {
      const request = route.request();
      const { pathname, hostname } = new URL(request.url());
      assert.equal(hostname, "localhost");
      if (pathname === "/") return route.fulfill({ contentType: "text/html", body: "<main></main>" });
      if (request.method() === "POST") {
        const data = request.postDataJSON();
        requests.push([pathname, data]);
        events.unshift({
          ...data, id: String(requests.length), author: "Equipe", created_at: "2026-10-12T14:30:00Z",
          kind: pathname.endsWith("approval") ? "approval" : "comment",
        });
        return route.fulfill({ status: 204 });
      }
      assert.equal(pathname, base);
      return route.fulfill({ json: {
        version: 3, events, latest_approval: events.find(e => e.kind === "approval") ?? null, next_cursor: null,
      } });
    });
    await page.goto("http://localhost/");
    await page.addScriptTag({ content: outputFiles[0].text });
    const button = name => page.getByRole("button", { name, exact: true });
    const open = button("Revisão interna");
    await open.focus();
    await page.keyboard.press("Enter");
    const body = "<img src=x> Conferir cabos";
    await page.getByLabel("Comentário interno").fill(" " + body);
    await button("Comentar").click();
    await page.getByText(body, { exact: true }).waitFor();
    assert.equal(await page.locator("img").count(), 0);
    assert.deepEqual(requests, [[base + "/comments", { version: 3, body }]]);
    await button("Aprovar versão 3").click();
    await button("Cancelar").click();
    await button("Aprovar versão 3").click();
    await page.evaluate(() => { window.version = 4; });
    await button("Confirmar aprovação").click();
    await page.getByText(/versão mudou/).waitFor();
    assert.equal(requests.length, 1);
    await page.evaluate(() => { window.version = 3; });
    await button("Aprovar versão 3").click();
    await button("Confirmar aprovação").click();
    await page.getByRole("heading", { name: /Versão 3 · Aprovada internamente/ }).waitFor();
    assert.deepEqual(requests[1], [base + "/approval", { version: 3 }]);
    await page.keyboard.press("Escape");
    await page.getByRole("dialog").waitFor({ state: "hidden" });
    assert.equal(await open.evaluate(node => document.activeElement === node), true);
  } finally {
    await browser.close();
  }
});

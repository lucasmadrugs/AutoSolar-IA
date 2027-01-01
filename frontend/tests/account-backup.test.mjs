import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));

test("backup baixa os dois formatos, confirma a restauração e protege contas compartilhadas", async () => {
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx",
      resolveDir: root,
      contents: `
        import {createRoot} from "react-dom/client";
        import {BackupData} from "./src/app/perfil/BackupData";
        createRoot(document.getElementById("root")).render(<BackupData userId="pessoa" />);
      `,
    },
    bundle: true,
    write: false,
    jsx: "automatic",
    tsconfig: root + "tsconfig.json",
    define: { "process.env.NODE_ENV": '"production"', "process.env.NEXT_PUBLIC_API_URL": '""' },
  });
  const browser = await chromium.launch({
    executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
  });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(6000);
    let restored = 0;
    let shared = false;
    let fail = true;
    await page.route("**/*", (route) => {
      const req = route.request();
      if (req.resourceType() === "document")
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      if (req.url().endsWith("/profile/backup")) {
        if (fail) return route.fulfill({ status: 503 });
        return route.fulfill({ json: shared ? { usuario_id: "pessoa", completo: false } : {
          usuario_id: "pessoa", completo: true, projetos: 7 + restored, clientes: 3, ucs: 4, equipamentos: 12,
        } });
      }
      assert.equal(req.method(), "POST");
      if (req.url().endsWith("/restore")) {
        assert.equal(req.headers()["x-declaracao"], "dados-cliente-v1");
        assert.ok(req.postData().includes("RESTAURAR DADOS"));
        assert.ok(req.postData().includes('filename="copia.json"'));
        restored++;
        return route.fulfill({ json: { campos: 0, projetos: 1, itens: 0, ignorados: 2 } });
      }
      assert.equal(req.postDataJSON().usuario_id, "pessoa");
      assert.ok(req.postDataJSON().current_password);
      if (req.url().endsWith("/export/json")) return route.fulfill({ json: {} });
      assert.ok(req.url().endsWith("/export/csv"));
      return route.fulfill({ contentType: "text/csv; charset=utf-8", body: "dados" });
    });
    const mount = async () => {
      await page.goto("https://local.test/perfil");
      await page.addScriptTag({ content: outputFiles[0].text });
    };
    await mount();
    await page.getByRole("alert").waitFor();
    fail = false;
    await page.getByText("Tentar novamente").click();
    const pwd = page.getByLabel("Senha atual para exportar");
    await pwd.waitFor();
    assert.deepEqual(await page.locator("dd").allTextContents(), ["7", "3", "4", "12"]);
    for (const format of ["JSON", "CSV"]) {
      await pwd.fill("sintetica");
      const download = page.waitForEvent("download");
      await page.getByText("Baixar " + format).click();
      assert.equal((await download).suggestedFilename(), "autosolar-dados." + format.toLowerCase());
      assert.equal(await pwd.inputValue(), "");
    }
    const submit = page.getByText("Confirmar restauração");
    await page.locator("input[type=file]").setInputFiles({
      name: "copia.json", mimeType: "application/json", buffer: Buffer.from("{}"),
    });
    await page.getByLabel("Senha atual para restaurar").fill("sintetica");
    await page.getByLabel("Digite RESTAURAR DADOS").fill("RESTAURAR DADOS");
    assert.ok(await submit.isDisabled());
    await page.getByRole("checkbox").check();
    await page.getByLabel("Digite RESTAURAR DADOS").fill("OK");
    assert.ok(await submit.isDisabled());
    await page.getByLabel("Digite RESTAURAR DADOS").fill("RESTAURAR DADOS");
    await submit.click();
    await page.getByText(/Projetos recriados: 1/).waitFor();
    await page.getByText("8", { exact: true }).waitFor();
    assert.equal(restored, 1);
    shared = true;
    await mount();
    await page.getByText(/proteger os dados de terceiros/).waitFor();
    assert.equal(await submit.count(), 0);
    assert.equal(await page.locator("dd").count(), 0);
  } finally {
    await browser.close();
  }
});

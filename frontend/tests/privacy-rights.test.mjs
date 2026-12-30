import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));

test("direitos exigem nova senha e a frase do alcance exibido, sem reenvio automático", async () => {
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx",
      resolveDir: root,
      contents: `
        import {createRoot} from "react-dom/client";
        import {PrivacyRights} from "./src/app/perfil/PrivacyRights";
        createRoot(document.getElementById("root")).render(<PrivacyRights userId="pessoa" />);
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
    const requests = [];
    let scope = "company";
    await page.route("**/*", (route) => {
      const req = route.request();
      if (req.resourceType() === "document")
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      if (req.url().endsWith("/auth/rights"))
        return route.fulfill({ json: { usuario_id: "pessoa", scope } });
      assert.ok(!req.url().includes("senha-teste"));
      requests.push([req.method(), req.url(), req.postDataJSON()]);
      if (req.url().endsWith("/export"))
        return route.fulfill({ contentType: "application/zip", body: "zip" });
      return route.fulfill({ status: 401, json: { detail: "Sessão encerrada." } });
    });
    for (const phrase of ["EXCLUIR CONTA E PROJETOS", "EXCLUIR MINHA CONTA"]) {
      await page.goto("https://local.test/perfil");
      await page.addScriptTag({ content: outputFiles[0].text });
      const password = page.getByLabel("Senha atual", { exact: true });
      await password.waitFor();
      await password.fill("senha-teste");
      const [file] = await Promise.all([
        page.waitForEvent("download"), page.getByRole("button", { name: "Baixar meus dados" }).click(),
      ]);
      assert.equal(file.suggestedFilename(), "meus-dados.zip");
      assert.deepEqual(requests.at(-1)[2], { usuario_id: "pessoa", current_password: "senha-teste" });
      assert.equal(await password.inputValue(), "");
      await page.getByText("Excluir minha conta", { exact: true }).click();
      await page.getByText(phrase, { exact: true }).waitFor();
      await page.getByLabel("Senha para exclusão").fill("senha-teste");
      const confirm = page.getByLabel("Frase de confirmação");
      const button = page.getByRole("button", { name: "Confirmar exclusão" });
      await confirm.fill("EXCLUIR");
      assert.ok(await button.isDisabled());
      await confirm.fill(phrase);
      await button.click();
      await page.getByRole("alert").waitFor();
      assert.deepEqual(requests.at(-1), [
        "POST", "https://local.test/api/v1/auth/rights/delete",
        { usuario_id: "pessoa", current_password: "senha-teste", confirmation: phrase },
      ]);
      scope = "personal";
    }
    assert.equal(requests.length, 4);
  } finally {
    await browser.close();
  }
});

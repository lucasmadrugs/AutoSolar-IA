import { createHash } from "node:crypto";
import { test } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { existsSync, readFileSync } from "node:fs";
import { createJiti } from "jiti";
import { build } from "esbuild";
import { chromium } from "playwright-core";

const root = fileURLToPath(new URL("../", import.meta.url));
const load = createJiti(import.meta.url);
test("landing leva à lista e delimita a oferta do beta", () => {
  const { acesso, landingConfig } = load("../src/components/landing/landingConfig.ts");
  assert.equal(landingConfig.razaoSocial, "Eucas Inova Simples I.s.");
  assert.equal(landingConfig.termoBeta, "/termo-de-beta");
  assert.ok(existsSync(root + "src/app" + landingConfig.termoBeta + "/page.tsx"));
  assert.deepEqual(acesso, { href: "/lista-de-espera", label: "Solicitar convite" });
  assert.match(landingConfig.ofertaInicial, /grátis somente em PDF com identidade travada/);
  assert.match(landingConfig.ofertaInicial, /projetos pagos ou com concessão.*Excel do memorial.*editáveis/);
  const faq = readFileSync(new URL("../src/components/landing/Faq.tsx", import.meta.url), "utf8");
  assert.match(faq, /anexos E, F, G\.1 e G\.2 da CPFL ficam fora do pacote grátis/);
  assert.match(
    landingConfig.ofertaInicial,
    /por convite.*PDF com identidade travada.*DXF editável nos projetos pagos.*concessionária/,
  );
});

test("cadastro lê o fragmento, limpa a URL e exige captcha e convite antes do envio", async () => {
  const { outputFiles } = await build({
    stdin: {
      loader: "tsx",
      resolveDir: root,
      contents: `
      import {createRoot} from "react-dom/client";
      import Signup from "./src/app/cadastro/page";
      import Waitlist from "./src/app/lista-de-espera/page";
      import Login from "./src/app/login/page";
      import {PasswordRecovery} from "./src/components/auth/PasswordRecovery";
      import {PendingDocuments} from "./src/legal/Confirmations";
      import {useState} from "react";
      function Existing() {
        const [done, setDone] = useState(false);
        return <><a href="#projetos">Consultar projetos</a>
          {done ? <p>Confirmado</p> : <PendingDocuments
            user={{usuario_id:"pessoa", email:"pessoa@example.org", pending_legal:["beta"]}}
            onConfirmed={() => setDone(true)} />}</>;
      }
      const pages = {"/existing": <Existing/>, "/login": <Login/>, "/cadastro": <Signup/>, "/lista-de-espera": <Waitlist/>,
        "/esqueci-minha-senha": <PasswordRecovery reset={false}/>, "/redefinir-senha": <PasswordRecovery reset/>};
      createRoot(document.getElementById("root")).render(pages[location.pathname]);
    `,
    },
    plugins: [
      {
        name: "shell",
        setup(b) {
          b.onResolve(
            {
              filter:
                /^(next\/(link|navigation|script|image)|@\/components\/auth\/AuthProvider)$/,
            },
            (a) => ({ path: a.path, namespace: "shell" }),
          );
          b.onLoad({ filter: /.*/, namespace: "shell" }, ({ path }) => ({
            resolveDir: root,
            loader: "tsx",
            contents:
              path === "next/script"
                ? 'import {useEffect} from "react";export default function Script({onReady}){useEffect(onReady,[]);return null}'
                : `export default function Link({children,href}){return <a href={href}>{children}</a>};
          export const useRouter=()=>({replace(){}}),useAuth=()=>({setUser(){}})`,
          }));
        },
      },
    ],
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
    let body, registration, renewal;
    await page.route("**/*", (route) => {
      const req = route.request();
      if (req.resourceType() === "image") return route.abort();
      if (req.resourceType() === "document")
        return route.fulfill({ contentType: "text/html", body: '<div id="root"></div>' });
      assert.ok(!req.url().includes("codigo-ficticio"));
      if (req.url().endsWith("/auth/beta"))
        return route.fulfill({ json: { closed: true, provider: "turnstile", siteKey: "public" } });
      if (req.url().endsWith("/auth/register")) {
        assert.equal(req.headers()["x-declaracao"], "documentos-versionados");
        registration = req.postDataJSON();
        return route.fulfill({ status: 201, json: { user: {} } });
      }
      if (req.url().endsWith("/auth/legal-acceptances")) {
        assert.equal(req.headers()["x-declaracao"], "documentos-versionados");
        renewal = req.postDataJSON();
        return route.fulfill({ json: { accepted: true } });
      }
      assert.ok(req.url().endsWith("/auth/waitlist"));
      body = req.postDataJSON();
      return route.fulfill({ status: 202, json: { accepted: true } });
    });
    async function open(path) {
      await page.goto("https://beta.invalid/" + path);
      await page.evaluate(() => {
        window.turnstile = {
          render: (_, config) => {
            window.verify = config.callback;
            return "id";
          },
          remove() {},
        };
      });
      await page.addScriptTag({ content: outputFiles[0].text });
      if (!path.includes("senha") && path !== "existing") await page.waitForFunction(() => window.verify);
      await page.locator("form").waitFor();
    }
    await open("cadastro#convite=codigo-ficticio");
    assert.equal(await page.locator("#reg-invite").inputValue(), "codigo-ficticio");
    assert.equal(page.url(), "https://beta.invalid/cadastro");
    assert.ok(await page.locator("#btn-submit-register").isDisabled());
    await page.evaluate(() => window.verify("teste"));
    for (const [id, value] of Object.entries({
      empresa: "Empresa",
      nome: "Contato",
      cnpj: "11222333000181",
      email: "beta@example.org",
      password: "SenhaTeste2026!",
    })) {
      await page.locator("#reg-" + id).fill(value);
    }
    assert.equal(await page.locator("[name=marketing]").isChecked(), false);
    for (const [name, href] of Object.entries({
      privacy: "/politica-de-dados", terms: "/termos-de-uso", beta: "/termo-de-beta",
    })) {
      assert.equal(await page.locator(`form a[href="${href}"]`).count(), 1);
      const input = page.locator(`[name=${name}]`);
      assert.equal(await input.isChecked(), false);
      await page.locator("#btn-submit-register").click();
      assert.equal(registration, undefined);
      await input.check();
    }
    await Promise.all([
      page.waitForResponse("**/auth/register"),
      page.locator("#btn-submit-register").click(),
    ]);
    const docs = JSON.parse(readFileSync(root + "src/legal/documents.json", "utf8"));
    assert.equal(registration.marketing_email, false);
    assert.equal(registration.acceptances.length, 3);
    for (const proof of registration.acceptances) {
      assert.equal(proof.accepted, true);
      const doc = docs[proof.document];
      assert.equal(proof.version, doc.version);
      const content = [doc.title, ...doc.sections.flat()].join("\n\n");
      assert.equal(proof.sha256, createHash("sha256").update(content).digest("hex"));
    }
    assert.equal(registration.invite_code, "codigo-ficticio");
    assert.equal(registration.captcha_token, "teste");
    for (const path of ["login", "esqueci-minha-senha", "redefinir-senha#token=exemplo"]) {
      await open(path);
      for (const href of ["/politica-de-dados", "/termos-de-uso", "/termo-de-beta"]) {
        assert.equal(await page.locator(`form a[href="${href}"]`).count(), 1);
      }
      assert.equal(await page.locator("[name=marketing]").count(), 0);
    }
    await open("existing");
    assert.equal(await page.getByRole("checkbox").count(), 1);
    assert.equal(await page.getByRole("checkbox").isChecked(), false);
    await page.getByText("Consultar projetos").click();
    assert.equal(renewal, undefined);
    await page.getByRole("checkbox").focus();
    await page.keyboard.press("Space");
    await page.getByRole("button", {name: "Registrar confirmações"}).click();
    await page.getByText("Confirmado").waitFor();
    assert.deepEqual(renewal, {
      usuario_id: "pessoa", acceptances: registration.acceptances.filter((item) => item.document === "beta"),
    });
    await open("lista-de-espera");
    await page.evaluate(() => window.verify("abc"));
    assert.equal(await page.locator("[name=consent]").isChecked(), false);
    for (const href of ["/politica-de-dados", "/termos-de-uso", "/termo-de-beta"]) {
      assert.equal(await page.locator(`form a[href="${href}"]`).count(), 1);
    }
    for (const [name, value] of Object.entries({
      name: "Solar",
      contact: "Contato",
      email: "contato@example.org",
      city: "Campinas",
      utilities: "CPFL, Elektro",
    })) {
      await page.locator("#" + name).fill(value);
    }
    await page.locator("#uf").selectOption("SP");
    await page.locator("button[type=submit]").click();
    assert.equal(body, undefined);
    await page.locator("[name=consent]").check();
    await page.locator("button[type=submit]").click();
    await page.getByText("Pedido recebido").waitFor();
    assert.equal(body.consent, true);
    assert.deepEqual(body.utilities, ["CPFL", "Elektro"]);
  } finally {
    await browser.close();
  }
});

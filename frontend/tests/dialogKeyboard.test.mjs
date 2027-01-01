import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { createJiti } from "jiti";

const load = createJiti(import.meta.url, {
  alias: { "@": fileURLToPath(new URL("../src", import.meta.url)) },
  jsx: { runtime: "automatic" },
});
const { shouldConfirmOnEnter } = load("../src/components/ui/dialog.tsx");

test("Enter confirma apenas ação segura fora de controles", () => {
  assert.equal(shouldConfirmOnEnter({ key: "Enter", targetTagName: "DIV" }), true);
  assert.equal(shouldConfirmOnEnter({ key: "Enter", destructive: true }), false);
  assert.equal(shouldConfirmOnEnter({ key: "Enter", loading: true }), false);
  assert.equal(shouldConfirmOnEnter({ key: "Escape" }), false);
  for (const tag of ["BUTTON", "INPUT", "TEXTAREA", "SELECT", "A"]) {
    assert.equal(shouldConfirmOnEnter({ key: "Enter", targetTagName: tag }), false, tag);
  }
});

test("Esc fecha pelo cancel nativo e foco retorna ao gatilho", async () => {
  const src = await readFile(new URL("../src/components/ui/dialog.tsx", import.meta.url), "utf8");
  assert.match(src, /onCancel=\{\(e\) => \{\s*e\.preventDefault\(\);\s*runAnimatedClose\(true\);/);
  assert.match(src, /triggerRef\.current\?\.focus\(\)/);
  assert.match(src, /autoFocus=\{destructive\}/);
  assert.match(src, /autoFocus=\{!destructive\}/);
});

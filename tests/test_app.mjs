import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

function loadSilkGuardApp() {
  const sandbox = {
    console,
    Math,
    Date,
    String,
    Number,
    Array,
    RegExp,
    JSON,
    setTimeout: () => 0,
    clearTimeout: () => {},
    setInterval: () => 0,
    clearInterval: () => {},
    document: {
      addEventListener: () => {},
      getElementById: () => null,
      querySelector: () => null,
      querySelectorAll: () => [],
    },
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;

  const code = fs.readFileSync(path.join(ROOT, "website", "js", "app.js"), "utf8");
  vm.runInNewContext(code, sandbox, { filename: "website/js/app.js" });
  return sandbox;
}

test("escapeHtml escapes HTML special characters and handles nullish values", () => {
  const { escapeHtml } = loadSilkGuardApp();
  assert.equal(
    escapeHtml(`<img src=x onerror="alert('xss&1')">`),
    "&lt;img src=x onerror=&quot;alert(&#39;xss&amp;1&#39;)&quot;&gt;"
  );
  assert.equal(escapeHtml(null), "");
  assert.equal(escapeHtml(undefined), "");
  assert.equal(escapeHtml(42), "42");
});

test("escapeCsvCell neutralizes CSV formula injection and escapes quotes", () => {
  const { escapeCsvCell } = loadSilkGuardApp();
  assert.equal(escapeCsvCell('=CMD("calc")'), `"'=CMD(""calc"")"`);
  assert.equal(escapeCsvCell("+SUM(A1:A2)"), `"'+SUM(A1:A2)"`);
  assert.equal(escapeCsvCell("-1+1"), `"'-1+1"`);
  assert.equal(escapeCsvCell("@HYPERLINK"), `"'@HYPERLINK"`);
  assert.equal(escapeCsvCell('normal "quoted" text'), `"normal ""quoted"" text"`);
  assert.equal(escapeCsvCell(null), `""`);
});

test("validateUploadFile enforces MIME allowlist and 10 MB size cap", () => {
  const { validateUploadFile } = loadSilkGuardApp();

  assert.equal(validateUploadFile(null).valid, false);
  assert.equal(validateUploadFile({ type: "application/pdf", size: 1024 }).valid, false);
  assert.equal(validateUploadFile({ type: "image/svg+xml", size: 1024 }).valid, false);
  assert.equal(
    validateUploadFile({ type: "image/jpeg", size: 10 * 1024 * 1024 + 1 }).valid,
    false
  );

  for (const mime of ["image/jpeg", "image/png", "image/webp"]) {
    const res = validateUploadFile({ type: mime, size: 512000 });
    assert.equal(res.valid, true);
    assert.equal(res.error, undefined);
  }
});

test("getLeafSafetyMeta derives feeding safety, quarantine days, and nutrition defaults", () => {
  const { getLeafSafetyMeta } = loadSilkGuardApp();

  const healthy = getLeafSafetyMeta({
    class: "healthy",
    feeding_clearance: true,
    moisture_pct: 75.0,
    protein_pct: 23.8,
  });
  assert.deepEqual({ ...healthy }, {
    isSafe: true,
    quarantineDays: 0,
    moisture: 75.0,
    protein: 23.8,
  });

  const diseased = getLeafSafetyMeta({
    class: "powdery_mildew",
    feeding_clearance: false,
  });
  assert.equal(diseased.isSafe, false);
  assert.ok(diseased.quarantineDays > 0);
  assert.equal(diseased.moisture, 74.5);
  assert.equal(diseased.protein, 23.2);

  const emptyMeta = getLeafSafetyMeta(null);
  assert.equal(emptyMeta.isSafe, false);
  assert.equal(emptyMeta.quarantineDays, 12);
});

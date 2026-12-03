import fs from "node:fs/promises";
import { createHash } from "node:crypto";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";

import { buildSlides, CHART_SLIDES, FONT, SLIDE_COUNT } from "./presentation_ar_slides.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const { RUNTIME_NODE_MODULES, RUNTIME_PYTHON, PRESENTATIONS_SKILL_DIR } = process.env;
if (!RUNTIME_NODE_MODULES || !RUNTIME_PYTHON || !PRESENTATIONS_SKILL_DIR) {
  throw new Error("Set RUNTIME_NODE_MODULES, RUNTIME_PYTHON and PRESENTATIONS_SKILL_DIR.");
}
const { Presentation, PresentationFile } = await import(pathToFileURL(
  path.join(RUNTIME_NODE_MODULES, "@oai/artifact-tool/dist/artifact_tool.mjs"),
));
const helpers = path.join(PRESENTATIONS_SKILL_DIR, "container_tools");
const { finalizePresentation } = await import(pathToFileURL(path.join(helpers, "artifact_tool_utils.mjs")));
const read = (file) => fs.readFile(path.join(root, file), "utf8");
const json = async (file) => JSON.parse(await read(file));
const metric = (key) => json("reports/metrics/" + key + ".json");

async function table(key) {
  const lines = (await read("reports/tables/" + key + ".csv")).trim().split(/\r?\n/);
  const fields = (line) => line.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    .map((cell) => cell.replace(/^"(.*)"$/, "$1").replaceAll('""', '"'));
  const keys = fields(lines.shift());
  return lines.map((line) => Object.fromEntries(fields(line).map((value, i) => [keys[i], value])));
}

const [k, s, f, m, t, a, d, temporal, q, weekly, types, promos, discounts, meals,
  autocorrelation, backtests, categories, future, notebook, resultsLog] = await Promise.all([
  ...["kpis", "summary_metrics", "model_metrics", "merge_audit", "test_merge_audit",
    "op_area_correlation", "discount_correlation", "temporal_metrics"].map(metric),
  ...["data_quality_summary", "weekly_temporal_diagnostics", "center_type_performance",
    "promotion_effectiveness", "discount_promotion_interaction", "meal_variability",
    "temporal_autocorrelation", "temporal_feature_backtests", "category_performance",
    "future_demand_by_week"].map(table),
  json("notebooks/food_demand_analysis.ipynb"), read(".pptx-build/final_pytest.txt"),
]);
const testMatch = resultsLog.match(/\b(\d+) passed\b/);
if (!testMatch || /\bfailed\b|\berrors?\b/.test(resultsLog)) {
  throw new Error("Save the successful pytest result to .pptx-build/final_pytest.txt.");
}

const deck = Presentation.create({ slideSize: { width: 1280, height: 720 } });
const chartSources = await buildSlides(deck, root, {
  k, s, f, m, t, a, d, temporal, q, weekly, types, promos, discounts, meals,
  autocorrelation, backtests, categories, future, notebook, testCount: Number(testMatch[1]),
});

const workspace = path.join(root, ".pptx-build");
await fs.mkdir(workspace, { recursive: true });
const run = await fs.mkdtemp(path.join(workspace, "premium-ar-"));
const draft = path.join(run, "draft.pptx");
const rtl = path.join(run, "rtl.pptx");
const verified = path.join(run, "validated", "verified.pptx");
await fs.mkdir(path.dirname(verified), { recursive: true });
const finalPath = path.join(root, "reports/presentation/food_demand_analysis_ar.pptx");
const exportFile = await PresentationFile.exportPptx(deck);
await exportFile.save(draft);

const packageTool = path.join(root, "scripts/prepare_presentation_ar.py");
const chartParts = JSON.parse(execFileSync(RUNTIME_PYTHON, [packageTool, draft, rtl], { encoding: "utf8" }));
if (chartParts.length !== chartSources.length) throw new Error("Chart sources do not match exported chart parts.");
await finalizePresentation({
  explicitTotalSlideCount: SLIDE_COUNT,
  requiredNativeChartOwnerSlides: CHART_SLIDES,
  nativeChartTargetApplication: "portable",
  materializeLiteralChartWorkbooks: true,
  chartSources: Object.fromEntries(chartParts.map((part, i) => [part, chartSources[i]])),
  workspaceDir: root, candidatePath: rtl, finalPath: verified, pythonExecutable: RUNTIME_PYTHON,
  integrityValidatorPath: path.join(helpers, "inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(helpers, "inspect_presentation_layout_geometry.py"),
  layoutArgs: ["--expected-slide-size-emu", "12192000,6858000"],
  fontPolicy: { basis: "design", families: [FONT] },
  verifyArtifactToolImport: true,
  receiptPath: path.join(run, "validation.json"),
});
execFileSync(RUNTIME_PYTHON, [packageTool, "--public-copy", verified, finalPath]);
const sha256 = createHash("sha256").update(await fs.readFile(finalPath)).digest("hex");
console.log(JSON.stringify({ finalPath, sha256, chartCount: chartParts.length }));

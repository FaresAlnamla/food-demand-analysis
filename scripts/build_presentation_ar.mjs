import fs from "node:fs/promises";
import { createHash } from "node:crypto";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";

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
const table = async (key) => {
  const lines = (await read("reports/tables/" + key + ".csv")).trim().split(/\r?\n/);
  const fields = (line) => line.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    .map((cell) => cell.replace(/^"(.*)"$/, "$1").replaceAll('""', '"'));
  const keys = fields(lines.shift());
  return lines.map((line) => Object.fromEntries(fields(line).map((val, i) => [keys[i], val])));
};
const [k, s, f, p, m, t, a, d, temporal, q, weekly, types, promos, discounts, meals,
  autocorrelation, backtests, notebook] =
  await Promise.all([
    ...["kpis", "summary_metrics", "model_metrics", "data_profile", "merge_audit",
      "test_merge_audit", "op_area_correlation", "discount_correlation", "temporal_metrics"].map(metric),
    ...["data_quality_summary", "weekly_temporal_diagnostics", "center_type_performance",
      "promotion_effectiveness", "discount_promotion_interaction", "meal_variability",
      "temporal_autocorrelation", "temporal_feature_backtests"].map(table),
    json("notebooks/food_demand_analysis.ipynb"),
  ]);
const resultsLog = await read(".pptx-build/final_pytest.txt");
const testCount = resultsLog.match(/\b(\d+) passed\b/);
if (!testCount || /\bfailed\b|\berrors?\b/.test(resultsLog)) {
  throw new Error("Save the successful final pytest run to .pptx-build/final_pytest.txt first.");
}
const slideCount = 27;
const W = 1280, H = 720;
const FONT = "Arial";
const C = {
  paper: "#FAF9F5", white: "#FFFFFF", navy: "#102A37", teal: "#087F75",
  muted: "#4A6068", line: "#D8E5E0", pale: "#EAF3EF", orange: "#A85736",
  gray: "#A9BCB7", blue: "#326278",
};
const deck = Presentation.create({ slideSize: { width: W, height: H } });
const position = (left, top, width, height) => ({ left, top, width, height });
const invis = { style: "solid", fill: "none", width: 0 };
const numeric = (v, n = 0) => new Intl.NumberFormat("en-US", {
  minimumFractionDigits: n, maximumFractionDigits: n,
}).format(v);
const pct = (v, n = 1) => "\u200e" + numeric(v, n) + "%\u200e";
const million = (v, n = 2) => numeric(v / 1e6, n);
const chartNumber = (v) => Number(Number(v).toFixed(6));
const quality = (issue) => {
  const row = q.find((entry) => entry.issue.startsWith(issue));
  if (!row) throw new Error("Missing quality row " + issue);
  return numeric(Number(row.affected_records));
};
function text(slide, value, x, y, w, h, options = {}) {
  const { size = 19, color = C.navy, bold = false, align = "right", name } = options;
  const shape = slide.shapes.add({ name, geometry: "textbox", position: position(x, y, w, h),
    fill: "none", line: invis });
  shape.text = value;
  shape.text.style = {
    fontFamily: FONT, fontSize: size + "pt", bold, color, alignment: align,
    verticalAlignment: "top", insets: { top: 0, bottom: 0, left: 0, right: 0 },
  };
  return shape;
}
function box(slide, x, y, w, h, fill = C.pale) {
  return slide.shapes.add({ geometry: "rect", position: position(x, y, w, h), fill, line: invis });
}
function note(slide, sources) {
  slide.speakerNotes.text = [
    { runs: [{ run: "المصادر", textStyle: { bold: true } }] },
    ...sources.map((source) => ({ runs: [{ run: source }] })),
  ];
}
function page(n, title, subtitle, sources) {
  const slide = deck.slides.add();
  slide.background.fill = C.paper;
  box(slide, 1216, 50, 8, 47, C.teal);
  text(slide, title, 60, 42, 1138, 59, { size: 32, bold: true, name: "Title" });
  if (subtitle) text(slide, subtitle, 60, 109, 1138, 48, { size: 18, color: C.muted, name: "Subtitle" });
  box(slide, 62, 656, 1156, 1, C.line);
  text(slide, String(n).padStart(2, "0"), 63, 669, 45, 23, { size: 11, color: C.muted, align: "left" });
  note(slide, sources);
  return slide;
}
function point(slide, title, detail, y, x = 855, w = 344, color = C.teal) {
  text(slide, title, x, y, w, 32, { size: 20, bold: true, color, name: "Panel heading" });
  text(slide, detail, x, y + 39, w, 69, { size: 18 });
}
function card(slide, label, value, x, y, w, h = 142) {
  box(slide, x, y, w, h);
  box(slide, x + w - 5, y, 5, h, C.teal);
  text(slide, label, x + 15, y + 23, w - 35, 41, { size: 18, color: C.muted });
  text(slide, value, x + 15, y + 67, w - 35, 55, { size: 29, bold: true, color: C.teal });
}
function rows(slide, items, { x = 78, y = 195, w = 1118, gap = 78 } = {}) {
  items.forEach(([label, detail], i) => {
    const top = y + i * gap;
    text(slide, label, x + w - 350, top, 350, 40, { size: 20, bold: true, color: C.teal });
    text(slide, detail, x, top, w - 370, 63, { size: 19 });
    if (i < items.length - 1) box(slide, x, top + gap - 8, w, 1, C.line);
  });
}
async function screenshot(slide, filename, x, y, w, h, alt) {
  const bytes = await fs.readFile(path.join(root, "docs/evidence", filename));
  slide.images.add({ blob: Uint8Array.from(bytes).buffer, contentType: "image/jpeg",
    alt, fit: "contain", position: position(x, y, w, h) });
}
const chartArea = position(75, 189, 741, 412);
const chartFont = { typeface: FONT, fontSize: "14pt", fill: C.navy };
const grid = { style: "solid", fill: C.line, width: 1 };
const chartSources = [];
function chart(slide, kind, config, source) {
  chartSources.push(source);
  return slide.charts.add(kind, {
    position: chartArea, hasLegend: false,
    xAxis: { textStyle: chartFont, ...config.xAxis },
    yAxis: { textStyle: chartFont, majorGridlines: grid, ...config.yAxis },
    ...Object.fromEntries(Object.entries(config).filter(([key]) => !["xAxis", "yAxis", "series"].includes(key))),
    series: config.series.map((row) => ({
      ...row, values: row.values.map(chartNumber),
      ...(row.xValues ? { xValues: row.xValues.map(chartNumber) } : {}),
    })),
  });
}
const labels = (format) => ({
  showValue: true, showCategoryName: false, showSeriesName: false,
  position: "outEnd", textStyle: chartFont,
  numberFormatCode: format, numberFormatSourceLinked: false,
});
const barOptions = { direction: "column", grouping: "clustered", gapWidth: 90 };
const measure = (name, values, fill = C.blue) => ({ name, values, fill });

{
  const slide = deck.slides.add();
  slide.background.fill = C.navy;
  box(slide, 1201, 177, 8, 198, "#64C4AC");
  text(slide, "نموذج تحليلي لقطاع توصيل الوجبات", 110, 126, 1060, 48, { size: 20, color: "#82D4BD" });
  text(slide, "تخطيط الطلب والمشتريات\nعلى أساس البيانات", 115, 185, 1055, 210,
    { size: 49, color: C.white, bold: true, name: "Title" });
  text(slide, "Food Demand Intelligence", 505, 416, 662, 53,
    { size: 25, color: "#A6D9CF", name: "Subtitle" });
  text(slide, "عرض مقترح لتجربة تخطيط أسبوعية داخل شبكة تجهيز الوجبات", 90, 568, 1078, 56,
    { size: 21, color: C.white });
  note(slide,
    ["المشروع النهائي.pdf، وصف التكليف", "reports/client_report.md"]);
}
{
  const slide = page(2, "ماذا نشتري قبل أن يصل طلب الأسبوع؟", "قرار الشراء يسبق الطلب الفعلي، والمكونات سريعة التلف",
    ["المشروع النهائي.pdf، وصف الحالة"]);
  box(slide, 748, 202, 448, 327, C.navy);
  text(slide, "شراء أكثر من الحاجة", 785, 258, 375, 60, { size: 27, bold: true, color: C.white });
  text(slide, "احتمال هدر مكونات", 785, 335, 375, 44, { size: 21, color: "#A6D9CF" });
  text(slide, "شراء أقل من الحاجة", 109, 258, 562, 60, { size: 27, bold: true });
  text(slide, "احتمال نقص أصناف مطلوبة", 109, 335, 562, 44, { size: 21, color: C.teal });
  text(slide, "السجلات تقيس الطلب والأسعار والعروض. قياس الهدر والنقص جزء من التجربة المقترحة.",
    76, 581, 1118, 62, { size: 18, color: C.muted });
}
{
  const slide = page(3, "من سجل الطلبات إلى قرار أسبوعي", "يدعم النموذج التحليلي المشتريات والتشغيل والتسويق",
    ["reports/client_report.md", "src/pipeline.py"]);
  const stages = ["بيانات تاريخية", "تحقق وربط", "مؤشرات الطلب", "توقع الطلب", "قرار تشغيلي"];
  stages.forEach((label, i) => {
    const x = 997 - i * 230;
    box(slide, x, 211, 200, 105, i === 4 ? C.navy : C.pale);
    text(slide, label, x + 8, 246, 184, 46, { size: 19, align: "center", bold: true,
      color: i === 4 ? C.white : C.navy });
    if (i) text(slide, "←", x + 201, 245, 29, 42, { size: 18, color: C.teal, align: "center" });
  });
  rows(slide, [
    ["المشتريات والمخزون", "تحديد الوجبات الأولى بمراجعة المكونات والطلب المتوقع."],
    ["التشغيل والتحليل", "متابعة القفزات والتغطية ومقارنة المراكز."],
    ["التسويق والإدارة", "اختيار حملة لتجربة مضبوطة ومراجعة مؤشرات التنفيذ."],
  ], { y: 369, gap: 76 });
}
{
  const slide = page(4, "ما البيانات التي تسلّمناها؟", "تاريخ الطلب ونطاق التوقع",
    ["reports/metrics/kpis.json", "reports/metrics/data_profile.json", "reports/metrics/model_metrics.json"]);
  [["سجل تاريخي", k.historical_rows], ["أسبوعًا تاريخيًا", k.historical_weeks],
    ["وجبة", k.meals], ["مركز تجهيز", k.centers]].forEach(([label, value], i) =>
    card(slide, label, numeric(value), 954 - i * 292, 220, 260, 151));
  text(slide, numeric(p["test.csv"].rows) + " سجلًا مستقبليًا من الأسبوع " + f.test_week_min +
    " إلى " + f.test_week_max, 86, 422, 1111, 56, { size: 25, bold: true });
  text(slide, "يتضمن ملف المستقبل المدخلات، ولم يُرفق به عدد الطلبات الفعلي.", 86, 492, 1111, 60, { size: 20, color: C.muted });
}
{
  const slide = page(5, "أربعة ملفات ومفتاحان للربط", "دمج البيانات (Data Integration)",
    ["src/data.py، merge_historical وmerge_test", "reports/metrics/merge_audit.json"]);
  const file = (name, description, x, y) => {
    box(slide, x, y, 348, 98);
    text(slide, name, x + 11, y + 13, 326, 28, { size: 18, align: "center", bold: true });
    text(slide, description, x + 11, y + 55, 326, 32, { size: 17, align: "center" });
  };
  file("meal_info.csv", "فئة الوجبة ونوع المطبخ", 849, 200);
  file("train.csv", "سجل تاريخي للطلب والسعر والعرض", 465, 358);
  file("fulfilment_center_info.csv", "خصائص المركز ونوعه ومساحته", 80, 200);
  file("test.csv", "مدخلات التوقع للأسابيع المقبلة", 849, 358);
  box(slide, 926, 298, 2, 19, C.teal);
  box(slide, 743, 316, 185, 2, C.teal);
  box(slide, 743, 318, 2, 34, C.teal);
  box(slide, 292, 298, 2, 19, C.teal);
  box(slide, 293, 316, 238, 2, C.teal);
  box(slide, 529, 318, 2, 34, C.teal);
  text(slide, "meal_id", 768, 325, 100, 25, { size: 13, align: "center", color: C.muted });
  text(slide, "center_id", 403, 325, 111, 25, { size: 13, align: "center", color: C.muted });
  text(slide, "مثال: صف تاريخي يصف طلبات وجبة محددة في مركز محدد خلال أسبوع واحد.",
    86, 513, 1113, 48, { size: 21, bold: true });
  text(slide, "ملف التوقع لا يدخل في إجماليات الطلب التاريخية.", 86, 576, 1113, 40,
    { size: 18, color: C.muted });
}
{
  const slide = page(6, "التنظيف حافظ على السجلات والطلبات", "تنظيف البيانات (Data Cleaning) والتحقق من الجودة",
    ["reports/tables/data_quality_summary.csv", "reports/metrics/merge_audit.json",
      "reports/metrics/test_merge_audit.json", "docs/cleaning_decisions.md"]);
  rows(slide, [
    ["الجودة الأساسية", quality("Missing values across") + " قيم مفقودة في الحقول المطلوبة، و" +
      quality("Exact duplicate historical") + " صفوف تاريخية مكررة."],
    ["أسعار أعلى من الأساس", quality("Historical rows with checkout price") + " سجلًا بقيت في التحليل."],
    ["طلبات مرتفعة غير معتادة", quality("High order observations") + " سجلًا، بلا دليل على خطأ القياس."],
    ["أسابيع غير مرصودة", quality("Missing meal-week combinations") + " حالة على مستوى الوجبة في الشبكة."],
  ], { y: 177, gap: 82 });
  box(slide, 81, 524, 1115, 95);
  text(slide, "قبل الربط وبعده: " + numeric(m.before.rows) + " سجلًا و" + numeric(m.before.total_orders) + " طلبًا",
    110, 537, 1053, 36, { size: 22, color: C.teal, bold: true });
  text(slide, "حُفظت مفاتيح جميع سجلات المستقبل " + numeric(t.before.rows) + " بعد الربط.",
    110, 580, 1053, 28, { size: 17 });
}
{
  const slide = page(7, "ستة أسئلة وراء قرارات التخطيط", "استكشاف البيانات (EDA) يربط حجم الطلب وتوقيته بقرارات الفرق",
    ["المشروع النهائي.pdf، الأسئلة الستة", "reports/client_report.md"]);
  const goals = ["متى يرتفع الطلب أو ينخفض؟", "ما الوجبات والفئات الأكثر طلبًا؟",
    "كيف يختلف أداء مراكز التجهيز؟", "هل تصاحب العروض طلبات أكثر؟",
    "كيف يرتبط الخصم بعدد الطلبات؟", "ما الوجبات الكثيرة الطلب والمتذبذبة؟"];
  goals.forEach((goal, i) => {
    const x = i < 3 ? 683 : 65, y = 210 + (i % 3) * 128;
    text(slide, String(i + 1).padStart(2, "0"), x + 454, y, 75, 54, { size: 28, bold: true, color: C.teal });
    text(slide, goal, x, y + 3, 435, 65, { size: 22 });
    box(slide, x, y + 72, 530, 1, C.line);
  });
}
{
  const slide = page(8, "مؤشرات الأداء الرئيسية", "KPIs محسوبة من السجلات التاريخية",
    ["reports/metrics/kpis.json", "docs/kpi_dictionary.md"]);
  card(slide, "إجمالي الطلبات", numeric(k.total_orders), 825, 205, 370);
  card(slide, "متوسط الطلبات أسبوعيًا", numeric(k.average_weekly_demand), 446, 205, 350);
  card(slide, "المبيعات الإجمالية المقدّرة", numeric(k.total_estimated_revenue / 1e9, 2) + " مليار", 65, 205, 353);
  card(slide, "متوسط الخصم لكل سجل", pct(k.average_discount_percent, 2), 825, 378, 370);
  card(slide, "سجلات فيها عرض", pct(k.observations_with_any_promotion_percent, 2), 446, 378, 350);
  text(slide, "قيمة مبيعات بوحدة سعرية غير محددة. التكاليف والأرباح غير متاحة.",
    83, 561, 1115, 54, { size: 19, color: C.muted });
}
{
  const slide = page(9, "المتوسطات تفصل القفزات عن حركة الطلب", "بالمليون طلب، من الأسبوع 13 عند اكتمال أول نافذة طويلة",
    ["reports/tables/weekly_temporal_diagnostics.csv", "reports/metrics/temporal_metrics.json"]);
  const complete = weekly.filter((row) => row.rolling_mean_13w !== "");
  const series = [
    ["الطلب المرصود", "total_orders", C.gray, 1.3],
    ["متوسط 4 أسابيع", "rolling_mean_4w", C.blue, 2.1],
    ["متوسط 13 أسبوعًا", "rolling_mean_13w", C.teal, 3],
  ];
  chart(slide, "line", {
    categories: complete.map((row) => row.week),
    series: series.map(([name, key, fill, width]) => ({
      name, values: complete.map((row) => Number(row[key]) / 1e6),
      line: { style: "solid", fill, width },
    })),
    hasLegend: true, legend: { position: "bottom", textStyle: chartFont },
    xAxis: { title: { text: "الأسبوع", textStyle: chartFont } },
    yAxis: { min: 0, max: 1.5, majorUnit: 0.3, numberFormatCode: "0.0" },
  }, "reports/tables/weekly_temporal_diagnostics.csv، إجمالي الطلب ومتوسطا 4 و13 أسبوعًا");
  point(slide, "القمة والقاع", "الأسبوع " + s.highest_demand_week + " بلغ " +
    million(s.highest_demand_week_orders) + " مليون، والأسبوع " + s.lowest_demand_week + " بلغ " +
    numeric(s.lowest_demand_week_orders) + " طلبًا.", 190);
  const rebound = temporal.major_week_context.find((row) => row.week === s.largest_wow_increase_week);
  point(slide, "ارتداد الأسبوع التالي", pct(rebound.wow_percent) + " إجمالًا، و" +
    pct(rebound.matched_wow_percent) + " للأزواج المشتركة.", 332);
  point(slide, "قرار التشغيل", "تحقق من التغطية والعروض قبل تغيير خطة الشراء.", 475);
}
{
  const slide = page(10, s.meal_pareto_count + " وجبة تستحوذ على معظم الطلب", "حصة الطلب التاريخي حسب ترتيب الوجبات",
    ["reports/tables/category_performance.csv", "reports/tables/meal_performance.csv"]);
  const share = s.meal_pareto_share_percent / 100;
  chart(slide, "doughnut", {
    position: position(120, 175, 618, 376),
    categories: ["الوجبات الأعلى طلبًا", "بقية الوجبات"],
    series: [{ ...measure("حصة الطلب", [share, 1 - share], C.teal),
      valuesFormatCode: "0.0%", points: [{ idx: 0, fill: C.teal }, { idx: 1, fill: C.line }] }],
  }, "reports/metrics/summary_metrics.json، حصة مجموعة باريتو ومتممتها");
  box(slide, 394, 570, 18, 18, C.teal);
  text(slide, "أعلى " + s.meal_pareto_count + " وجبة · " + pct(s.meal_pareto_share_percent),
    418, 562, 322, 41, { size: 19, align: "left", bold: true });
  box(slide, 90, 570, 18, 18, C.line);
  text(slide, "البقية · " + pct(100 - s.meal_pareto_share_percent),
    114, 562, 265, 41, { size: 19, align: "left" });
  point(slide, "ماذا نلاحظ؟", s.meal_pareto_count + " من " + k.meals + " وجبة تجمع " + pct(s.meal_pareto_share_percent) + " من الطلب.", 190);
  point(slide, "ماذا يعني؟", "الطلب يتركز في جزء من القائمة. المشروبات أكبر فئة بحصة " + pct(s.top_category_share_percent) + ".", 332);
  point(slide, "كيف نستخدمه؟", "نعطي هذه الوجبات الأولوية في مراجعة الشراء والتوقع.", 475);
}
{
  const slide = page(11, "حجم العمل يختلف عن متوسط أداء المركز", "متوسط الطلب الأسبوعي للمركز حسب النوع",
    ["reports/tables/center_performance.csv", "reports/tables/center_type_performance.csv",
      "reports/metrics/op_area_correlation.json"]);
  const ranked = [...types].sort((l, r) => r.mean_center_weekly_orders - l.mean_center_weekly_orders);
  const ar = { TYPE_A: "النوع أ", TYPE_B: "النوع ب", TYPE_C: "النوع ج" };
  chart(slide, "bar", {
    categories: ranked.map((r) => ar[r.center_type]),
    series: [{ ...measure("طلبات أسبوعية لكل مركز", ranked.map((r) => Number(r.mean_center_weekly_orders))),
      points: [{ idx: 0, fill: C.teal }] }],
    barOptions, dataLabels: labels("#,##0"), yAxis: { min: 0, max: 16000, majorUnit: 4000, numberFormatCode: "#,##0" },
  }, "reports/tables/center_type_performance.csv، متوسط متوسطات المراكز الأسبوعية");
  point(slide, "ماذا نلاحظ؟", "المركز " + s.top_center_total_id + " يتصدر الإجمالي والمتوسط الأسبوعي.", 190);
  point(slide, "ماذا يعني؟", "النوع أ يتصدر إجمالًا، والنوع ب يتصدر لكل مركز.", 332);
  point(slide, "كيف نستخدمه؟", "نقارن المراكز بمقياسين. ارتباط المساحة بالطلب " + numeric(a.spearman_rho, 3) + " لا يكفي لقرار التوسعة.", 475);
}
{
  const slide = page(12, "العروض تصاحب طلبًا أعلى في الأزواج المتطابقة", "نسبة الفرق بين المتوسطين بعد إعطاء كل زوج من مركز ووجبة الوزن نفسه",
    ["reports/tables/promotion_effectiveness.csv", "docs/final_audit.md، قسم الاستدلال"]);
  chart(slide, "bar", {
    categories: ["البريد", "الصفحة الرئيسية", "القناتان"],
    series: [{ ...measure("فرق متوسط الطلب", promos.map((r) => Number(r.matched_group_mean_uplift_percent) / 100)),
      valuesFormatCode: "0.0%", points: [{ idx: 2, fill: C.teal }] }],
    barOptions, dataLabels: labels("0.0%"),
    yAxis: { min: 0, max: 2.6, majorUnit: .5, numberFormatCode: "0%" },
  }, "reports/tables/promotion_effectiveness.csv، معدل الزيادة على مستوى الأزواج؛ القناتان مقابل لا عرض");
  const combined = promos[2];
  text(slide, "نطاق التقدير عند مستوى ثقة 95%*", 832, 186, 367, 36, { size: 19, bold: true, color: C.teal });
  ["البريد", "الصفحة الرئيسية", "القناتان"].forEach((label, i) => {
    const promo = promos[i], y = 236 + i * 43;
    text(slide, label, 1030, y, 169, 33, { size: 17, bold: i === 2 });
    text(slide, numeric(promo.center_bootstrap_95_ci_low_uplift_percent, 1) + "–" +
      numeric(promo.center_bootstrap_95_ci_high_uplift_percent, 1) + "%", 832, y, 184, 33,
    { size: 17, align: "left", bold: i === 2 });
  });
  text(slide, "مع القناتين: " + numeric(combined.promoted_mean_orders) +
    " طلبًا في المتوسط مقابل " + numeric(combined.control_mean_orders) + " من دون عرض.",
  832, 378, 367, 66, { size: 18 });
  text(slide, "نختبر القناتين بتجربة مضبوطة لفصل أثرهما عن الخصم وتوقيت الحملة.",
    832, 465, 367, 87, { size: 18 });
  text(slide, "* أُعيد أخذ عينات من مراكز كاملة لتقدير نطاق الارتباط المرصود.",
    78, 616, 1120, 27, { size: 15, color: C.muted });
}
{
  const slide = page(13, "ارتفاع الخصم يرتبط بالطلب ارتباطًا ضعيفًا", "متوسط الطلب لكل سجل حسب شريحة الخصم وحالة العرض",
    ["reports/tables/discount_promotion_interaction.csv", "reports/metrics/discount_correlation.json"]);
  const bands = [...new Set(discounts.map((r) => r.discount_band))];
  const ar = { "Below 0%": "سالب", "0%": "صفر", "0-5%": "0–5%", "5-10%": "5–10%",
    "10-20%": "10–20%", "Above 20%": "أكثر من 20%" };
  chart(slide, "bar", {
    categories: bands.map((x) => ar[x]),
    series: [0, 1].map((flag) => measure(flag ? "مع عرض" : "من دون عرض", bands.map((band) =>
      Number(discounts.find((row) => row.discount_band === band && Number(row.any_promotion) === flag).mean_orders)),
    flag ? C.teal : C.gray)),
    barOptions,
    hasLegend: true, legend: { position: "bottom", textStyle: chartFont },
    yAxis: { min: 0, max: 700, majorUnit: 175 },
  }, "reports/tables/discount_promotion_interaction.csv، متوسط الطلب لكل شريحة وعرض");
  point(slide, "ماذا نلاحظ؟", "معامل سبيرمان " + numeric(d.spearman_rho, 3) + "، موجب وضعيف.", 190);
  point(slide, "ماذا يعني؟", "الخصومات والعروض تتداخل. لا يمكن عزل أثر الخصم بهذه المقارنة.", 332);
  point(slide, "كيف نستخدمه؟", "نختبر التسعير والعرض بصورة تفصل بين العاملين.", 475);
}
{
  const slide = page(14, s.high_volume_high_variability_meals + " وجبة تستحق متابعة أدق", "الحجم الكلي للوجبة مقابل تذبذب طلبها الأسبوعي",
    ["reports/tables/meal_variability.csv", "src/analysis.py، compute_variability"]);
  const priority = (r) => r.planning_segment === "High volume / high variability";
  chart(slide, "scatter", {
    scatterOptions: { style: "marker" }, hasLegend: true,
    legend: { position: "bottom", textStyle: chartFont },
    series: [false, true].map((flag) => {
      const rows = meals.filter((r) => priority(r) === flag);
      const fill = flag ? C.teal : C.gray;
      return {
        name: flag ? "أولوية متابعة" : "وجبات أخرى", fill, line: invis,
        xValues: rows.map((r) => Number(r.total_demand) / 1e6),
        values: rows.map((r) => Number(r.coefficient_of_variation)),
        marker: { symbol: "circle", size: 7, fill, line: { style: "solid", fill, width: 1 } },
      };
    }),
    xAxis: { min: 0, max: 10, majorUnit: 2, title: { text: "إجمالي الطلب بالمليون", textStyle: chartFont } },
    yAxis: { min: 0, max: 1.4, majorUnit: .35, numberFormatCode: "0.0",
      title: { text: "معامل الاختلاف", textStyle: chartFont } },
  }, "reports/tables/meal_variability.csv، حجم الطلب بالمليون ومعامل الاختلاف لكل وجبة");
  point(slide, "ماذا نلاحظ؟", "أولوية المراجعة تشمل الوجبة " + s.top_variability_candidate_meal_id + " ذات الطلب الأكبر.", 190);
  point(slide, "ماذا يعني؟", "معامل الاختلاف (CV) يساوي " + numeric(s.top_variability_candidate_cv, 3) + " لها، أي أن التذبذب كبير نسبةً إلى المتوسط.", 332);
  point(slide, "كيف نستخدمه؟", "نراقب خطأ التنبؤ. كميات مخزون الأمان تحتاج بيانات إضافية.", 475);
}
{
  const season = temporal.seasonality;
  const slide = page(15, "التكرار على مدى 52 أسبوعًا ضعيف", "الارتباط الذاتي يقارن الطلب مع قيمه السابقة بعد إزالة الاتجاه الخطي",
    ["reports/tables/temporal_autocorrelation.csv", "reports/metrics/temporal_metrics.json"]);
  const lags = autocorrelation.filter((row) => Number(row.lag_weeks) <= 52);
  chart(slide, "bar", {
    categories: lags.map((r) => r.lag_weeks),
    series: [{ ...measure("الارتباط بعد إزالة الاتجاه", lags.map((r) => Number(r.detrended_acf))),
      points: [{ idx: lags.length - 1, fill: C.teal }] }],
    barOptions,
    xAxis: { title: { text: "الفاصل بالأسابيع", textStyle: chartFont }, tickLabelPosition: "low" },
    yAxis: { min: -0.4, max: 0.4, majorUnit: 0.2, numberFormatCode: "0.0" },
  }, "reports/tables/temporal_autocorrelation.csv، القيم بعد إزالة الاتجاه");
  point(slide, "قرب الأسابيع", "الارتباط بعد أسبوع واحد " + numeric(season.detrended_acf_lag_1, 2) + ".", 190);
  point(slide, "فاصل 52 أسبوعًا", "الارتباط " + numeric(season.detrended_acf_lag_52, 2) +
    " مع توفر " + season.complete_52_week_blocks + " من الفترات الكاملة.", 332);
  point(slide, "قرار التخطيط", "نراجع الطلب أسبوعيًا. لا يوجد تقويم موثّق لربط الحركة بمواسم أو مناسبات.", 475);
}
{
  const relative = temporal.relative_52_week;
  const slide = page(16, "تغطية السجلات تغيّر قراءة النمو", "وسيط التغير في الطلب مقارنةً بما قبل 52 أسبوعًا",
    ["reports/tables/relative_52_week_demand.csv", "reports/metrics/temporal_metrics.json"]);
  chart(slide, "bar", {
    categories: ["كل السجلات", "الأزواج المشتركة"],
    series: [{ ...measure("وسيط تغير الطلب", [
      relative.median_all_change_percent / 100, relative.median_matched_change_percent / 100,
    ]), valuesFormatCode: "0.0%", points: [{ idx: 1, fill: C.teal }] }],
    barOptions, dataLabels: labels("0.0%"),
    yAxis: { min: 0, max: 0.08, majorUnit: 0.02, numberFormatCode: "0%" },
  }, "reports/metrics/temporal_metrics.json، وسيط تغير الطلب المرصود والمقارن");
  point(slide, "وحدة المقارنة", relative.comparisons + " مقارنة تفصل بين كل أسبوعين مدة 52 أسبوعًا.", 190);
  point(slide, "ما الذي ثبتناه؟", "الوجبة والمركز ضمن المقارنة. التغطية المشتركة في الوسيط " +
    pct(100 * relative.median_matched_share_of_current_pairs) + " من الأزواج الحالية.", 332);
  point(slide, "قرار التشغيل", "قبل زيادة الشراء، افحص حركة الأصناف التي تظهر في الفترتين.", 475);
}
{
  const study = f.temporal_feature_study;
  const slide = page(17, "سجل الطلب الأطول خفّض خطأ التوقع", "تعلّم آلي (Machine Learning) ومحاكاة طلب عشرة أسابيع",
    ["reports/metrics/model_metrics.json", "reports/tables/forecast_mae_by_week.csv", "src/modeling.py"]);
  chart(slide, "bar", {
    position: position(75, 268, 741, 326),
    categories: ["الأسبوع السابق", "متوسط متحرك", "انحدار خطي", "غابة عشوائية", "تعزيز أصلي", "تعزيز موسّع"],
    series: [{ ...measure("متوسط الخطأ المطلق بالطلبات", [
      ...f.candidate_results.map((r) => r.recursive_10_week_mae_all_rows), study.holdout_extended_mae,
    ]), points: [{ idx: 5, fill: C.teal }] }],
    barOptions, dataLabels: labels("0.00"), yAxis: { min: 0, max: 140, majorUnit: 35 },
  }, "reports/metrics/model_metrics.json، MAE للتحقق المتكرر لعشرة أسابيع");
  const phases = [
    ["التدريب", f.training_week_min, f.training_week_max, C.pale],
    ["التحقق", f.validation_week_min, f.validation_week_max, C.pale],
    ["التوقع", f.test_week_min, f.test_week_max, C.line],
  ];
  phases.forEach(([label, from, to, fill], i) => {
    const x = 834 - i * 374;
    box(slide, x, 163, 364, 74, fill);
    text(slide, label, x + 18, 170, 328, 27, { size: 17, color: C.teal, bold: true, align: "center" });
    text(slide, "الأسابيع " + from + " إلى " + to, x + 18, 200, 328, 30, { size: 17, align: "center" });
  });
  point(slide, "خطأ التوقع في التحقق", numeric(study.holdout_existing_mae, 2) + " للنموذج الأصلي، و" +
    numeric(f.selected_model_recursive_mae, 2) + " بعد إضافة خصائص زمنية.", 266);
  text(slide, f.selected_model, 855, 385, 344, 25, { size: 15, color: C.teal, bold: true });
  point(slide, "مقارنة بمرجع الأسبوع السابق", "انخفض الخطأ " + pct(f.mae_improvement_percent) +
    " في التحقق. الطلب الفعلي للأسابيع المقبلة غير متاح.", 455);
  text(slide, "متوسط مقدار خطأ التوقع لكل سجل (MAE)، بوحدة الطلبات.",
    77, 618, 1121, 30, { size: 15, color: C.muted });
}
recommendations();
{
  const slide = page(19, "مسار التنفيذ من الملفات إلى التقارير", "التحليل الزمني وحدة من خط التنفيذ القائم",
    ["docs/project_structure_ar.md", "main.py", "src/pipeline.py", "AGENTS.md", ".gitignore"]);
  function stage(label, name, x, y, w, h = 90, fill = C.white) {
    box(slide, x, y, w, h, fill);
    text(slide, label, x + 12, y + 9, w - 24, 31, { size: 18, align: "center", bold: true });
    text(slide, name, x + 12, y + 40, w - 24, h - 40, { size: 14, align: "center", color: C.teal });
  }
  function arrow(symbol, x, y, w = 41) {
    text(slide, symbol, x, y, w, 31, { size: 20, align: "center", color: C.muted });
  }
  stage("نقطة التشغيل", "main.py", 958, 174, 240);
  arrow("←", 913, 202);
  stage("تنسيق التنفيذ والإعدادات", "src/pipeline.py · config.py", 667, 174, 240);
  arrow("↓", 767, 265);
  stage("ملفات المصدر", "data/raw/", 958, 303, 240, 93, C.pale);
  arrow("←", 913, 334);
  stage("التحقق والدمج", "data.py", 667, 303, 240, 93, C.pale);
  arrow("←", 622, 334);
  stage("التحليل والتنبؤ", "analysis.py, temporal.py\nmodeling.py", 376, 303, 240, 93, C.pale);
  arrow("←", 331, 334);
  stage("التصدير والرسم", "reporting.py\nvisualization.py", 85, 303, 240, 93, C.pale);
  arrow("↓", 185, 399);
  stage("الجداول والتقارير", "reports/", 85, 434, 240);
  arrow("→", 330, 464);
  stage("دفتر الشرح", "notebooks/", 376, 434, 240);
  stage("تحقق مستقل من الحسابات والمخرجات", "tests/", 667, 434, 531);
  text(slide, "docs/ · scripts/ · .github/", 80, 582, 1120, 28, { size: 16, align: "left", color: C.teal });
  text(slide, "README.md · requirements.txt · .gitignore · AGENTS.md", 80, 615, 1120, 28,
    { size: 15, align: "left", color: C.muted });
}
function notebookSlide() {
  const slide = page(24, "دفتر التحليل يربط خطوات العمل بالنتائج", "ملحق التنفيذ في Jupyter Notebook",
    ["notebooks/food_demand_analysis.ipynb", "scripts/execute_notebook.py", "src/analysis.py"]);
  const source = (entry) => [entry.source].flat().join("");
  const excerpts = [
    ["الدمج وحساب المؤشرات", "merged, merge_audit = merge_historical(bundle)",
      /^(merged, merge_audit|weekly = |kpis = )/],
    ["عرض المتغيرات الزمنية", 'temporal = metric("temporal_metrics")', /^(temporal = |weekly_detail = )/],
  ];
  excerpts.forEach(([caption, match, lines], i) => {
    const cell = notebook.cells.find((entry) => entry.cell_type === "code" && source(entry).includes(match));
    if (!cell?.execution_count) throw new Error("Run the notebook before building the deck.");
    const y = 184 + i * 189;
    text(slide, caption, 76, y, 665, 38, { size: 19, color: C.teal, bold: true });
    box(slide, 76, y + 43, 665, 120, C.navy);
    text(slide, source(cell).split("\n").filter((line) => lines.test(line)).join("\n"),
      96, y + 65, 626, 89, { size: 17, align: "left", color: C.white });
  });
  point(slide, "البيانات والجودة", "يعرض أحجام الجداول ويتحقق من الربط وصيغ المؤشرات.", 187, 777, 420);
  point(slide, "التحليل الزمني", "يفحص القفزات والتغطية والارتباط عبر فواصل زمنية.", 330, 777, 420);
  point(slide, "التنبؤ والتوصيات", "يقرأ نتائج التحقق عبر نقاط الانطلاق ويربطها بخيارات العمل.", 473, 777, 420);
}
{
  const slide = page(20, "مهارتان توجهان أسلوب التحليل", "مهارات Copilot (Skills) تُستدعى عندما يلائمها طلب العمل",
    ["docs/evidence/04.1-promotion-skill-relevant.jpg", "docs/copilot_manual_test.md",
      ".github/skills/promotion-effectiveness-analysis/SKILL.md",
      ".github/skills/demand-variability-inventory-analysis/SKILL.md"]);
  const skills = [
    ["مقارنة العروض", "promotion-effectiveness-analysis/SKILL.md",
      "تطابق المركز والوجبة وتتحقق من وجود المشاهدات في الشرطين.",
      "تقدّم الفرق والأثر وفاصل الثقة، مع توضيح تداخل العروض والخصم."],
    ["متابعة تذبذب الطلب", "demand-variability-inventory-analysis/SKILL.md",
      "تجمع الطلب حسب الوجبة والأسبوع وتفحص عدد الأسابيع المرصودة.",
      "تُخرج قائمة أولوية تجمع حجم الطلب ومعامل الاختلاف."],
  ];
  skills.forEach(([label, file, input, output], i) => {
    const x = i === 0 ? 654 : 75;
    box(slide, x, 200, 542, 325, i === 0 ? C.navy : C.pale);
    const color = i === 0 ? C.white : C.navy;
    text(slide, label, x + 21, 232, 500, 48, { size: 25, bold: true, color });
    text(slide, file, x + 20, 295, 502, 43, { size: 14, color: i === 0 ? "#A6D9CF" : C.teal });
    text(slide, input, x + 21, 365, 500, 60, { size: 18, color });
    text(slide, output, x + 21, 442, 500, 72, { size: 18, color });
  });
  text(slide, "يوثق الملحق أمثلة الطلبات والاستجابات، وتبقى النتائج المرجعية من تشغيل المشروع.",
    76, 581, 1121, 46, { size: 18, color: C.muted });
}
{
  const slide = page(21, "ثلاث طبقات لإرشاد المساعد", "مثال تطبيقي من الدمج ومقارنات العروض",
    ["AGENTS.md", ".github/instructions/data-integrity.instructions.md",
      ".github/instructions/statistical-reporting.instructions.md", "docs/evidence/02-instructions-discovery.jpg"]);
  const rules = [
    ["سياق المستودع", "AGENTS.md", "يعرّف هدف المشروع ومخطط البيانات، ويمنع تغيير الملفات الأصلية."],
    ["العمل على ملف ذي صلة", "Rules", "سلامة البيانات تفرض فحص الدمج والتسرب. التقارير الإحصائية تطلب أثرًا وفاصل ثقة."],
    ["مهمة تحليلية بعينها", "Skills", "مثلاً مقارنة الطلب مع العرض ضمن الوجبة والمركز وفق إجراء محدد."],
  ];
  rules.forEach(([label, file, detail], i) => {
    const x = 846 - i * 384;
    box(slide, x, 207, 350, 302, C.pale);
    text(slide, label, x + 18, 234, 314, 48, { size: 22, bold: true });
    text(slide, file, x + 18, 305, 314, 45, { size: 18, color: C.teal });
    text(slide, detail, x + 18, 374, 314, 110, { size: 18 });
  });
  text(slide, "مثال: علاقة متعدد إلى واحد تحفظ الصفوف، وفاصل الثقة يقيّد تفسير فرق العروض.",
    75, 572, 1121, 59, { size: 18, color: C.muted });
}
async function evidenceSlide() {
  const slide = page(25, "ما الذي تثبته اختبارات Copilot؟", "ملحق الأدلة الأصلية من VS Code",
    ["docs/copilot_manual_test.md", "docs/evidence/07-variability-skill-unrelated.jpg",
      "docs/evidence/04.2-promotion-skill-relevant.jpg", "docs/evidence/06.1-variability-skill-relevant.jpg"]);
  await screenshot(slide, "02-instructions-discovery.jpg", 75, 174, 586, 195, "لقطة اكتشاف القواعد في واجهة Copilot");
  await screenshot(slide, "07-variability-skill-unrelated.jpg", 75, 387, 586, 229, "الأثر الظاهر لاختبار الطلب غير المرتبط بالتذبذب");
  text(slide, "اكتشاف التعليمات، ثم الأثر الظاهر لطلب إعداد غير مرتبط بالتذبذب",
    75, 621, 586, 26, { size: 14, color: C.muted, align: "center" });
  point(slide, "الطلبان المرتبطان والقواعد", "الاستدعاء وقراءة القواعد ناجحة بحسب منفّذ الاختبار.", 179, 682, 517);
  point(slide, "الطلبان غير المرتبطين", "التذبذب ناجح في الأثر الظاهر. العروض مؤقت حتى تتاح خطوات التنفيذ.", 312, 682, 517);
  point(slide, "ما الذي يبقى للتحقق؟", "سياق طلب ‎AGENTS.md‎ ولقطة أصلية لنتائج Find Skills.", 445, 682, 517);
}
{
  const slide = page(22, "كيف تحقّقنا من النتائج؟", "النتيجة من آخر تشغيل كامل للاختبارات",
    ["tests/test_data.py", "tests/test_analysis.py", "tests/test_temporal.py", "tests/test_outputs.py", "docs/final_audit.md"]);
  card(slide, "اختبارًا ناجحًا", testCount[1], 833, 218, 346, 163);
  text(slide, "نجاحها يدعم صحة الحساب. تأثير القرارات يحتاج تجربة ومتابعة.",
    843, 405, 329, 98, { size: 17, color: C.muted });
  rows(slide, [
    ["سلامة البيانات", "البصمات والمفاتيح وعدد السجلات بعد الربط."],
    ["سلامة الحساب", "صيغ المؤشرات والأزواج الإحصائية وأوزانها."],
    ["سلامة الزمن والتوقع", "الأسابيع المفقودة والفواصل، والميزات من الماضي وحده."],
    ["قابلية الإعادة", "شُغّل الدفتر وطوبقت النتائج. ساعد Codex في التطوير والتحقق."],
  ], { x: 70, w: 740, y: 193, gap: 94 });
}
function recommendations() {
  const slide = page(18, "ثلاث خطوات لتجربة تشغيلية محدودة", "مسؤول لكل إجراء ومؤشر يمكن متابعته",
    ["reports/client_report.md، التوصيات والحدود", "reports/metrics/summary_metrics.json"]);
  const rec = [
    ["المشتريات", "راجع مكونات " + s.meal_pareto_count + " وجبة تمثل " + pct(s.meal_pareto_share_percent) + " من الطلب.",
      "الفائدة المتوقعة: تركيز المراجعة. مؤشر النجاح: متوسط خطأ توقع هذه الوجبات."],
    ["تخطيط المخزون", "تابع " + s.high_volume_high_variability_meals + " وجبة كثيرة الطلب ومتذبذبة.",
      "الفائدة المتوقعة: كشف الانحراف مبكرًا. المؤشر: نسبة الحالات التي روجعت أسبوعيًا."],
    ["التسويق", "اختبر القناتين معًا بعد فرق مرصود قدره " + pct(s.largest_observed_promotion_uplift_percent) + ".",
      "الفائدة المتوقعة: تقدير أثر الحملة. المؤشر: الطلبات الإضافية في التجربة المضبوطة."],
  ];
  rec.forEach(([label, evidence, decision], i) => {
    const y = 185 + i * 135;
    text(slide, label, 848, y, 341, 37, { size: 21, color: C.teal, bold: true });
    text(slide, evidence, 72, y, 735, 36, { size: 20, bold: true });
    text(slide, decision, 72, y + 42, 735, 59, { size: 17 });
    box(slide, 73, y + 104, 1115, 1, C.line);
  });
  text(slide, "الحدود: أسابيع بلا تواريخ تقويمية. لا بيانات مخزون أو تكاليف. الارتباط لا يثبت الأثر.",
    79, 607, 1111, 33, { size: 16, color: C.muted });
}
{
  const slide = deck.slides.add();
  slide.background.fill = C.navy;
  box(slide, 1210, 75, 8, 80, "#64C4AC");
  text(slide, "ابدؤوا بتجربة شراء أسبوعية قابلة للقياس", 76, 80, 1118, 77,
    { size: 38, bold: true, color: C.white, name: "Title" });
  text(slide, "نقترح البدء بالوجبات الأعلى طلبًا قبل توسيع الاستخدام", 76, 173, 1118, 58,
    { size: 22, color: "#A6D9CF", name: "Subtitle" });
  const handoff = [
    ["القرار", "تختار الإدارة نطاقًا أوليًا وتعيّن مسؤول المراجعة من المشتريات."],
    ["المدخلات", "يربط الفريق توقع الوجبة والمركز بالوصفات والمخزون الفعلي ومواعيد التوريد."],
    ["التقييم", "يقارن الفريق توقعاته بالطلبات الفعلية ويتابع مراجعة الحالات غير المعتادة."],
  ];
  handoff.forEach(([label, detail], i) => {
    const y = 303 + 94 * i;
    box(slide, 79, y - 18, 1117, 1, "#426477");
    text(slide, label, 949, y, 243, 42, { size: 21, bold: true, color: "#A6D9CF" });
    text(slide, detail, 80, y, 839, 61, { size: 21, color: C.white });
  });
  note(slide,
    ["reports/client_report.md", "reports/metrics/model_metrics.json", "docs/copilot_manual_test.md"]);
}
notebookSlide();
await evidenceSlide();
{
  const slide = page(26, "نصوص طلبات اختبار المهارتين", "ملحق الطلبات الفعلية وسياق اختبار التوجيه",
    ["docs/copilot_manual_test.md", "docs/evidence/04.1-promotion-skill-relevant.jpg",
      "docs/evidence/06.1-variability-skill-relevant.jpg"]);
  await screenshot(slide, "04.1-promotion-skill-relevant.jpg", 73, 169, 403, 447, "إجابة تحليل العروض الأصلية");
  const prompts = [
    ["العروض، مرتبط", "Compare email, homepage, and combined promotions within the same center-meal pairs. Report uplift, a suitable statistical test, effect size, confidence interval, and limitations. Use existing repository results without modifying any files."],
    ["العروض، غير مرتبط", "Explain how to create a Python virtual environment and install the project requirements. Do not execute commands or modify files."],
    ["التذبذب، مرتبط", "Which meals combine high total demand with high week-to-week variability, and what should inventory planners monitor? Use existing repository results without modifying any files."],
    ["التذبذب، غير مرتبط", "Summarize the README installation commands in two sentences."],
  ];
  prompts.forEach(([label, prompt], i) => {
    const y = 173 + i * 119;
    text(slide, label, 493, y, 704, 34, { size: 17, bold: true, color: C.teal });
    text(slide, prompt, 493, y + 35, 704, 72, { size: 14, align: "left" });
  });
}
{
  const slide = page(27, "نتائج التحقق عبر نقاط انطلاق متعددة", "متوسط الخطأ المطلق بالطلبات، والتغطية نفسها لكل نموذج في كل نافذة",
    ["reports/tables/temporal_feature_backtests.csv", "reports/metrics/model_metrics.json"]);
  const columns = [
    [926, 271, "أسابيع التحقق"], [718, 195, "عدد السجلات"],
    [483, 222, "الأسبوع السابق"], [277, 193, "التعزيز الأصلي"],
    [76, 187, "التعزيز الموسّع"],
  ];
  columns.forEach(([x, w, heading]) =>
    text(slide, heading, x, 203, w, 40, { size: 17, color: C.teal, bold: true, align: "center" }));
  backtests.forEach((row, i) => {
    const y = 265 + i * 77;
    if (row.split === "holdout") box(slide, 76, y - 10, 1121, 62, C.pale);
    const values = [
      row.first_forecast_week + " إلى " + row.last_forecast_week, numeric(row.rows),
      numeric(row.previous_week_mae, 2), numeric(row.existing_model_mae, 2), numeric(row.extended_model_mae, 2),
    ];
    columns.forEach(([x, w], j) => {
      text(slide, values[j], x, y, w, 40, { size: 18, align: "center", bold: j === 4 });
    });
    box(slide, 76, y + 51, 1121, 1, C.line);
  });
  text(slide, "نوافذ التطوير تسبق الأسابيع 136 إلى 145، وهي نافذة التحقق النهائي.",
    76, 601, 1121, 41, { size: 17, color: C.muted });
}

const privateDir = path.join(root, ".pptx-build");
await fs.mkdir(privateDir, { recursive: true });
const runDir = await fs.mkdtemp(path.join(privateDir, "arabic-"));
const draft = path.join(runDir, "draft.pptx");
const rtl = path.join(runDir, "rtl.pptx");
const finalPath = path.join(root, "reports/presentation/food_demand_analysis_ar.pptx");
const pptx = await PresentationFile.exportPptx(deck);
await pptx.save(draft);
const chartParts = JSON.parse(execFileSync(RUNTIME_PYTHON, [
  path.join(root, "scripts/prepare_presentation_ar.py"), draft, rtl,
], { encoding: "utf8" }));
if (chartParts.length !== chartSources.length) throw new Error("Chart sources do not match exported chart parts.");
const verified = path.join(runDir, "validated", path.basename(finalPath));
await fs.mkdir(path.dirname(verified), { recursive: true });
await finalizePresentation({
  explicitTotalSlideCount: slideCount,
  requiredNativeChartOwnerSlides: [9, 10, 11, 12, 13, 14, 15, 16, 17],
  nativeChartTargetApplication: "portable",
  materializeLiteralChartWorkbooks: true,
  chartSources: Object.fromEntries(chartParts.map((part, i) => [part, chartSources[i]])),
  workspaceDir: root, candidatePath: rtl, finalPath: verified, pythonExecutable: RUNTIME_PYTHON,
  integrityValidatorPath: path.join(helpers, "inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(helpers, "inspect_presentation_layout_geometry.py"),
  layoutArgs: ["--expected-slide-size-emu", "12192000,6858000"],
  fontPolicy: { basis: "design", families: [FONT] },
  verifyArtifactToolImport: true,
  receiptPath: path.join(runDir, "validation.json"),
});
execFileSync(RUNTIME_PYTHON, [
  path.join(root, "scripts/prepare_presentation_ar.py"), "--public-copy", verified, finalPath,
]);
const sha256 = createHash("sha256").update(await fs.readFile(finalPath)).digest("hex");
console.log(JSON.stringify({ finalPath, sha256, chartCount: chartParts.length }));

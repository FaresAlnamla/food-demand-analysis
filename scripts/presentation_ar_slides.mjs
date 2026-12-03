import fs from "node:fs/promises";
import path from "node:path";

export const FONT = "Dubai";
export const SLIDE_COUNT = 27;
export const CHART_SLIDES = [9, 10, 11, 12, 13, 14, 15, 16, 17];

const C = {
  paper: "#F6F4EE", ink: "#142E36", muted: "#49616A", white: "#FFFFFF",
  teal: "#087965", mint: "#A8E2CE", pale: "#E3EEE7", line: "#C9DAD3",
  blue: "#356477", gray: "#94A7AA", amber: "#A64728", warm: "#F1DFD0",
  dark: "#102A33", darkRule: "#34525B",
};
const invis = { fill: "none", width: 0, style: "solid" };
const pos = (left, top, width, height) => ({ left, top, width, height });
const num = (n, decimals = 0) => new Intl.NumberFormat("en-US", {
  minimumFractionDigits: decimals, maximumFractionDigits: decimals,
}).format(n);
const pct = (n, decimals = 1) => "\u200e" + num(n, decimals) + "%\u200e";
const range = (a, b) => "\u200e" + a + "–" + b + "\u200e";

function text(slide, value, x, y, w, h, options = {}) {
  const { size = 20, color = C.ink, bold = false, align = "right", name } = options;
  const shape = slide.shapes.add({
    name, geometry: "textbox", position: pos(x, y, w, h), fill: "none", line: invis,
  });
  shape.text = value
    .replace(/([\p{Script=Arabic}]) (?=[A-Za-z\d\u200e])/gu, "$1\u00a0")
    .replace(/([A-Za-z\d%.)\/\u200e]) (?=\p{Script=Arabic})/gu, "$1\u00a0");
  shape.text.style = {
    fontFamily: FONT, fontSize: size + "pt", bold, color, alignment: align,
    verticalAlignment: "top", insets: { left: 0, right: 0, top: 0, bottom: 0 },
  };
  return shape;
}

function rect(slide, x, y, w, h, fill) {
  return slide.shapes.add({ geometry: "rect", position: pos(x, y, w, h), fill, line: invis });
}

function heading(slide, value, x, y, w, opts = {}) {
  return text(slide, value, x, y, w, opts.h ?? 42, {
    size: opts.size ?? 23, color: opts.color ?? C.ink, bold: true,
    align: opts.align ?? "right", name: "Panel heading",
  });
}

function page(deck, section, title, subtitle, { dark = false } = {}) {
  const slide = deck.slides.add();
  const n = deck.slides.items.length;
  slide.background.fill = dark ? C.dark : C.paper;
  const foreground = dark ? C.white : C.ink;
  const secondary = dark ? C.mint : C.muted;
  const edge = dark ? C.darkRule : C.line;
  rect(slide, 1162, 56, 55, 3, dark ? C.mint : C.teal);
  text(slide, section, 60, 39, 1089, 31, { size: 12, bold: true, color: secondary });
  text(slide, title, 61, 77, 1156, 65, { size: 34, bold: true, color: foreground, name: "Title" });
  if (subtitle) text(slide, subtitle, 61, 142, 1156, 43, { size: 17, color: secondary, name: "Subtitle" });
  rect(slide, 62, 655, 1156, 1, edge);
  text(slide, String(n).padStart(2, "0"), 62, 667, 70, 30, {
    size: 12, align: "left", color: secondary, bold: true,
  });
  text(slide, "FOOD DEMAND INTELLIGENCE", 882, 668, 335, 26, { size: 11, color: secondary });
  return slide;
}

function metric(slide, value, label, x, y, w, opts = {}) {
  text(slide, value, x, y, w, opts.valueHeight ?? 76, {
    size: opts.size ?? 51, bold: true, color: opts.color ?? C.teal, align: opts.align ?? "right",
  });
  text(slide, label, x, y + (opts.labelOffset ?? 75), w, opts.labelHeight ?? 49, {
    size: opts.labelSize ?? 18, color: opts.labelColor ?? C.muted, align: opts.align ?? "right",
  });
}

function panel(slide, x, y, w, h, fill = C.white) {
  rect(slide, x, y, w, h, fill);
}

function action(slide, label, detail, x, y, w, opts = {}) {
  const fill = opts.fill ?? C.pale;
  panel(slide, x, y, w, opts.h ?? 102, fill);
  rect(slide, x + w - 4, y, 4, opts.h ?? 102, opts.accent ?? C.teal);
  heading(slide, label, x + 17, y + 11, w - 37, { size: opts.titleSize ?? 17, h: 31 });
  text(slide, detail, x + 17, y + 43, w - 37, (opts.h ?? 102) - 47, { size: opts.size ?? 16 });
}

async function image(slide, filename, root, x, y, w, h, alt, fill = false) {
  const bytes = await fs.readFile(path.join(root, filename));
  slide.images.add({
    blob: Uint8Array.from(bytes).buffer,
    contentType: filename.endsWith(".jpg") ? "image/jpeg" : "image/png",
    alt, fit: fill ? "cover" : "contain", position: pos(x, y, w, h),
  });
}

function imageCaption(slide, x, y, w) {
  rect(slide, x, y, w, 32, C.dark);
  text(slide, "صورة توضيحية مولّدة", x + 10, y + 4, w - 20, 24, {
    size: 11, color: C.white, align: "center",
  });
}

const chartFont = { typeface: FONT, fontSize: "14pt", fill: C.ink };
const grid = { style: "solid", fill: C.line, width: 1 };
const bars = { direction: "column", grouping: "clustered", gapWidth: 85 };
const series = (name, values, fill = C.blue) => ({ name, values, fill });
const dataLabels = (numberFormatCode) => ({
  showValue: true, showCategoryName: false, showSeriesName: false,
  position: "outEnd", textStyle: chartFont, numberFormatCode, numberFormatSourceLinked: false,
});
const precision = (value) => Number(Number(value).toFixed(6));

function makePlot(chartSources) {
  return (slide, kind, source, location, config) => {
    chartSources.push(source);
    slide.charts.add(kind, {
      position: pos(...location), hasLegend: false,
      ...config,
      xAxis: { textStyle: chartFont, ...config.xAxis },
      yAxis: { textStyle: chartFont, majorGridlines: grid, ...config.yAxis },
      series: config.series.map((row) => ({
        ...row, values: row.values.map(precision),
        ...(row.xValues ? { xValues: row.xValues.map(precision) } : {}),
      })),
    });
  };
}

function stack(slide, rows, x, y, w, { gap = 77, labelWidth = 172, dark = false } = {}) {
  rows.forEach(([label, detail], i) => {
    const yy = y + i * gap;
    rect(slide, x, yy, w, 1, dark ? C.darkRule : C.line);
    heading(slide, label, x + w - labelWidth, yy + 13, labelWidth, {
      size: 17, color: dark ? C.mint : C.teal,
    });
    text(slide, detail, x, yy + 13, w - labelWidth - 16, gap - 12, {
      size: 17, color: dark ? C.white : C.ink,
    });
  });
}

const legend = { position: "bottom", textStyle: chartFont };
const groups = {
  opportunity: "فرصة العمل", data: "البيانات والجودة", demand: "فهم الطلب",
  marketing: "قرارات التسويق", time: "حركة الطلب عبر الزمن", forecasting: "التنبؤ والتطبيق",
  engineering: "التنفيذ والتحقق", appendix: "ملحق التحقق",
};

export async function buildSlides(deck, root, o) {
  const { k, s, f, m, t, a, d, temporal, q, weekly, types, promos,
    discounts, meals, autocorrelation, backtests, categories, future, notebook, testCount } = o;
  const sources = [];
  const plot = makePlot(sources);
  const picture = (slide, file, x, y, w, h, alt) =>
    image(slide, "reports/presentation/assets/" + file + ".png", root, x, y, w, h, alt, true);
  const evidence = (slide, file, x, y, w, h, alt) =>
    image(slide, "docs/evidence/" + file + ".jpg", root, x, y, w, h, alt);
  const quality = (prefix) => num(q.find((row) => row.issue.startsWith(prefix)).affected_records);

  // 01 — Cover
  {
    const slide = deck.slides.add();
    slide.background.fill = C.dark;
    await picture(slide, "kitchen", 0, 0, 584, 720, "صورة توضيحية لتحضير وجبات في مطبخ تجاري");
    imageCaption(slide, 0, 688, 210);
    rect(slide, 1147, 102, 68, 4, C.mint);
    text(slide, "Food Demand Intelligence", 635, 132, 580, 70, {
      size: 33, bold: true, color: C.mint, name: "Title",
    });
    text(slide, "من البيانات إلى قرارات\nشراء وتسويق أكثر ذكاءً", 627, 231, 590, 180, {
      size: 44, bold: true, color: C.white, name: "Subtitle",
    });
    text(slide, "نموذج تحليلي لشبكة تجهيز وتوصيل الوجبات", 633, 479, 583, 60,
      { size: 21, color: C.mint });
  }

  // 02 — The purchase decision
  {
    const slide = page(deck, groups.opportunity, "ماذا لو عرفنا حجم الطلب قبل قرار الشراء؟",
      "تُشترى المكونات سريعة التلف قبل وصول الطلب الفعلي");
    await picture(slide, "ingredients", 62, 193, 420, 448, "صورة توضيحية لمكونات وأوعية تجهيز الوجبات");
    imageCaption(slide, 62, 609, 172);
    text(slide, "قرار الشراء الأسبوعي", 520, 207, 680, 72, {
      size: 36, color: C.teal, bold: true,
    });
    for (const [i, label, reason] of [
      [0, "شراء أكثر من الحاجة", "احتمال هدر مكونات سريعة التلف."],
      [1, "شراء أقل من الحاجة", "احتمال نقص أصناف يطلبها العملاء."],
    ]) {
      const x = 523 + i * 349;
      panel(slide, x, 317, 325, 159, i ? C.warm : C.pale);
      heading(slide, label, x + 18, 345, 286, { size: 21 });
      text(slide, reason, x + 18, 400, 286, 49, { size: 18 });
    }
    text(slide, "الطلب والسعر والعرض مقاسة. يتطلب قياس الهدر والنقص تجربة تشغيلية.",
      520, 535, 680, 78, { size: 18, color: C.muted });
  }

  // 03 — Executive summary
  {
    const slide = page(deck, groups.opportunity, "ما الذي يستحق قرارًا الآن؟", "خلاصة النتائج للإدارة", { dark: true });
    metric(slide, num(k.total_orders), "طلبًا تاريخيًا في شبكة التجهيز", 597, 198, 611,
      { size: 71, color: C.white, labelColor: C.mint, labelOffset: 111, valueHeight: 114 });
    metric(slide, pct(f.mae_improvement_percent), "انخفاض متوسط الخطأ مقابل مرجع الأسبوع السابق", 71, 196, 484,
      { size: 72, color: C.mint, labelColor: C.white, labelOffset: 111, valueHeight: 114 });
    rect(slide, 62, 381, 1155, 1, C.darkRule);
    metric(slide, num(k.historical_rows), "سجلًا تاريخيًا", 672, 404, 534,
      { size: 42, color: C.white, labelColor: C.mint, labelOffset: 66, valueHeight: 69 });
    metric(slide, num(k.centers), "مركز تجهيز", 74, 404, 481,
      { size: 42, color: C.white, labelColor: C.mint, labelOffset: 66, valueHeight: 69 });
    text(slide, "النتيجة تدعم تجربة تخطيط محدودة. الأثر المالي والتشغيلي يُقاس لاحقًا.",
      70, 568, 1140, 55, { size: 20, color: C.white });
  }

  // 04 — Historical and future windows
  {
    const slide = page(deck, groups.data, "الطلب التاريخي والتوقع لهما نطاقان منفصلان",
      "الزمن ممثل برقم الأسبوع. لا يتوفر ربط تقويمي موثوق");
    panel(slide, 424, 211, 792, 202, C.dark);
    panel(slide, 64, 211, 346, 202, C.pale);
    heading(slide, "تاريخ الطلب والأسعار والعروض", 446, 239, 742, { color: C.mint });
    heading(slide, "المدخلات المستقبلية", 85, 239, 301, { color: C.teal, size: 21 });
    metric(slide, range(1, k.historical_weeks), "أسبوع تاريخي", 448, 287, 739,
      { size: 42, color: C.white, labelColor: C.mint, labelOffset: 66 });
    metric(slide, range(f.test_week_min, f.test_week_max), "أسبوعًا للتوقع", 86, 287, 299,
      { size: 42, labelOffset: 66 });
    stack(slide, [
      ["داخل التاريخ", num(k.meals) + " وجبة عبر " + num(k.centers) + " مركز تجهيز."],
      ["داخل المستقبل", num(f.test_prediction_rows) + " سجل مدخلات من دون طلب فعلي."],
    ], 64, 460, 1152, { gap: 72, labelWidth: 235 });
  }

  // 05 — Source map
  {
    const slide = page(deck, groups.data, "أربعة ملفات ومفتاحان للربط",
      "وحدة المشاهدة في تاريخ الطلب هي وجبة في مركز خلال أسبوع");
    const file = (id, detail, x, y, fill) => {
      panel(slide, x, y, 318, 116, fill);
      heading(slide, id, x + 12, y + 18, 294, { size: 17, align: "center" });
      text(slide, detail, x + 13, y + 63, 292, 42, { size: 16, align: "center" });
    };
    file("train.csv", "الطلب الفعلي والسعر والعرض", 898, 206, C.pale);
    file("test.csv", "السعر والعرض في أفق التوقع", 898, 375, C.warm);
    file("meal_info.csv", "فئة الوجبة ونوع المطبخ", 64, 206, C.white);
    file("fulfilment_center_info.csv", "نوع المركز ومساحته", 64, 375, C.white);
    panel(slide, 431, 248, 418, 213, C.dark);
    heading(slide, "دمج مع جداول التعريف", 454, 269, 370, { color: C.mint, align: "center" });
    text(slide, "meal_id       center_id", 455, 327, 370, 45, {
      size: 22, bold: true, color: C.white, align: "center",
    });
    text(slide, "تحقق من علاقة متعدد إلى واحد", 454, 391, 370, 36, {
      size: 17, align: "center", color: C.white,
    });
    for (const [x, arrow] of [[387, "→"], [854, "←"]]) {
      text(slide, arrow, x, 329, 40, 52, { size: 24, align: "center", color: C.teal });
    }
    action(slide, "فصل الملفين", "يتعلم النموذج من الملف التاريخي، ويستخدم مدخلات المستقبل لإنتاج التوقع فقط.",
      64, 536, 1151, { h: 92 });
  }

  // 06 — Data integrity
  {
    const slide = page(deck, groups.data, "الدمج حافظ على السجلات والطلبات", "تحقق من الجودة قبل قياس الطلب");
    panel(slide, 780, 199, 436, 426, C.dark);
    heading(slide, "قبل الدمج وبعده", 802, 224, 384, { color: C.mint });
    metric(slide, num(m.before.rows), "سجلًا تاريخيًا", 804, 286, 382,
      { size: 40, color: C.white, labelColor: C.mint, labelOffset: 65 });
    metric(slide, num(m.before.total_orders), "طلبًا محفوظًا", 802, 418, 384,
      { size: 39, color: C.white, labelColor: C.mint, labelOffset: 63 });
    text(slide, "حُفظت مفاتيح " + num(t.before.rows) + " سجلًا مستقبليًا.", 804, 556, 382, 55,
      { size: 16, color: C.white });
    stack(slide, [
      ["اكتمال وتكرار", quality("Missing values across") + " قيم مفقودة مطلوبة و" +
        quality("Exact duplicate historical") + " صفوف تاريخية مكررة."],
      ["السعر", quality("Historical rows with checkout price") + " سجلًا بسعر تحصيل أعلى من الأساس بقيت في التحليل."],
      ["القيم المرتفعة", quality("High order observations") + " سجل طلب مرتفع بقيت دون دليل على خطأ قياس."],
      ["الفجوات", quality("Missing meal-week combinations") + " حالة وجبة وأسبوع غير مرصودة. لا تُحسب صفرًا."],
    ], 64, 222, 679, { gap: 94, labelWidth: 155 });
  }

  // 07 — Six academic questions
  {
    const slide = page(deck, groups.data, "ستة أسئلة تحدد قرارات الفرق", "من تتبع الطلب إلى اختيار تجربة تسويقية");
    const questions = [
      ["التوقيت", "متى يرتفع الطلب أو ينخفض؟"],
      ["القائمة", "ما الوجبات والفئات الأكثر طلبًا؟"],
      ["الشبكة", "كيف يختلف أداء مراكز التجهيز؟"],
      ["العروض", "هل تصاحب العروض طلبات أكثر؟"],
      ["التسعير", "كيف يرتبط الخصم بعدد الطلبات؟"],
      ["المتابعة", "ما الوجبات الكثيرة الطلب والمتذبذبة؟"],
    ];
    questions.forEach(([label, question], i) => {
      const x = 851 - (i % 3) * 394, y = 215 + Math.floor(i / 3) * 195;
      panel(slide, x, y, 366, 168, i % 3 === 0 ? C.pale : C.white);
      text(slide, String(i + 1).padStart(2, "0"), x + 15, y + 15, 80, 52,
        { size: 30, bold: true, color: C.teal, align: "left" });
      heading(slide, label, x + 102, y + 21, 242, { size: 22 });
      text(slide, question, x + 17, y + 86, 328, 64, { size: 19 });
    });
  }

  // 08 — KPI design
  {
    const slide = page(deck, groups.demand, "كيف نقرأ حجم التشغيل وأرقام البيع؟", "المؤشرات محسوبة على الطلب التاريخي");
    panel(slide, 706, 209, 510, 403, C.pale);
    metric(slide, num(k.average_weekly_demand), "متوسط الطلبات أسبوعيًا", 731, 246, 457,
      { size: 61, labelOffset: 100, valueHeight: 100 });
    text(slide, "متوسط إجماليات الأسابيع، وهو مرجع لمراجعة حجم التشغيل.",
      732, 439, 455, 93, { size: 21 });
    metric(slide, num(k.total_estimated_revenue / 1e9, 2) + " مليار",
      "المبيعات الإجمالية المقدّرة بوحدة سعرية غير محددة", 65, 211, 600,
      { size: 41, labelOffset: 66 });
    stack(slide, [
      [pct(k.average_discount_percent, 2), "متوسط الخصم لكل سجل."],
      [pct(k.observations_with_any_promotion_percent, 2), "نسبة السجلات المصحوبة بعرض."],
      ["حدود المالية", "لا تتوفر تكاليف أو بيانات صافي الأرباح."],
    ], 65, 369, 600, { gap: 70, labelWidth: 138 });
  }

  // 09 — Weekly demand, editable chart 1
  {
    const slide = page(deck, groups.demand, "المتوسطات تفصل القفزة عن حركة الطلب",
      "إجمالي الطلب بالمليون. يبدأ الرسم من الأسبوع 13 عند اكتمال أول نافذة طويلة");
    const complete = weekly.filter((row) => row.rolling_mean_13w !== "");
    const curves = [
      ["الطلب المرصود", "total_orders", C.gray, 1.4],
      ["متوسط 4 أسابيع", "rolling_mean_4w", C.blue, 2.3],
      ["متوسط 13 أسبوعًا", "rolling_mean_13w", C.teal, 3],
    ];
    panel(slide, 397, 194, 819, 438);
    plot(slide, "line", "reports/tables/weekly_temporal_diagnostics.csv", [412, 204, 786, 405], {
      categories: complete.map((row) => row.week),
      series: curves.map(([name, field, fill, width]) => ({
        name, values: complete.map((row) => Number(row[field]) / 1e6),
        line: { style: "solid", fill, width },
      })), hasLegend: true, legend,
      xAxis: { title: { text: "رقم الأسبوع", textStyle: chartFont } },
      yAxis: { min: 0, max: 1.5, majorUnit: 0.3, numberFormatCode: "0.0" },
    });
    const rebound = temporal.major_week_context.find((row) => row.week === s.largest_wow_increase_week);
    metric(slide, num(s.highest_demand_week_orders / 1e6, 2) + " مليون",
      "الذروة في الأسبوع " + s.highest_demand_week, 65, 199, 295,
      { size: 38, labelOffset: 62, valueHeight: 65 });
    text(slide, "القاع " + num(s.lowest_demand_week_orders) + " طلبًا في الأسبوع " + s.lowest_demand_week + ".",
      65, 316, 295, 68, { size: 18 });
    text(slide, "ثم ارتداد " + pct(rebound.wow_percent) + " إجمالًا و" + pct(rebound.matched_wow_percent) + " للأزواج المشتركة.",
      65, 390, 295, 83, { size: 18 });
    action(slide, "قرار التشغيل", "راجع التغطية والعروض قبل تغيير خطة الشراء.", 64, 514, 307, { h: 110 });
  }

  // 10 — Pareto and category shares, editable chart 2
  {
    const slide = page(deck, groups.demand, "الأولوية تبدأ بـ22 وجبة", "التركيز يوجّه المراجعة ولا يلغي بقية القائمة");
    panel(slide, 705, 208, 511, 410);
    const share = s.meal_pareto_share_percent / 100;
    plot(slide, "doughnut", "reports/metrics/summary_metrics.json وreports/tables/meal_performance.csv",
      [752, 221, 418, 328], {
        categories: ["أعلى 22 وجبة", "البقية"],
        series: [{ ...series("حصة الطلب", [share, 1 - share], C.teal),
          points: [{ idx: 0, fill: C.teal }, { idx: 1, fill: C.line }], valuesFormatCode: "0.0%" }],
      });
    metric(slide, pct(s.meal_pareto_share_percent), "من الطلب الكلي", 827, 326, 264, {
      size: 41, align: "center", labelOffset: 63, valueHeight: 62, labelSize: 15,
    });
    text(slide, "أعلى " + s.meal_pareto_count + " وجبة من " + k.meals + " وجبة", 726, 553, 466, 42,
      { size: 19, align: "center", bold: true });
    heading(slide, "أكبر الفئات بحسب حصة الطلب", 63, 222, 592, { size: 21 });
    const ar = { Beverages: "المشروبات", "Rice Bowl": "أطباق الأرز", Sandwich: "الساندويتشات", Salad: "السلطات", Pizza: "البيتزا" };
    categories.slice(0, 5).forEach((row, i) => {
      const y = 280 + i * 50;
      text(slide, ar[row.category], 445, y, 214, 40, { size: 17 });
      const width = Number(row.demand_share) * 720;
      rect(slide, 432 - width, y + 11, width, 15, i ? C.blue : C.teal);
      text(slide, pct(100 * Number(row.demand_share)), 62, y - 1, 94, 37,
        { size: 17, bold: i === 0, align: "left" });
    });
    text(slide, "ابدأ بمراجعة مكونات الوجبات الأعلى طلبًا.", 65, 551, 591, 68,
      { size: 19, color: C.teal, bold: true });
  }

  // 11 — Type, volume and capacity, editable chart 3
  {
    const slide = page(deck, groups.demand, "النوع ب يتصدر عند المقارنة لكل مركز",
      "إجمالي الشبكة ومتوسط المركز الأسبوعي يجيبان عن سؤالين مختلفين");
    const ranked = [...types].sort((left, right) => right.mean_center_weekly_orders - left.mean_center_weekly_orders);
    const ar = { TYPE_A: "النوع أ", TYPE_B: "النوع ب", TYPE_C: "النوع ج" };
    panel(slide, 60, 197, 730, 427);
    plot(slide, "bar", "reports/tables/center_type_performance.csv", [73, 211, 696, 391], {
      categories: ranked.map((r) => ar[r.center_type]),
      series: [{ ...series("متوسط الطلب الأسبوعي لكل مركز", ranked.map((r) => r.mean_center_weekly_orders)),
        points: [{ idx: 0, fill: C.teal }] }],
      barOptions: bars, dataLabels: dataLabels("#,##0"),
      yAxis: { min: 0, max: 16000, majorUnit: 4000, numberFormatCode: "#,##0" },
    });
    stack(slide, [
      ["الإجمالي", "النوع أ يتصدر إجمالي الطلب عبر الشبكة."],
      ["المركز الأول", "المركز " + s.top_center_total_id + " يتصدر الإجمالي ومتوسط الأسبوع المرصود."],
      ["المساحة", "ارتباط المساحة والطلب " + num(a.spearman_rho, 3) + " لا يكفي لتحديد توسعة."],
    ], 815, 221, 400, { gap: 91, labelWidth: 128 });
    action(slide, "قرار التشغيل", "توزيع الموارد يحتاج مقارنة الحجم وإجمالي المراكز.",
      814, 516, 402, { h: 108 });
  }

  // 12 — Matched promotion, editable chart 4
  {
    const slide = page(deck, groups.marketing, "العرض عبر القناتين يصاحب أكبر فرق مرصود",
      "قارنّا متوسط الطلب داخل المركز والوجبة وأعطينا الأزواج وزنًا متساويًا");
    panel(slide, 442, 198, 774, 423);
    plot(slide, "bar", "reports/tables/promotion_effectiveness.csv", [459, 211, 739, 386], {
      categories: ["البريد الإلكتروني", "الصفحة الرئيسية", "القناتان"],
      series: [{ ...series("فرق متوسط الطلب", promos.map((r) => Number(r.matched_group_mean_uplift_percent) / 100)),
        points: [{ idx: 2, fill: C.teal }], valuesFormatCode: "0.0%" }],
      barOptions: bars, dataLabels: dataLabels("0.0%"),
      yAxis: { min: 0, max: 2.6, majorUnit: 0.5, numberFormatCode: "0%" },
    });
    heading(slide, "مجالات الثقة 95%", 64, 214, 345, { size: 21, color: C.teal });
    const names = ["البريد", "الصفحة", "القناتان"];
    promos.forEach((promo, i) => {
      const y = 270 + 45 * i;
      text(slide, names[i], 279, y, 130, 33, { size: 17, bold: i === 2 });
      text(slide, range(num(promo.center_bootstrap_95_ci_low_uplift_percent, 1),
        num(promo.center_bootstrap_95_ci_high_uplift_percent, 1)) + "%", 64, y, 200, 33,
      { size: 17, align: "left", bold: i === 2 });
    });
    text(slide, "مع القناتين " + num(promos[2].promoted_mean_orders) + " طلبًا في المتوسط مقابل " +
      num(promos[2].control_mean_orders) + " من دون عرض. المجال يعتمد على إعادة أخذ عينات من مراكز كاملة.",
    64, 414, 344, 99, { size: 17 });
    action(slide, "الخطوة التالية", "اختبار مضبوط يفصل العرض عن الخصم والتوقيت.", 63, 525, 346,
      { h: 96, fill: C.warm, accent: C.amber });
  }

  // 13 — Discount and promotion groups, editable chart 5
  {
    const slide = page(deck, groups.marketing, "الخصم وحده مؤشر ضعيف للطلب",
      "متوسط الطلب لكل سجل حسب شريحة الخصم، مع فصل السجلات المعروضة");
    const bands = [...new Set(discounts.map((row) => row.discount_band))];
    const ar = { "Below 0%": "سالب", "0%": "صفر", "0-5%": range(0, 5) + "%",
      "5-10%": range(5, 10) + "%", "10-20%": range(10, 20) + "%", "Above 20%": "أكثر من " + pct(20, 0) };
    panel(slide, 64, 200, 1152, 329);
    plot(slide, "bar", "reports/tables/discount_promotion_interaction.csv", [84, 206, 1113, 310], {
      categories: bands.map((band) => ar[band]),
      series: [0, 1].map((flag) => series(flag ? "مع عرض" : "بلا عرض", bands.map((band) =>
        discounts.find((row) => row.discount_band === band && Number(row.any_promotion) === flag).mean_orders),
      flag ? C.teal : C.gray)),
      barOptions: bars, hasLegend: true, legend,
      yAxis: { min: 0, max: 700, majorUnit: 175, numberFormatCode: "#,##0" },
    });
    metric(slide, num(d.spearman_rho, 3), "ارتباط سبيرمان", 979, 531, 234,
      { size: 38, labelOffset: 61, valueHeight: 63, labelSize: 15 });
    action(slide, "قرار التسويق", "اختبر أثر الخصم والعرض كلًا على حدة ضمن تصميم مضبوط.",
      64, 551, 861, { h: 87 });
  }

  // 14 — Volume and volatility, editable chart 6
  {
    const slide = page(deck, groups.demand, "14 وجبة تجمع حجمًا مرتفعًا وتذبذبًا واضحًا",
      "المتابعة تجمع عدد الطلبات ومعامل الاختلاف (CV) بين الأسابيع");
    panel(slide, 58, 198, 775, 429);
    const isPriority = (row) => row.planning_segment === "High volume / high variability";
    plot(slide, "scatter", "reports/tables/meal_variability.csv", [72, 207, 749, 400], {
      scatterOptions: { style: "marker" }, hasLegend: true, legend,
      series: [false, true].map((priority) => {
        const rows = meals.filter((r) => isPriority(r) === priority);
        const fill = priority ? C.teal : C.gray;
        return {
          name: priority ? "أولوية متابعة" : "وجبات أخرى", fill, line: invis,
          xValues: rows.map((r) => Number(r.total_demand) / 1e6),
          values: rows.map((r) => Number(r.coefficient_of_variation)),
          marker: { symbol: "circle", size: 7, fill, line: { style: "solid", fill, width: 1 } },
        };
      }),
      xAxis: { min: 0, max: 10, majorUnit: 2, title: { text: "إجمالي الطلب بالمليون", textStyle: chartFont } },
      yAxis: { min: 0, max: 1.4, majorUnit: 0.35, numberFormatCode: "0.0",
        title: { text: "معامل الاختلاف", textStyle: chartFont } },
    });
    panel(slide, 854, 198, 362, 428, C.dark);
    heading(slide, "مثال من القائمة", 875, 224, 316, { color: C.mint });
    metric(slide, String(s.top_variability_candidate_meal_id), "رقم الوجبة الأعلى طلبًا", 875, 279, 316,
      { size: 46, color: C.white, labelColor: C.mint, labelOffset: 70 });
    text(slide, "معامل اختلاف " + num(s.top_variability_candidate_cv, 3) +
      ". تابع خطأ التنبؤ قبل تعديل خدمة المخزون.", 875, 420, 316, 102, { size: 19, color: C.white });
    text(slide, "تحديد مخزون الأمان يحتاج بيانات إضافية.", 874, 534, 316, 67,
      { size: 17, color: C.mint });
  }

  // 15 — Recurrence, editable chart 7
  {
    const slide = page(deck, groups.time, "فاصل 52 أسبوعًا لا يكفي لإثبات موسمية",
      "الارتباط الذاتي بعد إزالة الاتجاه الخطي عند فواصل مختارة");
    const lags = autocorrelation.filter((r) => Number(r.lag_weeks) <= 52);
    panel(slide, 391, 198, 825, 430);
    plot(slide, "bar", "reports/tables/temporal_autocorrelation.csv", [407, 207, 778, 397], {
      categories: lags.map((r) => r.lag_weeks),
      series: [{ ...series("الارتباط بعد إزالة الاتجاه", lags.map((r) => r.detrended_acf)),
        points: [{ idx: lags.length - 1, fill: C.teal }] }],
      barOptions: bars,
      xAxis: { title: { text: "الفاصل بالأسابيع", textStyle: chartFont }, tickLabelPosition: "low" },
      yAxis: { min: -0.4, max: 0.4, majorUnit: 0.2, numberFormatCode: "0.0" },
    });
    const season = temporal.seasonality;
    metric(slide, num(season.detrended_acf_lag_52, 2), "ارتباط عند 52 أسبوعًا", 64, 207, 284,
      { size: 56, labelOffset: 79 });
    text(slide, "بعد أسبوع واحد " + num(season.detrended_acf_lag_1, 2) +
      ". السجل يغطي فترتين كاملتين فقط، والقمم تتغير بين نصفي التاريخ.",
    65, 335, 286, 122, { size: 18 });
    action(slide, "قرار الشراء", "خطط أسبوعًا بأسبوع. لا تربط النتائج بعطلة أو موسم تقويمي.",
      64, 510, 294, { h: 116 });
  }

  // 16 — Matched coverage, editable chart 8
  {
    const relative = temporal.relative_52_week;
    const slide = page(deck, groups.time, "6.6% تصبح 0.5% عند مقارنة الأزواج نفسها",
      "وسيط التغير في الطلب عبر فاصل 52 أسبوعًا");
    panel(slide, 63, 194, 731, 424, C.white);
    plot(slide, "bar", "reports/metrics/temporal_metrics.json وreports/tables/relative_52_week_demand.csv",
      [82, 213, 685, 376], {
        categories: ["جميع السجلات", "مركز ووجبة مشتركان"],
        series: [{ ...series("وسيط تغير الطلب", [
          relative.median_all_change_percent / 100, relative.median_matched_change_percent / 100,
        ]), valuesFormatCode: "0.0%", points: [{ idx: 1, fill: C.teal }] }],
        barOptions: bars, dataLabels: dataLabels("0.0%"),
        yAxis: { min: 0, max: 0.08, majorUnit: 0.02, numberFormatCode: "0%" },
      });
    heading(slide, "قارن النطاق نفسه", 825, 214, 380, { size: 26, color: C.teal });
    text(slide, num(relative.comparisons) + " مقارنة زمنية. وسيط التغطية المشتركة " +
      pct(100 * relative.median_matched_share_of_current_pairs) + " من الأزواج الحالية.",
    825, 279, 379, 116, { size: 21 });
    text(slide, "يتغير الحكم على النمو عندما يتغير من يدخل في القياس.", 825, 420, 379, 65, { size: 19 });
    action(slide, "قرار الشراء", "ابدأ بتقدير تغير الطلب للأصناف والمراكز المشتركة.", 816, 512, 400, { h: 108 });
  }

  // 17 — Forecast, editable chart 9
  {
    const slide = page(deck, groups.forecasting, "النموذج الموسّع خفّض خطأ التوقع إلى 68.08",
      "مقارنة HistGradientBoosting مع البدائل عبر تحقق تكراري لعشرة أسابيع");
    const timeline = [
      ["تدريب", range(f.training_week_min, f.training_week_max)],
      ["تحقق تاريخي", range(f.validation_week_min, f.validation_week_max)],
      ["توقع مستقبلي", range(f.test_week_min, f.test_week_max)],
    ];
    timeline.forEach(([title, weeks], i) => {
      const x = 838 - i * 387;
      panel(slide, x, 199, 378, 69, i === 1 ? C.pale : C.white);
      heading(slide, title, x + 10, 214, 193, { size: 16 });
      text(slide, weeks, x + 217, 213, 146, 39, { size: 18, bold: true, color: C.teal, align: "center" });
    });
    panel(slide, 63, 288, 781, 344);
    plot(slide, "bar", "reports/metrics/model_metrics.json", [74, 300, 753, 310], {
      categories: ["الأسبوع السابق", "متوسط متحرك", "انحدار خطي", "غابة عشوائية", "تعزيز أصلي", "تعزيز موسّع"],
      series: [{ ...series("متوسط الخطأ المطلق للطلب", [
        ...f.candidate_results.map((row) => row.recursive_10_week_mae_all_rows),
        f.temporal_feature_study.holdout_extended_mae,
      ], C.gray), points: [{ idx: 0, fill: C.blue }, { idx: 4, fill: C.blue }, { idx: 5, fill: C.teal }] }],
      barOptions: bars, dataLabels: dataLabels("0.00"),
      yAxis: { min: 0, max: 140, majorUnit: 35, numberFormatCode: "0" },
    });
    metric(slide, pct(f.mae_improvement_percent), "خطأ أقل من مرجع الأسبوع السابق", 875, 291, 335,
      { size: 44, labelOffset: 66, labelSize: 16 });
    const original = f.temporal_feature_study.holdout_existing_mae;
    const extended = f.temporal_feature_study.holdout_extended_mae;
    stack(slide, [
      [num(f.previous_week_baseline_mae, 3), "خطأ المرجع."],
      [num(original, 2), "خطأ التعزيز الأصلي."],
      [pct((original - extended) / original * 100), "انخفاض الخطأ عن الأصلي."],
    ], 873, 406, 341, { gap: 47, labelWidth: 96 });
    text(slide, "الطلب الفعلي للفترة المستقبلية غير متاح.", 874, 571, 339, 54, { size: 17, color: C.muted });
  }

  // 18 — Genuine output inside a conceptual purchase review
  {
    const slide = page(deck, groups.forecasting, "كيف يستخدم مدير المشتريات التوقع؟",
      "مثال إجرائي مقترح يستند إلى رقم توقع منشور");
    const first = future.find((row) => Number(row.week) === f.test_week_min);
    panel(slide, 823, 199, 393, 424, C.dark);
    heading(slide, "الأسبوع " + f.test_week_min, 845, 223, 343, { color: C.mint });
    metric(slide, num(first.predicted_orders), "طلبًا متوقعًا في هذا الأسبوع", 846, 288, 339,
      { size: 45, color: C.white, labelColor: C.mint, labelOffset: 74 });
    text(slide, "محصلة " + num(first.forecast_rows) + " سجل توقع. المجموع للمراجعة قبل إصدار أوامر الشراء.",
      848, 429, 339, 138, { size: 19, color: C.white });
    const workflow = ["تاريخ الطلب", "توقع المركز والوجبة", "تحديد أولوية الوجبات",
      "مراجعة الوصفات والمخزون", "اتخاذ قرار الشراء", "المقارنة بالطلب الفعلي"];
    workflow.forEach((label, i) => {
      const x = 577 - (i % 3) * 256, y = 221 + Math.floor(i / 3) * 133;
      panel(slide, x, y, 221, 111, i === 4 ? C.pale : C.white);
      text(slide, "0" + (i + 1), x + 11, y + 9, 64, 31, { size: 17, color: C.teal, align: "left", bold: true });
      heading(slide, label, x + 13, y + 47, 195, { size: 17, h: 54 });
    });
    action(slide, "شرط التجربة", "يضيف الفريق الوصفات وأرصدة المخزون ومواعيد التوريد خارج النموذج.",
      66, 514, 731, { h: 107 });
  }

  // 19 — Real repository architecture
  {
    const slide = page(deck, groups.engineering, "من أربع ملفات إلى مخرجات قابلة لإعادة التشغيل",
      "يتولى خط التنفيذ تنسيق الخطوات. تعمل الاختبارات على بيانات ومخرجات قابلة للفحص");
    const lane = (y, name, modules, description, fill) => {
      panel(slide, 64, y, 1153, 86, fill);
      heading(slide, name, 946, y + 14, 245, { size: 19 });
      text(slide, modules, 384, y + 16, 526, 48, {
        size: 16, bold: true, color: C.teal, align: "center",
      });
      text(slide, description, 81, y + 16, 274, 58, { size: 15 });
    };
    lane(198, "01  تشغيل وإعداد", "main.py  →  src/pipeline.py  ←  src/config.py",
      "تشغيل المراحل وتثبيت إعداداتها.", C.white);
    lane(295, "02  تحقق وربط", "src/data.py  ←  data/raw/",
      "مطابقة المفاتيح والتحقق قبل التحليل.", C.pale);
    lane(392, "03  تحليل وتوقع", "src/analysis.py   src/temporal.py   src/modeling.py",
      "مؤشرات الأعمال، الزمن، والتنبؤ.", C.white);
    lane(489, "04  عرض النتائج", "src/reporting.py   src/visualization.py\nreports/    notebooks/",
      "جداول ورسوم وتقرير ودفتر منفذ.", C.pale);
    text(slide, "tests/ للتحقق من التنفيذ     .github/ لإرشادات Copilot", 62, 597, 1151, 41,
      { size: 17, color: C.teal, bold: true });
  }

  // 20 — Skills as analytical procedures
  {
    const slide = page(deck, groups.engineering, "مهارتان مخصصتان ومهارة جاهزة",
      "إجراءات متخصصة للتحليل ومهارة جاهزة لتلخيص الطلب الأسبوعي");
    const descriptions = [
      { left: 661, title: "مقارنة العروض", file: "promotion-effectiveness-analysis/SKILL.md",
        lines: ["طابق المركز والوجبة.", "احسب الفرق والأثر وفاصل الثقة.", "فسّر حدود الارتباط والتداخل."] },
      { left: 64, title: "تذبذب الطلب", file: "demand-variability-inventory-analysis/SKILL.md",
        lines: ["اجمع الطلب حسب الوجبة والأسبوع.", "افحص حجم الطلب ومعامل الاختلاف.", "استخرج قائمة أولوية للمراجعة."] },
    ];
    for (const [index, skill] of descriptions.entries()) {
      const x = skill.left, color = index ? C.ink : C.white;
      panel(slide, x, 205, 555, 289, index ? C.pale : C.dark);
      heading(slide, skill.title, x + 20, 223, 515, { color, size: 27 });
      text(slide, skill.file, x + 20, 267, 515, 47,
        { size: 16, color: index ? C.teal : C.mint, align: "left" });
      skill.lines.forEach((line, i) =>
        text(slide, line, x + 22, 321 + 45 * i, 511, 44, { size: 19, color }));
    }
    panel(slide, 64, 513, 1152, 112, C.white);
    rect(slide, 1212, 513, 4, 112, C.teal);
    heading(slide, "مهارة جاهزة لفحص الجدول الأسبوعي", 391, 523, 803, { size: 22, h: 35 });
    text(slide, "CSV Workbench · OpenAI", 85, 530, 310, 32,
      { size: 17, color: C.teal, bold: true, align: "left" });
    text(slide, "تفحص أعمدة الجدول الأسبوعي المجمّع وتلخّص عدد الأسابيع وإجمالي الطلبات.",
      85, 560, 1108, 32, { size: 17 });
    text(slide, "أعاد المثال المحلي إجمالي التقرير؛ التحقق من الاستدعاء داخل Copilot قيد التوثيق.",
      85, 592, 1108, 29, { size: 15, color: C.muted });
  }

  // 21 — Instructions, skills and execution
  {
    const slide = page(deck, groups.engineering, "الإرشادات تضبط العمل وPython ينفّذه",
      "أربع طبقات مختلفة في تجربة تطوير بمساعدة الذكاء الاصطناعي");
    const panels = [
      ["السياق العام", "AGENTS.md", "يعرف هدف المشروع ومخطط البيانات ويحفظ الملفات الأصلية."],
      ["قواعد الجودة", "data-integrity.instructions.md\nstatistical-reporting.instructions.md",
        "سلامة الدمج ومنع التسرب. توثيق الأثر وفاصل الثقة."],
      ["إجراءات متخصصة", "Skills", "مطابقة العروض وفحص تذبذب الطلب عند السؤال ذي الصلة."],
      ["التنفيذ والتحقق", "Python    pytest", "تنتج الشيفرة الأرقام، وتقارن الاختبارات النتائج والمخرجات."],
    ];
    panels.forEach(([title, file, detail], i) => {
      const x = 661 - (i % 2) * 597, y = 199 + Math.floor(i / 2) * 206;
      panel(slide, x, y, 555, 184, i === 3 ? C.pale : C.white);
      heading(slide, title, x + 18, y + 15, 517, { size: 24 });
      text(slide, file, x + 19, y + 57, 515, 60, { size: 16, color: C.teal, bold: true, align: "left" });
      text(slide, detail, x + 17, y + 125, 520, 49, { size: 16 });
    });
  }

  // 22 — Test evidence
  {
    const slide = page(deck, groups.engineering, num(testCount) + " اختبارًا تحقق من التنفيذ",
      "تختبر المنهج والملفات الفعلية التي تعتمد عليها الأرقام");
    panel(slide, 813, 201, 403, 422, C.pale);
    metric(slide, num(testCount), "اختبارًا ناجحًا في مجموعة التحقق", 834, 236, 355,
      { size: 80, labelOffset: 121, valueHeight: 123 });
    text(slide, "تُراجع المجموعة صحة الحساب. أثر القرار يحتاج تجربة تشغيلية.", 834, 441, 354, 108,
      { size: 21 });
    stack(slide, [
      ["سلامة المصدر", "البصمات، مفاتيح الربط، وعدم مضاعفة السجلات."],
      ["سلامة الحساب", "المؤشرات، الأزواج، والتغطية والتذبذب."],
      ["سلامة الزمن", "الفواصل الزمنية وميزات الماضي قبل نقطة التوقع."],
      ["قابلية الإعادة", "تشغيل الدفتر ومطابقة الرسم القابل للتحرير للنتائج."],
    ], 64, 221, 718, { gap: 86, labelWidth: 171 });
    text(slide, "ساعد Codex في التطوير والتحقق وإعداد العرض. تفاصيل Copilot في الملحق.",
      64, 586, 719, 48, { size: 15, color: C.muted });
  }

  // 23 — Executive decision and professional positioning
  {
    const slide = deck.slides.add();
    slide.background.fill = C.dark;
    await picture(slide, "dispatch", 0, 0, 467, 720, "صورة توضيحية لتجهيز طلبيات قبل الإرسال");
    imageCaption(slide, 0, 688, 190);
    text(slide, "ابدؤوا بتجربة شراء أسبوعية", 514, 72, 702, 72, {
      size: 38, bold: true, color: C.white, name: "Title",
    });
    text(slide, "هدفها قياس الخطأ ومراجعة القرارات قبل التوسع", 516, 148, 699, 52,
      { size: 19, color: C.mint, name: "Subtitle" });
    stack(slide, [
      ["المشتريات والمخزون", "راجعوا مكونات أعلى 22 وجبة وتابعوا 14 وجبة متذبذبة."],
      ["التشغيل والإدارة", "عيّنوا مسؤولًا وقارنوا التوقع بالطلب الفعلي والحالات غير المعتادة."],
      ["التسويق", "اختبروا القناتين معًا بقياس الطلب الإضافي في تجربة مضبوطة."],
    ], 518, 230, 694, { gap: 86, labelWidth: 183, dark: true });
    rect(slide, 516, 503, 699, 1, C.darkRule);
    text(slide, "ما يبرهنه المشروع", 517, 525, 696, 38, { size: 17, color: C.mint, bold: true });
    text(slide, "تحويل سؤال تشغيلي إلى بيانات منظّمة وتحليل وتوقع قابلين للفحص، مع تطوير واختبار موثّقين.",
      518, 568, 694, 93, { size: 20, color: C.white });
  }

  // 24 — Actual notebook excerpts
  {
    const slide = page(deck, groups.appendix, "الدفتر يربط خطوات التنفيذ بالنتائج",
      "مقتطفات نصية من خلايا منفّذة في Jupyter Notebook");
    const snippets = [
      ["الدمج ومؤشرات الأداء", "merged, merge_audit = merge_historical(bundle)",
        ["merged, merge_audit", "weekly = ", "kpis = "]],
      ["قراءة مخرجات الزمن", 'temporal = metric("temporal_metrics")', ["temporal = ", "weekly_detail = "]],
    ];
    for (const [i, [label, find, prefixes]] of snippets.entries()) {
      const y = 202 + 184 * i;
      panel(slide, 61, y, 692, 158, C.dark);
      heading(slide, label, 78, y + 14, 656, { size: 18, color: C.mint });
      const cell = notebook.cells.find((row) => row.cell_type === "code" && row.source.join("").includes(find));
      if (!cell?.execution_count) throw new Error("Expected an executed notebook source cell.");
      const excerpt = cell.source.join("").split("\n").filter((line) => prefixes.some((prefix) => line.startsWith(prefix)));
      text(slide, excerpt.join("\n"), 78, y + 59, 656, 92, { size: 16, color: C.white, align: "left" });
    }
    stack(slide, [
      ["تهيئة وفحص", "مفاتيح، جودة، إجماليات."],
      ["تحليل", "الأسئلة الستة والرسوم."],
      ["الزمن والتوقع", "فجوات، نمذجة وتقييم."],
      ["قرارات", "مراجعة خيارات العمل."],
    ], 782, 212, 434, { gap: 89, labelWidth: 153 });
  }

  // 25 — Genuine discovery and visible trace
  {
    const slide = page(deck, groups.appendix, "ماذا تثبت أدلة Copilot؟",
      "لقطات أصلية من VS Code مع فصل المشاهدة عن إفادة المنفّذ");
    panel(slide, 63, 198, 554, 316, C.dark);
    panel(slide, 644, 198, 573, 316, C.dark);
    await evidence(slide, "02-instructions-discovery", 68, 204, 544, 304, "ظهور إرشادات المستودع في Copilot");
    await evidence(slide, "07-variability-skill-unrelated", 650, 204, 560, 304, "أثر طلب عام غير مرتبط بالتذبذب");
    heading(slide, "رصدنا ظهور التعليمات", 75, 520, 529, { size: 17 });
    heading(slide, "طلب عام دون استدعاء ظاهر لمهارة التذبذب", 655, 520, 548, { size: 17 });
    text(slide, "أكد المنفّذ الاستدعاء في الطلبين المتخصصين وقراءة القواعد. اختبار العروض غير المرتبط مؤقت. إدراج AGENTS.md في سياق الطلب ولقطة Find Skills الأصلية غير متحققين.",
      75, 564, 1125, 79, { size: 16 });
  }

  // 26 — Exact test prompts and an original response
  {
    const slide = page(deck, groups.appendix, "أربعة طلبات تختبر توجيه المهارتين",
      "النصوص الأصلية مع مثال موثق للاستجابة");
    panel(slide, 61, 199, 385, 434, C.dark);
    await evidence(slide, "04.1-promotion-skill-relevant", 70, 207, 367, 416, "رد Copilot على سؤال العروض المتخصص");
    const prompts = [
      ["العروض، مرتبط", "Compare email, homepage, and combined promotions within the same center-meal pairs. Report uplift, a suitable statistical test, effect size, confidence interval, and limitations. Use existing repository results without modifying any files."],
      ["العروض، غير مرتبط", "Explain how to create a Python virtual environment and install the project requirements. Do not execute commands or modify files."],
      ["التذبذب، مرتبط", "Which meals combine high total demand with high week-to-week variability, and what should inventory planners monitor? Use existing repository results without modifying any files."],
      ["التذبذب، غير مرتبط", "Summarize the README installation commands in two sentences."],
    ];
    prompts.forEach(([label, prompt], i) => {
      const y = 209 + 106 * i;
      rect(slide, 470, y - 7, 745, 1, C.line);
      heading(slide, label, 471, y, 746, { size: 16, color: C.teal, h: 29 });
      text(slide, prompt, 470, y + 31, 744, 70, { size: 15, align: "left" });
    });
  }

  // 27 — Original fold-level MAEs
  {
    const slide = page(deck, groups.appendix, "تحسن التوقع في نوافذ التطوير الثلاث",
      "متوسط الخطأ المطلق بالطلبات على السجلات نفسها داخل كل نافذة");
    const cols = [[959, 252], [741, 202], [511, 207], [290, 204], [67, 208]];
    const titles = ["أسابيع التحقق", "السجلات", "الأسبوع السابق", "التعزيز الأصلي", "التعزيز الموسّع"];
    panel(slide, 62, 201, 1155, 58, C.dark);
    titles.forEach((label, i) =>
      heading(slide, label, cols[i][0], 214, cols[i][1], { size: 18, color: C.white, align: "center" }));
    backtests.forEach((row, i) => {
      const y = 263 + 74 * i;
      panel(slide, 63, y, 1153, 69, row.split === "holdout" ? C.pale : C.white);
      [range(row.first_forecast_week, row.last_forecast_week), num(row.rows),
        num(row.previous_week_mae, 2), num(row.existing_model_mae, 2), num(row.extended_model_mae, 2)]
        .forEach((value, j) => text(slide, value, cols[j][0], y + 17, cols[j][1], 42, {
          size: 20, bold: j === 4, color: j === 4 ? C.teal : C.ink, align: "center",
        }));
    });
    text(slide, "نوافذ التطوير سبقت الأسابيع 136 إلى 145. التوقعات داخل كل نافذة تكرارية.",
      66, 592, 1148, 43, { size: 17, color: C.muted });
  }
  if (deck.slides.items.length !== SLIDE_COUNT) throw new Error("Unexpected slide count.");
  return sources;
}

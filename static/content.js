import { copy, languages } from "./copy.js";
import { approved, dateLabel, dateNode, displayLabel, element, json, labelledData, list, officialLink, pathPart, present, read, route } from "./common.js";

const sections = new Map([
  ["overview", "overview"], ["business", "overview"], ["company", "overview"],
  ["business_overview", "overview"],
  ["offer", "issue"], ["issue", "issue"], ["issue_structure", "issue"], ["offer_structure", "issue"], ["offer_for_sale_proceeds", "issue"],
  ["proceeds", "proceeds"], ["use_of_proceeds", "proceeds"], ["objects_of_the_offer", "proceeds"], ["allocation", "proceeds"], ["issuer_proceeds", "proceeds"], ["deployment_schedule", "proceeds"], ["deployment_conditions", "proceeds"],
  ["financials", "financials"], ["financial", "financials"], ["debt", "financials"], ["consolidated_borrowings", "financials"], ["borrowings_breakdown", "financials"], ["consolidation_eliminations", "financials"],
  ["risk", "risks"], ["risks", "risks"], ["risk_factors", "risks"], ["promoter", "risks"], ["promoters", "risks"],
  ["promoter_status", "risks"], ["profitability", "risks"], ["delivery_network", "risks"], ["dark_store_operations", "risks"], ["competition", "risks"], ["deployment_risk", "risks"],
]);

const topicTitles = {
  overview: { en: "At a glance", hi: "एक नज़र में", hinglish: "Ek nazar mein" },
  business: { en: "Business", hi: "कारोबार", hinglish: "Business" },
  business_overview: { en: "Business overview", hi: "कारोबार का परिचय", hinglish: "Business overview" },
  offer_structure: { en: "Offer structure", hi: "इश्यू की बनावट", hinglish: "Offer structure" },
  offer_for_sale_proceeds: { en: "Offer for Sale proceeds", hi: "ऑफर फॉर सेल की रकम", hinglish: "OFS proceeds" },
  issuer_proceeds: { en: "Fresh issue proceeds", hi: "नए इश्यू से मिली रकम", hinglish: "Fresh issue proceeds" },
  deployment_schedule: { en: "Planned use of proceeds", hi: "रकम के इस्तेमाल की योजना", hinglish: "Planned use of proceeds" },
  deployment_conditions: { en: "Limits and conditions", hi: "सीमाएं और शर्तें", hinglish: "Limits and conditions" },
  consolidated_borrowings: { en: "Consolidated borrowings", hi: "समेकित उधार", hinglish: "Consolidated borrowings" },
  borrowings_breakdown: { en: "Borrowings by entity", hi: "इकाई के अनुसार उधार", hinglish: "Borrowings by entity" },
  consolidation_eliminations: { en: "Intra-group deposits", hi: "समूह के भीतर जमा", hinglish: "Intra-group deposits" },
  promoter_status: { en: "Promoter disclosure", hi: "प्रमोटर संबंधी खुलासा", hinglish: "Promoter disclosure" },
  profitability: { en: "Losses and cash flow", hi: "नुकसान और नकदी प्रवाह", hinglish: "Losses and cash flow" },
  delivery_network: { en: "Delivery partners", hi: "डिलीवरी पार्टनर", hinglish: "Delivery partners" },
  dark_store_operations: { en: "Dark Store operations", hi: "डार्क स्टोर संचालन", hinglish: "Dark Store operations" },
  competition: { en: "Competition", hi: "प्रतिस्पर्धा", hinglish: "Competition" },
  deployment_risk: { en: "Deployment risks", hi: "रकम खर्च करने के जोखिम", hinglish: "Deployment risks" },
  promoters: { en: "Promoters", hi: "प्रवर्तक", hinglish: "Promoters" },
  risks: { en: "Risk factors", hi: "जोखिम के कारक", hinglish: "Risk factors" },
  debt: { en: "Borrowings", hi: "उधार", hinglish: "Borrowings" },
};

function topicKey(topic) {
  return String(topic ?? "").toLowerCase().trim().replace(/[ -]+/g, "_");
}

function sectionFor(topic) {
  return sections.get(topicKey(topic)) || "additional";
}

function factSection(fact) {
  const metric = topicKey(fact.metric);
  if (/(^promoter|^risk)/.test(metric)) return "risks";
  if (/(^business|^company)/.test(metric)) return "overview";
  if (/(allocation|deployment|utilisation|utilization|^objects_|net_proceeds|repayment|prepayment)/.test(metric)) return "proceeds";
  if (/(fresh_issue|offer_for_sale|offer_|price_band|^lot_size|^face_value|total_issue|employee_)/.test(metric)) return "issue";
  if (/(^debt|borrowings|facilities|deposits|revenue|profit|loss|income|expenses|ebitda|assets|liabilit|cash_flow)/.test(metric)) return "financials";
  return "additional";
}

export function renderDisclosures(payload, locale, evidence) {
  const allSummaries = list(payload.summaries).filter(approved);
  const summaries = allSummaries.filter((record) => record.locale === locale);
  const facts = list(payload.facts).filter(approved);
  const sectionLinks = new Map();
  for (const summary of allSummaries) {
    const section = sectionFor(summary.topic);
    for (const factId of list(summary.fact_ids)) {
      const existing = sectionLinks.get(factId);
      if (!existing && section !== "overview" && section !== "additional") sectionLinks.set(factId, section);
    }
  }

  for (const region of document.querySelectorAll("[data-topic]")) {
    const section = region.dataset.topic;
    const sectionCopy = summaries.filter((summary) => sectionFor(summary.topic) === section);
    const figures = facts.filter((fact) => (sectionLinks.get(fact.id) || factSection(fact)) === section);
    const pieces = sectionCopy.map((summary) => summaryView(summary, sectionCopy.length > 1 || section === "additional", locale, evidence));
    if (figures.length) {
      if (!sectionCopy.length && locale !== "en") pieces.push(element("p", copy("localizedEmpty", locale), "empty-copy"));
      if (section === "issue") {
        const offerMix = offerMixView(facts, locale, evidence);
        if (offerMix) pieces.push(offerMix);
      }
      const schedule = figures.filter((fact) => fact.metric === "scheduled_allocation_amount");
      const main = figures.filter((fact) => fact.metric !== "scheduled_allocation_amount");
      if (main.length) pieces.push(factList(main, locale, evidence));
      if (schedule.length) {
        const scheduleBlock = element("details", null, "schedule");
        scheduleBlock.append(element("summary", copy("deploymentSchedule", locale)), factList(schedule, locale, evidence));
        pieces.push(scheduleBlock);
      }
    }
    if (!pieces.length) pieces.push(element("p", copy("coverageEmpty", locale), "empty-copy"));
    region.replaceChildren(...pieces);
    if (section === "additional") read("additional").hidden = !sectionCopy.length && !figures.length;
  }

  renderFilings(payload.documents, locale);
  const glossary = read("glossary");
  const terms = termsView(payload.terms, locale, evidence);
  glossary.hidden = !terms;
  read("glossary-list").replaceChildren();
  if (terms) read("glossary-list").append(terms);
}

function offerMixView(facts, locale, evidence) {
  const approvedFacts = list(facts).filter(approved);
  const amount = (metric) => approvedFacts.find((fact) => fact.metric === metric && Number.isFinite(Number(fact.value)) && Number(fact.value) > 0);
  const fresh = amount("gross_fresh_issue_proceeds");
  const ofs = amount("offer_for_sale_amount");
  const total = amount("total_offer_amount");
  if (!fresh || !ofs || !total) return null;

  const freshAmount = Number(fresh.value);
  const ofsAmount = Number(ofs.value);
  const totalAmount = Number(total.value);
  const componentTotal = freshAmount + ofsAmount;
  if (Math.abs(componentTotal - totalAmount) > Math.max(0.02, totalAmount * 0.00001)) return null;

  const freshShare = freshAmount / componentTotal;
  const freshPercent = freshShare * 100;
  const ofsPercent = 100 - freshPercent;
  const format = new Intl.NumberFormat(locale === "hi" ? "hi-IN" : "en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const formatAmount = (fact) => "≈ ₹" + format.format(Number(fact.value) / 10) + " " + copy("croreUnit", locale);
  const formatPercent = (value) => format.format(value) + "%";

  const figure = element("figure", null, "offer-mix");
  const caption = element("figcaption", null, "offer-mix-caption");
  const heading = element("h3", copy("offerMix", locale));
  heading.id = "offer-mix-heading";
  caption.append(heading);
  const totalLabel = element("span", copy("totalOffer", locale));
  const totalValue = element("strong", formatAmount(total));
  const totalBlock = element("div", null, "offer-mix-total");
  totalBlock.append(totalLabel, totalValue);
  caption.append(totalBlock);
  figure.append(caption);

  const bar = element("div", null, "offer-mix-bar");
  bar.setAttribute("aria-hidden", "true");
  const freshSegment = element("span", null, "offer-mix-segment offer-mix-fresh");
  freshSegment.style.flexBasis = `${freshShare * 100}%`;
  const ofsSegment = element("span", null, "offer-mix-segment offer-mix-ofs");
  ofsSegment.style.flexBasis = `${(1 - freshShare) * 100}%`;
  bar.append(freshSegment, ofsSegment);
  figure.append(bar);

  const legend = element("ul", null, "offer-mix-legend");
  const entries = [
    { fact: fresh, label: copy("freshIssueLabel", locale), percent: freshPercent, swatch: "offer-mix-swatch-fresh" },
    { fact: ofs, label: copy("offerForSaleLabel", locale), percent: ofsPercent, swatch: "offer-mix-swatch-ofs" },
  ];
  for (const entry of entries) {
    const row = element("li");
    const label = element("span", entry.label, "offer-mix-label");
    label.lang = languages[locale];
    const swatch = element("span", null, `offer-mix-swatch ${entry.swatch}`);
    swatch.setAttribute("aria-hidden", "true");
    const share = element("strong", formatPercent(entry.percent), "offer-mix-share");
    const value = element("span", formatAmount(entry.fact), "offer-mix-value");
    value.lang = languages[locale];
    row.append(swatch, label, share, value);
    const sources = evidence.sourceList(entry.fact.source_passage_ids, locale);
    if (sources) row.append(sources);
    legend.append(row);
  }
  figure.append(legend);
  return figure;
}

function summaryView(summary, showTopic, locale, evidence) {
  const block = element("div", null, "summary");
  if (showTopic && summary.topic) {
    const label = topicTitles[topicKey(summary.topic)]?.[locale] ?? displayLabel(summary.topic);
    block.append(element("h3", label));
  }
  const description = element("p", summary.text);
  description.lang = languages[summary.locale];
  block.append(description);
  const citations = evidence.sourceList(summary.source_passage_ids, locale);
  if (citations) block.append(citations);
  return block;
}

export function factList(facts, locale, evidence) {
  const figures = list(facts).filter(approved);
  if (!figures.length) return null;
  const table = element("div", null, "metric-list");
  for (const fact of figures) {
    const row = element("div", null, "metric-row");
    const description = element("div");
    const isAllocation = ["allocation_amount", "allocation_subtotal", "allocation_total", "scheduled_allocation_amount", "deployment_cap"].includes(fact.metric);
    const hasValue = present(fact.value);
    const name = isAllocation && fact.note ? fact.note : displayLabel(fact.metric);
    const label = element("p", name, "metric-name");
    label.lang = "en";
    description.append(label);
    const context = labelledData([
      [copy("metricSubject", locale), fact.subject],
      [copy("metricBasis", locale), displayLabel(fact.basis)],
      [copy("metricPeriod", locale), fact.period_end && dateNode(fact.period_end, locale)],
    ], "metric-context");
    if (context) description.append(context);

    row.append(description);
    if (hasValue) {
      const headline = fact.display_value ? (fact.display_approximate ? "≈ " : "") + fact.display_value : fact.value;
      const value = element("p", headline, "metric-value");
      value.lang = "en";
      const raw = [fact.display_value ? fact.value : null, fact.raw_unit || fact.currency].filter(Boolean);
      if (raw.length) value.append(element("small", raw.join(" ")));
      row.append(value);
    } else {
      row.classList.add("metric-qualitative");
      if (!fact.note) row.append(element("span", copy("valueEmpty", locale), "empty-copy"));
    }
    const note = [isAllocation ? displayLabel(fact.metric) : null, displayLabel(fact.qualifier), isAllocation ? null : fact.note].filter(Boolean).join(" · ");
    if (note) {
      const noteText = element("p", note, "metric-note");
      noteText.lang = "en";
      row.append(noteText);
    }
    const sources = evidence.sourceList(fact.source_passage_ids, locale);
    if (sources) row.append(sources);
    table.append(row);
  }
  return table;
}

function renderFilings(documents, locale) {
  const destination = read("filing-list");
  const filings = [...list(documents)].sort((a, b) => String(b.date ?? "").localeCompare(String(a.date ?? "")));
  if (!filings.length) {
    destination.replaceChildren(element("p", copy("filingEmpty", locale), "empty-copy"));
    return;
  }
  const rows = element("ul", null, "filing-list");
  for (const filing of filings) {
    const row = element("li", null, "filing-row");
    const text = element("div");
    text.append(element("p", filing.title || filing.type, "filing-title"));
    const meta = [filing.type, dateLabel(filing.date, locale)];
    if (filing.page_count) meta.push(filing.page_count + " " + copy("pageCount", locale));
    text.append(element("p", meta.filter(Boolean).join(" · "), "filing-meta"));
    row.append(text);
    const actions = element("div", null, "filing-actions");
    const pdf = officialLink(copy("openPDF", locale), filing.pdf_url);
    const record = officialLink(copy("filingListing", locale), filing.listing_url);
    if (pdf) actions.append(pdf);
    if (record) actions.append(record);
    if (actions.childElementCount) row.append(actions);
    rows.append(row);
  }
  destination.replaceChildren(rows);
}

export function termsView(records, locale, evidence) {
  const container = element("div", null, "glossary-list");
  for (const entry of list(records)) {
    const id = typeof entry === "string" ? entry : entry?.id;
    if (!id || (entry?.review_status && !approved(entry))) continue;
    const item = element("details", null, "glossary-item");
    item.append(element("summary", entry.label || displayLabel(id)));
    const body = element("div", null, "glossary-body");
    item.append(body);
    if (approved(entry) && entry.locale === locale && entry.definition) {
      renderTerm(body, entry, locale, evidence);
    } else {
      let ready = false;
      let pending = false;
      item.addEventListener("toggle", async () => {
        if (!item.open || ready || pending) return;
        pending = true;
        body.replaceChildren(element("p", copy("loadingLocale", locale), "muted-copy"));
        try {
          const response = await json(route("/api/terms/" + pathPart(id), locale));
          if (!approved(response.term) || response.term.locale !== locale || !response.term.definition) throw new Error("Term unavailable");
          renderTerm(body, response.term, locale, evidence);
          ready = true;
        } catch {
          body.replaceChildren(element("p", copy("termUnavailable", locale), "empty-copy"));
        } finally {
          pending = false;
        }
      });
    }
    container.append(item);
  }
  return container.childElementCount ? container : null;
}

function renderTerm(body, term, locale, evidence) {
  const definition = element("p", term.definition);
  definition.lang = languages[term.locale];
  body.replaceChildren(definition);
  if (term.example) {
    const example = element("p", null, "muted-copy");
    example.append(element("strong", copy("example", locale)), " · ", term.example);
    body.append(example);
  }
  const link = evidence.sourceList(term.source_passage_ids, locale);
  if (link) body.append(link);
}

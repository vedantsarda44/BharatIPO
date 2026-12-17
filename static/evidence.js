import { copy, languages } from "./copy.js";
import { action, dateNode, element, json, labelledData, list, officialLink, pathPart, read, status } from "./common.js";

export function createEvidence(currentLocale) {
  const panel = read("evidence-panel");
  const heading = read("panel-heading");
  const empty = read("rail-empty");
  const closeControl = read("evidence-close");
  const body = read("panel-body");
  const notice = read("panel-status");
  const rail = read("rail-destination");
  const dialog = read("evidence-dialog");
  const dialogDestination = read("dialog-destination");
  const compact = window.matchMedia("(max-width: 58rem)");
  let passageId = null;
  let origin = null;
  let request = null;
  let result = null;

  function place() {
    if (compact.matches) {
      dialogDestination.append(panel);
      if (!dialog.open) dialog.showModal();
    } else {
      rail.append(panel);
      if (dialog.open) dialog.close();
    }
    heading.focus();
  }

  function markSources() {
    document.querySelectorAll("[data-passage-id]").forEach((control) => {
      if (control.dataset.passageId === passageId) control.setAttribute("aria-current", "true");
      else control.removeAttribute("aria-current");
    });
  }

  function close() {
    const lastId = passageId;
    request?.abort();
    panel.hidden = true;
    empty.hidden = false;
    if (dialog.open) dialog.close();
    passageId = null;
    result = null;
    body.replaceChildren();
    notice.textContent = "";
    markSources();
    const replacement = [...document.querySelectorAll("[data-passage-id]")].find((node) => node.dataset.passageId === lastId);
    (origin?.isConnected ? origin : replacement)?.focus();
  }
  closeControl.addEventListener("click", close);
  dialog.addEventListener("cancel", (event) => { event.preventDefault(); close(); });
  panel.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.preventDefault(); close(); }
  });
  compact.addEventListener("change", () => { if (!panel.hidden) place(); });

  async function open(id, control) {
    request?.abort();
    const controller = new AbortController();
    request = controller;
    passageId = id;
    origin = control;
    result = { state: "loading" };
    panel.hidden = false;
    empty.hidden = true;
    markSources();
    place();
    render();
    try {
      const record = await json("/api/evidence/" + pathPart(id), { signal: controller.signal });
      if (controller.signal.aborted) return;
      if (record.passage?.review_status !== "approved" || !record.document) throw new Error("Evidence unavailable");
      result = { state: "ready", record };
    } catch {
      if (controller.signal.aborted) return;
      result = { state: "error" };
    }
    render();
  }

  function render() {
    if (!result) return;
    const locale = currentLocale();
    if (result.state === "loading") {
      status(notice, copy("evidenceLoad", locale));
      body.replaceChildren(element("p", copy("evidenceLoad", locale), "muted-copy"));
    }
    if (result.state === "error") {
      status(notice, copy("evidenceError", locale), true);
      body.replaceChildren(element("p", copy("evidenceError", locale), "inline-status"));
      body.append(action(copy("retry", locale), () => open(passageId, origin)));
    }
    if (result.state === "ready") {
      status(notice, copy("evidenceReady", locale));
      body.replaceChildren(passageView(result.record, locale));
    }
  }

  function sourceList(records, locale) {
    const group = element("div", null, "source-list");
    const seen = new Set();
    for (const ref of list(records)) {
      const id = typeof ref === "string" ? ref : ref?.passage_id;
      if (!id || seen.has(id)) continue;
      seen.add(id);
      const page = ref.pdf_page ? copy("pdfPage", locale) + " " + ref.pdf_page : "";
      const title = page || copy("source", locale) + " " + seen.size;
      const button = action(title, (event) => open(id, event.currentTarget), "source-button");
      button.dataset.passageId = id;
      button.setAttribute("aria-controls", panel.id);
      button.setAttribute("aria-label", [copy("openSource", locale), title, ref.title, ref.section].filter(Boolean).join(" · "));
      if (id === passageId) button.setAttribute("aria-current", "true");
      group.append(button);
    }
    return group.childElementCount ? group : null;
  }

  return { sourceList, rerender: render };
}

function passageView({ passage, document }, locale) {
  const view = element("div");
  if (passage.section) view.append(element("p", passage.section, "passage-section"));
  if (document.title) view.append(element("p", document.title, "passage-origin"));

  const particulars = labelledData([
    [copy("evidenceDate", locale), document.date && dateNode(document.date, locale)],
    [copy("evidenceVersion", locale), document.type],
    [copy("printedPage", locale), passage.printed_page],
    [copy("pdfPage", locale), passage.pdf_page],
    [copy("metricSubject", locale), passage.subject],
    [copy("metricBasis", locale), passage.basis],
    [copy("metricPeriod", locale), passage.period_end && dateNode(passage.period_end, locale)],
  ], "evidence-fields");
  if (particulars) view.append(particulars);

  const isParaphrase = passage.kind === "paraphrase" || /^\s*\[?(?:reviewed |source |search )?paraphrase/i.test(passage.text);
  view.append(element("p", copy(isParaphrase ? "paraphrase" : "evidenceText", locale), "evidence-kind"));
  const text = element("p", passage.text, "passage-text");
  if (passage.language) text.lang = languages[passage.language] || passage.language;
  view.append(text);

  const links = element("div", null, "panel-links");
  const pdfLabel = passage.pdf_page ? copy("openPDFPage", locale) + " " + passage.pdf_page : copy("openPDF", locale);
  const pdf = officialLink(pdfLabel, document.pdf_url, passage.pdf_page);
  const listing = officialLink(copy("filingListing", locale), document.listing_url);
  if (pdf) links.append(pdf);
  if (listing) links.append(listing);
  if (links.childElementCount) view.append(links);
  return view;
}

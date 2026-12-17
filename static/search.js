import { copy, languages } from "./copy.js";
import { action, approved, badge, element, json, list, read, status, unique } from "./common.js";
import { factList, termsView } from "./content.js";

const QUESTION_LIMIT = 400;
const HISTORY_LIMIT = 4;

export function createAsk(endpoint, currentLocale, evidence) {
  const form = read("ask-form");
  const input = read("question");
  const counter = read("question-count");
  const submit = read("ask-submit");
  const semantic = read("semantic-option");
  const keyword = form.elements.mode[0];
  const help = read("mode-help");
  const notice = read("ask-status");
  const transcript = read("transcript");
  const rows = read("turns");
  const clear = read("clear-transcript");
  const turns = [];
  let readiness;
  let pending = false;
  let message = "";

  function countCharacters() {
    return [...input.value].length;
  }

  function canSearch() {
    return readiness?.reader !== false;
  }

  function renderControls() {
    const locale = currentLocale();
    semantic.disabled = !canSearch() || readiness?.semantic !== true;
    keyword.disabled = !canSearch();
    if (semantic.disabled && semantic.checked) keyword.checked = true;
    let hint = "keywordOnly";
    if (!canSearch()) hint = "sourceOnlyHelp";
    else if (semantic.checked) hint = readiness.calibrated_answers === false ? "semanticEvidenceOnly" : "semanticHelp";
    else if (!semantic.disabled) hint = "keywordHelp";
    help.textContent = copy(hint, locale);

    const length = countCharacters();
    const invalid = length > QUESTION_LIMIT;
    counter.textContent = length + " / " + QUESTION_LIMIT + (invalid ? " · " + copy("questionLong", locale) : "");
    counter.dataset.error = String(invalid);
    input.setAttribute("aria-invalid", String(invalid));
    input.readOnly = pending;
    input.disabled = !canSearch();
    submit.disabled = invalid || pending || !canSearch();
    clear.disabled = pending;
    const failed = ["searchError", "questionEmpty", "invalidQuestion", "searchModeError", "historyError"].includes(message);
    status(notice, message ? copy(message, locale) : "", failed);
  }

  function renderTurns() {
    const locale = currentLocale();
    transcript.hidden = !turns.length;
    rows.replaceChildren(...turns.map((turn) => turnView(turn, locale, evidence, (choice) => {
      input.value = choice.label;
      message = "";
      renderControls();
      input.focus();
    })));
  }

  input.addEventListener("input", () => {
    message = "";
    renderControls();
  });
  form.elements.mode.forEach((radio) => radio.addEventListener("change", renderControls));
  clear.addEventListener("click", () => {
    turns.length = 0;
    message = "cleared";
    renderTurns();
    renderControls();
    input.focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (pending || !canSearch() || countCharacters() > QUESTION_LIMIT) return;
    const question = input.value.trim();
    if (!question) {
      message = "questionEmpty";
      renderControls();
      input.focus();
      return;
    }
    if (!/[\p{L}\p{N}]/u.test(question)) {
      message = "invalidQuestion";
      renderControls();
      input.focus();
      return;
    }
    const locale = currentLocale();
    const mode = form.elements.mode.value;
    pending = true;
    message = "searching";
    renderControls();

    try {
      const result = await json(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          locale,
          mode,
          history: turns.map(historyItem),
        }),
      });
      turns.push({ question, locale, result });
      if (turns.length > HISTORY_LIMIT) turns.shift();
      input.value = "";
      message = "askReady";
      renderTurns();
      if ([document.body, submit].includes(document.activeElement)) rows.lastElementChild?.focus();
    } catch (error) {
      const help = {
        invalid_or_cross_ipo_history: "historyError",
        semantic_index_not_ready: "searchModeError",
        invalid_request: "invalidQuestion",
      };
      message = help[error.code] || "searchError";
    } finally {
      pending = false;
      renderControls();
    }
  });

  function setReadiness(value) {
    readiness = value;
    renderControls();
    renderTurns();
  }

  return { setReadiness };
}

function historyItem({ question, result }) {
  const related = list(result.related_passages);
  const citations = list(result.citations);
  const evidenceIds = unique([
    ...citations.map((citation) => citation.passage_id),
    ...list(result.answer?.passage_ids),
    ...list(result.localized_copy?.source_passage_ids),
    ...related.map((item) => item.passage_id || item.citation?.passage_id),
  ].filter(Boolean));
  return {
    question,
    topic: (related[0]?.topic || "unknown").slice(0, 80),
    evidence_ids: evidenceIds.slice(0, 5),
  };
}

function turnView({ question, locale: askedIn, result }, locale, evidence, onChoice) {
  const row = element("li", null, "turn");
  row.tabIndex = -1;
  const prompt = element("p", question, "turn-question");
  prompt.lang = languages[askedIn];
  const body = element("div", null, "turn-result");
  row.append(prompt, body);
  const tags = element("div", null, "chip-list");
  const mode = ["semantic", "keyword"].includes(result.mode) ? result.mode : "sourceOnly";
  tags.append(badge(copy(mode, locale)));
  tags.append(badge(copy(result.outcome, locale), ["abstain", "clarify", "refused"].includes(result.outcome)));
  if (Number.isInteger(result.call_count)) tags.append(badge(copy("embeddingCalls", locale) + " · " + result.call_count));
  body.append(tags);
  const explanations = {
    historical_data_cannot_answer_current_debt: "historicalDebt",
    reviewed_copy_unavailable: "reviewedCopyUnavailable",
    retrieval_policy_not_calibrated_or_match_ambiguous: "relatedSearchOnly",
    investment_advice_out_of_scope: "refusedAdvice",
  };
  const reason = explanations[result.reason];

  const localized = approved(result.localized_copy) && result.localized_copy.locale === askedIn ? result.localized_copy : null;
  if (localized?.text) {
    const text = element("p", localized.text, "turn-text");
    text.lang = languages[localized.locale];
    body.append(text);
  } else if (result.answer?.text) {
    if (askedIn !== "en") body.append(element("p", copy("englishAnswer", locale), "result-subheading"));
    const text = element("p", result.answer.text, "turn-text");
    text.lang = "en";
    body.append(text);
  } else {
    const fallback = reason || { abstain: "abstainDefault", refused: "refusedDefault" }[result.outcome];
    if (fallback) body.append(element("p", copy(fallback, locale), "turn-text"));
  }

  if (result.outcome === "clarify") {
    const prompt = element("p", result.clarification?.question || copy("clarificationDefault", locale), "turn-text");
    if (result.clarification?.question) prompt.lang = languages[askedIn];
    body.append(prompt);
    const choices = element("div", null, "clarification-choices");
    for (const choice of list(result.clarification?.choices)) {
      if (choice?.label) choices.append(action(choice.label, () => onChoice(choice)));
    }
    if (choices.childElementCount) body.append(choices);
  }

  const directCitations = list(result.citations);
  const citations = [
    ...directCitations,
    ...list(localized?.source_passage_ids),
    ...list(result.answer?.passage_ids),
  ];
  const sources = evidence.sourceList(citations, locale);
  if (sources) body.append(sources);

  const facts = factList(result.facts, locale, evidence);
  if (facts) body.append(facts);

  const related = element("ul", null, "related-list");
  for (const passage of list(result.related_passages)) {
    const item = element("li", null, "related-item");
    if (passage.section) item.append(element("strong", passage.section));
    if (passage.snippet) {
      const text = passage.snippet;
      const snippet = element("p", [...text].length >= 420 ? text.trimEnd() + "…" : text);
      if (passage.language) snippet.lang = languages[passage.language] || passage.language;
      item.append(snippet);
    }
    const reference = passage.citation || directCitations.find((item) => item.passage_id === passage.passage_id) || passage.passage_id;
    const link = evidence.sourceList([reference], locale);
    if (link) item.append(link);
    if (item.childElementCount) related.append(item);
  }
  if (related.childElementCount) {
    if (result.outcome !== "related_evidence") body.append(element("p", copy("related_evidence", locale), "result-subheading"));
    body.append(related);
  }

  const terms = termsView(result.terms, askedIn, evidence);
  if (terms) body.append(terms);
  return row;
}

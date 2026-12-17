import { copy, languages } from "./copy.js";
import { badge, element, json, list, pathPart, read, route, status, updateChrome } from "./common.js";
import { startWorkspace } from "./workspace.js";

const data = read("reader-data");
const initial = data ? JSON.parse(data.textContent) : null;
const urlLocale = new URLSearchParams(location.search).get("locale");
const page = document.body.dataset.page;
const preferred = page === "explorer" ? urlLocale : document.body.dataset.locale;
const locale = Object.hasOwn(languages, preferred) ? preferred : "en";

if (page === "explorer") startExplorer(initial, locale);
if (page === "workspace") startWorkspace(initial, locale);

function startExplorer(bootstrap, initialLocale) {
  const results = read("issuer-list");
  const notice = read("explorer-status");
  const searchField = read("issuer-search-field");
  const search = read("issuer-search");
  let locale = initialLocale;
  let issuers = list(bootstrap?.items);
  let state = bootstrap ? "ready" : "loading";
  search.addEventListener("input", render);

  function render() {
    const utterance = search.value.trim().toLocaleLowerCase();
    const matches = issuers.filter((issuer) => {
      const content = [issuer.name, issuer.id, ...list(issuer.coverage)].join(" ").toLocaleLowerCase();
      return content.includes(utterance);
    });
    results.replaceChildren(...matches.map((issuer) => issuerCard(issuer, locale)));
    searchField.hidden = !issuers.length;

    if (state === "loading") status(notice, copy("issuerLoad", locale));
    else if (state === "error") status(notice, copy("issuerError", locale), true);
    else if (!issuers.length) status(notice, copy("issuerEmpty", locale));
    else status(notice, matches.length ? "" : copy("issuerNoMatch", locale));
  }

  async function load() {
    state = "loading";
    render();
    try {
      const result = await json("/api/ipos");
      issuers = list(result.items);
      state = "ready";
    } catch {
      state = "error";
    }
    render();
    if (state === "error") {
      const retry = element("button", copy("retry", locale), "text-button");
      retry.type = "button";
      retry.addEventListener("click", load);
      notice.append(" ", retry);
    }
  }

  document.querySelectorAll("[data-locale-choice]").forEach((button) => {
    button.addEventListener("click", () => {
      locale = button.dataset.localeChoice;
      updateChrome(locale);
      if (state === "error") load();
      else render();
    });
  });
  updateChrome(locale);
  if (bootstrap) render();
  else load();
}

function issuerCard(issuer, locale) {
  const item = element("li");
  const link = element("a", null, "issuer-card");
  link.href = route("/ipo/" + pathPart(issuer.id), locale);
  const mark = element("span", [...issuer.name][0], "issuer-monogram");
  mark.setAttribute("aria-hidden", "true");
  const main = element("div", null, "issuer-card-main");
  main.append(element("h3", issuer.name));
  const coverage = list(issuer.coverage);
  if (coverage.length) {
    const chips = element("div", null, "chip-list");
    chips.append(...coverage.map((topic) => badge(topic)));
    main.append(chips);
  }

  const affordance = element("div", null, "issuer-card-action");
  if (issuer.issuer_status === "historical") affordance.append(badge(copy("historical", locale), true));
  if (issuer.issuer_status === "unknown") affordance.append(badge(copy("unknownStatus", locale), true));
  const arrow = element("span", "↗", "card-arrow");
  arrow.setAttribute("aria-hidden", "true");
  affordance.append(element("span", copy("openFiling", locale), "open-label"), arrow);
  link.append(mark, main, affordance);
  item.append(link);
  return item;
}

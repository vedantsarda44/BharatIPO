import { copy } from "./copy.js";
import { action, badge, dateNode, element, json, list, pathPart, read, status, updateChrome } from "./common.js";
import { renderDisclosures } from "./content.js";
import { createEvidence } from "./evidence.js";
import { createAsk } from "./search.js";

export function startWorkspace(bootstrap, initialLocale) {
  const root = read("main");
  const notice = read("reader-status");
  const issuerId = root.dataset.ipoId || bootstrap?.ipo?.id;
  if (!issuerId) return;
  const endpoint = "/api/ipos/" + pathPart(issuerId);
  let locale = initialLocale;
  let payload = bootstrap;
  let localeRequest = null;
  const currentLocale = () => locale;
  const evidence = createEvidence(currentLocale);
  const ask = createAsk(endpoint + "/ask", currentLocale, evidence);
  const ready = bootstrap?.readiness;

  function render() {
    updateChrome(locale);
    if (payload?.ipo) {
      const { ipo } = payload;
      document.title = ipo.name + " · BharatIPO";
      read("issuer-heading").textContent = ipo.name;
      read("issuer-crumb").textContent = ipo.name;
      const meta = read("issuer-meta");
      meta.replaceChildren(badge(copy(ipo.issuer_status === "historical" ? "historicalOffer" : "unknownStatus", locale), true));
      const lastDate = list(payload.documents).map((doc) => doc.date).filter(Boolean).sort().at(-1);
      if (lastDate) {
        const latest = element("span");
        latest.append(copy("latestFiling", locale) + " · ", dateNode(lastDate, locale));
        meta.append(latest);
      }
      renderDisclosures(payload, locale, evidence);
    }
    evidence.rerender();
    ask.setReadiness(ready);
  }

  async function load(next) {
    localeRequest?.abort();
    if (next === locale && payload) {
      status(notice);
      return;
    }
    const request = new AbortController();
    localeRequest = request;
    const switchOnly = Boolean(payload);
    const key = switchOnly ? "localeError" : "workspaceError";
    status(notice, copy("loadingLocale", locale));
    try {
      const loaded = await json(endpoint + "?locale=" + pathPart(next), { signal: request.signal });
      if (request.signal.aborted) return;
      payload = loaded;
      locale = next;
      render();
      status(notice);
    } catch {
      if (request.signal.aborted) return;
      status(notice, copy(key, locale), true);
      notice.append(" ", action(copy("retry", locale), () => load(next)));
    }
  }

  document.querySelectorAll("[data-locale-choice]").forEach((button) => {
    button.addEventListener("click", () => load(button.dataset.localeChoice));
  });

  const navigation = [...document.querySelectorAll(".section-nav a")];
  function activeSection() {
    let active = navigation[0];
      const stickyBottom = window.matchMedia("(min-width: 72rem)").matches
        ? 0
        : read("section-bar")?.getBoundingClientRect().bottom ?? 0;
    const threshold = Math.max(132, stickyBottom + 24);
    for (const link of navigation) {
      const section = read(link.hash.slice(1));
      if (section.getBoundingClientRect().top <= threshold) active = link;
    }
    for (const link of navigation) {
      if (link === active) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
  }
  window.addEventListener("scroll", activeSection, { passive: true });
  window.addEventListener("hashchange", activeSection);
  render();
  if (!payload) load(locale);
  activeSection();
}

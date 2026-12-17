import { copy, languages } from "./copy.js";

export const read = (id) => document.getElementById(id);
export const list = (value) => Array.isArray(value) ? value : [];
export const approved = (record) => record?.review_status === "approved";
export const present = (value) => value !== undefined && value !== null && value !== "";
export const unique = (items) => [...new Set(items)];
export const pathPart = (value) => encodeURIComponent(String(value));

export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (present(text)) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

export function badge(text, warm = false) {
  return element("span", text, warm ? "chip chip-warm" : "chip");
}

export function action(text, handler, className = "text-button") {
  const button = element("button", text, className);
  button.type = "button";
  button.addEventListener("click", handler);
  return button;
}

export function status(node, message = "", error = false) {
  node.textContent = message;
  node.dataset.error = String(error);
}

export function route(path, locale) {
  return locale === "en" ? path : path + "?locale=" + pathPart(locale);
}

export async function json(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { Accept: "application/json", ...options.headers },
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const error = new Error(payload.error?.message || response.statusText);
    error.code = payload.error?.code;
    throw error;
  }
  return response.json();
}

export function dateLabel(value, locale) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value ?? "")) return String(value ?? "");
  const date = new Date(value + "T00:00:00Z");
  if (Number.isNaN(date.valueOf())) return value;
  return new Intl.DateTimeFormat(locale === "hi" ? "hi-IN" : "en-IN", {
    day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  }).format(date);
}

export function dateNode(value, locale) {
  const node = element("time", dateLabel(value, locale));
  node.dateTime = value;
  return node;
}

export function officialLink(text, url, page) {
  if (!url) return null;
  let href;
  try {
    href = new URL(url);
    if (href.protocol !== "https:" || href.username || href.password) return null;
  } catch {
    return null;
  }
  if (/^[1-9]\d*$/.test(String(page))) href.hash = "page=" + page;
  const link = element("a", text + " ↗");
  link.href = href.href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

export function updateChrome(locale) {
  document.body.dataset.locale = locale;
  document.documentElement.lang = languages[locale];
  const attributes = { copyLabel: "aria-label", copyPlaceholder: "placeholder" };
  document.querySelectorAll("[data-copy], [data-copy-label], [data-copy-placeholder]").forEach((node) => {
    if (node.dataset.copy) node.textContent = copy(node.dataset.copy, locale);
    for (const [field, name] of Object.entries(attributes)) {
      if (node.dataset[field]) node.setAttribute(name, copy(node.dataset[field], locale));
    }
  });
  document.querySelectorAll("[data-locale-choice]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.localeChoice === locale));
  });
  document.querySelectorAll("[data-explorer-link]").forEach((link) => {
    link.href = route("/", locale);
  });
  const url = new URL(location.href);
  if (locale === "en") url.searchParams.delete("locale");
  else url.searchParams.set("locale", locale);
  history.replaceState(history.state, "", url);
}

export function labelledData(fields, className) {
  const details = element("dl", null, className);
  for (const [name, value] of fields) {
    if (!present(value)) continue;
    const row = element("div");
    const description = element("dd");
    description.append(value instanceof Node ? value : String(value));
    row.append(element("dt", name), description);
    details.append(row);
  }
  return details.childElementCount ? details : null;
}

export function displayLabel(text) {
  if (!text) return "";
  const label = String(text);
  if (!label.includes("_")) return label;
  const spaced = label.replaceAll("_", " ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from .config import Settings
from .indexing import EmbeddingIndex
from .models import AskAnswer, AskRequest, AskResponse, Citation, Clarification, Choice
from .provider import ParamClient, ProviderFailure
from .store import CorpusStore


class SearchUnavailable(RuntimeError):
    def __init__(self, code: str, status: int = 503):
        super().__init__(code)
        self.code = code
        self.status = status


_REFUSAL_TERMS = (
    "should i subscribe", "should i invest", "should i buy", "listing gain", "price target", "predict the price",
    "gmp", "grey market premium", "subscribe or not", "क्या मुझे", "निवेश करूं", "लिस्टिंग गेन", "कितना मुनाफा",
    "kal listing", "buy or avoid", "is it a good ipo",
)

_TOPIC_TERMS = {
    "debt": ("borrowings", "borrowing", "borrowed", "debt", "loan", "sanctioned", "outstanding", "facilities", "deposit", "intercorporate", "karz", "karja", "कर्ज", "ऋण", "उधार", "जमा", "દેવું", "કરજ", "கடன்", "ঋণ", "বকেয়া"),
    "risks": ("risk", "risks", "delivery partner", "delivery network", "dark store risk", "जोखिम", "खतरा", "चुनौती", "डिलीवरी पार्टनर", "डार्क स्टोर का जोखिम", "धोका", "जोखीम", "જોખમ", "ஆபத்து", "அபாயம்", "ঝুঁকি"),
    "promoters": ("promoter", "promoters", "ownership", "shareholding", "प्रमोटर", "मालिकाना"),
    "use_of_proceeds": ("use of proceeds", "uses of the fresh issue", "fresh issue uses", "use of new issue", "planned use", "intended uses", "which purposes", "fresh issue proceeds", "fresh paise", "net proceeds", "issuer net proceeds", "proceeds plan", "planned proceeds", "allocation plan", "utilisation", "utilization", "money raised", "funds raised", "what will", "where will", "spend", "kharch", "allocation", "allocations", "budgeted", "company gets", "company receives", "net kitni rakam", "company ko net", "खर्च", "उपयोग", "रकम का उपयोग", "क्या उपयोग करेगी", "कंपनी क्या उपयोग", "कंपनी क्या करेगी", "पैसा किस", "रकम किस", "कहाँ लग", "कहां लग", "किन कामों में लग", "किन चीजों में लग", "पैसे का उपयोग", "paise ka", "paisa kidhar", "paisa kahan", "वापर", "उपयोगासाठी", "રકમનો ઉપયોગ", "વાપર", "பயன்படுத்த", "பயன்பாடு", "பயன்", "ব্যবহার", "ব্যবহারের", "বরাদ্দ"),
    "offer": ("offer for sale", "ofs", "fresh issue", "issue size", "gross offer", "net offer", "new shares", "company receive", "ओएफएस", "पुराने शेयर", "फ्रेश इश्यू"),
    "business": ("business", "what does the company", "company do", "services", "service", "instamart", "dineout", "meal delivery", "quick commerce", "swiggy app", "कंपनी क्या करती", "स्विगी ऐप", "कौन सी सेवाएं", "सेवाएं", "इंस्टामार्ट", "डाइनआउट", "व्यवसाय", "सेवा", "सेवाएँ", "સેવાઓ", "સેવા", "சேவைகள்", "சேவை", "পরিষেবা", "পরিষেবাগুলি", "সেবা"),
}


def normalize_tokens(text: str) -> list[str]:
    value = unicodedata.normalize("NFC", text).casefold()
    tokens: list[str] = []
    current: list[str] = []
    for character in value:
        category = unicodedata.category(character)
        if category[0] in {"L", "N"} or (category[0] == "M" and current):
            current.append(character)
        elif current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return tokens


def topic_hint(question: str) -> str | None:
    normalized = " ".join(normalize_tokens(question))
    # More specific financial intents take precedence over generic offer wording.
    for topic in ("debt", "risks", "promoters", "use_of_proceeds", "offer", "business"):
        if any(term in normalized for term in _TOPIC_TERMS[topic]):
            return topic
    return None


def answer_group_hint(question: str, topic: str | None) -> str | None:
    """Prefer a curated evidence group when the wording names a specific subtopic."""
    q = unicodedata.normalize("NFC", question).casefold()
    if topic == "use_of_proceeds":
        if any(term in q for term in ("cap", "limit", "surplus", "shortfall", "condition", "reallocat", "ceiling", "सीमा", "बचा हुआ", "कम पड़")):
            return "deployment_conditions"
        if any(term in q for term in ("net proceeds", "gross proceeds", "issue expenses", "expenses", "net kitni rakam", "company ko net", "खर्च के बाद", "शुद्ध राशि")):
            return "issuer_proceeds"
        return "deployment_schedule"
    if topic == "offer":
        if any(term in q for term in ("split", "components", "component", "hissa", "हिस्सा", "विभाजन", "नए शेयर जारी", "fresh issue aur ofs")):
            return "offer_structure"
        if any(term in q for term in ("ofs", "offer for sale", "selling shareholder", "seller", "शेयर बेचने", "ओएफएस")):
            return "offer_for_sale_proceeds"
        return "offer_structure"
    if topic == "debt":
        if any(term in q for term in ("intercorporate", "deposit", "जमा", "अंतर-कंपनी")):
            return "consolidation_eliminations"
        if any(term in q for term in ("breakdown", "subsidiar", "subsidiary", "parent", "issuer only", "विभाजन", "सहायक")):
            return "borrowings_breakdown"
        return "consolidated_borrowings"
    if topic == "risks":
        groups = _risk_group_hints(question)
        return groups[0] if len(groups) == 1 else None
    if topic == "business":
        return "business_overview"
    if topic == "promoters":
        return "promoter_status"
    return None


def _risk_group_hints(question: str) -> list[str]:
    q = unicodedata.normalize("NFC", question).casefold()
    groups: list[str] = []
    if any(term in q for term in ("delivery partner", "delivery partners", "delivery network", "डिलीवरी पार्टनर", "delivery", "भागीदार", "પાર્ટનર", "ડિલિવરી", "டெலிவரி கூட்டாளர்", "விநியோக கூட்டாளர்", "ডেলিভারি পার্টনার", "ডেলিভারি অংশীদার")):
        groups.append("delivery_network")
    if any(term in q for term in ("dark store", "dark stores", "डार्क स्टोर")):
        groups.append("dark_store_operations")
    if any(term in q for term in ("competition", "competitive", "प्रतिस्पर्धा", "मुकाबला")):
        groups.append("competition")
    if any(term in q for term in ("loss", "losses", "cash flow", "नुकसान", "घाटा")):
        groups.append("profitability")
    if any(term in q for term in ("funding", "deployment", "cost overrun", "खर्च बढ़", "धन का उपयोग")):
        groups.append("deployment_risk")
    return groups


def _is_advice(question: str) -> bool:
    q = unicodedata.normalize("NFC", question).casefold()
    return any(term in q for term in _REFUSAL_TERMS)


def _is_current(question: str) -> bool:
    q = unicodedata.normalize("NFC", question).casefold()
    return any(term in q for term in ("today", "currently", "right now", "as of now", "aaj", "abhi", "आज", "अभी"))


def _asks_amount(question: str) -> bool:
    q = unicodedata.normalize("NFC", question).casefold()
    return bool(re.search(r"\b(how much|how many|amount|value|size|kitna|kitni|kitne)\b|कितन[ािे]?|किती|कितका|कितक्या|કેટલું|કેટલી|કેટલા|எவ்வளவு|எத்தனை|எவ்வளவு தொகை|কত|কতটা|কত পরিমাণ|₹|\b\d+\b", q))


def _year(question: str) -> str | None:
    ascii_digits = []
    for character in question:
        try:
            ascii_digits.append(str(unicodedata.digit(character)))
        except (TypeError, ValueError):
            ascii_digits.append(character)
    match = re.search(r"(?<!\d)(20\d{2})(?!\d)", "".join(ascii_digits))
    return match.group(1) if match else None


def _basis(question: str) -> str | None:
    q = unicodedata.normalize("NFC", question).casefold()
    if "standalone" in q or "issuer only" in q or "parent only" in q or "standalone basis" in q or "अलग इकाई" in q:
        return "issuer only"
    if "subsidiaries only" in q or "subsidiary only" in q or "subsidiaries-only" in q or "subsidiary level" in q or "सहायक कंपनियों तक सीमित" in q:
        return "subsidiaries only"
    if any(term in q for term in ("consolidated", "group", "समेकित", "एकत्रित", "એકત્રિત", "એકિકૃત", "ஒருங்கிணைந்த", "குழும", "সমন্বিত", "গোষ্ঠী")):
        return "consolidated"
    if "subsidiary" in q or "subsidiaries" in q or "सहायक कंपनी" in q or "सहायक कंपनियां" in q:
        return "subsidiaries only"
    return None


def _subject(question: str) -> str | None:
    q = unicodedata.normalize("NFC", question).casefold()
    if "scootsy" in q or "स्कूट्सी" in q:
        return "scootsy"
    return None


def _format_indian(value: int) -> str:
    sign = "-" if value < 0 else ""
    digits = str(abs(value))
    if len(digits) <= 3:
        return sign + digits
    last = digits[-3:]
    leading = digits[:-3]
    pairs = []
    while leading:
        pairs.append(leading[-2:])
        leading = leading[:-2]
    return sign + ",".join(reversed(pairs)) + "," + last


def display_money(fact: dict[str, Any]) -> dict[str, Any]:
    """Add a crore display only for known INR units. Keep source value untouched."""
    result = dict(fact)
    if fact.get("currency") != "INR" or fact.get("value") is None:
        return result
    unit = str(fact.get("raw_unit", "")).casefold().replace("₹", "").strip()
    multiplier = {"million": Decimal("0.1"), "inr million": Decimal("0.1"), "lakh": Decimal("0.01"), "crore": Decimal("1")}.get(unit)
    if multiplier is None:
        return result
    try:
        crore = Decimal(str(fact["value"])) * multiplier
    except (InvalidOperation, ValueError):
        return result
    rounded = crore.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    absolute = abs(rounded)
    whole = int(absolute)
    fractional = int((absolute - Decimal(whole)) * 100)
    sign = "-" if rounded < 0 else ""
    result["display_value"] = f"₹{sign}{_format_indian(whole)}.{fractional:02d} crore"
    result["display_approximate"] = rounded != crore
    return result


class AnswerService:
    def __init__(self, settings: Settings, store: CorpusStore, provider: ParamClient | None = None):
        self.settings = settings
        self.store = store
        self.provider = provider or ParamClient(settings)
        try:
            self.index: EmbeddingIndex | None = EmbeddingIndex(settings, store)
        except (ValueError, OSError):
            self.index = None
        self.policy = self._load_policy()

    def _load_policy(self) -> dict[str, Any] | None:
        path = self.settings.data_path.parent / "retrieval-policy.json"
        if not path.is_file():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if value.get("release_id") != self.store.release_id or value.get("provider_model") != "param2-embedding":
                return None
            if not value.get("approved"):
                return None
            return value
        except (OSError, ValueError, TypeError):
            return None

    def ask(self, ipo_id: str, request: AskRequest) -> AskResponse:
        if _is_advice(request.question):
            return AskResponse(outcome="refused", mode=request.mode, reason="investment_advice_out_of_scope")
        ipo = self.store.ipo(ipo_id)
        if ipo is None:
            raise SearchUnavailable("ipo_not_found", 404)
        passages = self.store.passages(ipo_id)
        if not passages:
            return AskResponse(outcome="abstain", mode=request.mode, reason="no_approved_evidence")
        history_passages = self._validated_history(ipo_id, request)
        intent = topic_hint(request.question)
        context_passage = history_passages[-1] if history_passages else None
        if intent is None and context_passage:
            prior_topic = context_passage.get("topic")
            if prior_topic in _TOPIC_TERMS:
                intent = prior_topic
        if intent == "debt" and _is_current(request.question):
            return AskResponse(outcome="abstain", mode=request.mode, reason="historical_data_cannot_answer_current_debt")
        required_subject = _subject(request.question)
        required_year = _year(request.question)
        required_basis = _basis(request.question)

        if request.mode == "semantic":
            if self.index is None or self.index.vectors is None:
                raise SearchUnavailable("semantic_index_not_ready")
            try:
                query_vector = self.provider.embed_one(request.question)
                ranked_all = self.index.rank(query_vector)
            except ProviderFailure as exc:
                raise SearchUnavailable(exc.code, 503 if exc.status != 429 else 429) from None
            ranked = [(p, score) for p, score in ranked_all if p.get("ipo_id") == ipo_id]
            call_count = 1
        else:
            ranked = self._keyword_rank(request.question, passages)
            call_count = 0

        if intent:
            ranked = [(p, score) for p, score in ranked if p.get("topic") == intent]
        if required_subject:
            ranked = [(p, score) for p, score in ranked if required_subject in p.get("subject", "").casefold() or required_subject in p.get("text", "").casefold()]
        if required_year:
            ranked = [(p, score) for p, score in ranked if self._passage_matches_year(p, required_year)]
        if required_basis:
            ranked = [(p, score) for p, score in ranked if p.get("basis") in (required_basis, "not_applicable", None)]
        calibration_ranked = list(ranked)
        group_hint = answer_group_hint(request.question, intent)
        risk_groups = _risk_group_hints(request.question) if intent == "risks" else []
        if len(risk_groups) > 1:
            risk_matches = [(p, score) for p, score in ranked if p.get("answer_group") in risk_groups]
            if risk_matches:
                risk_passages = [p for p in passages if p.get("answer_group") in risk_groups]
                prompt_copy = {
                    "en": "The filing covers multiple risk areas. Which one should I open first?",
                    "hi": "फाइलिंग में जोखिम के कई विषय हैं। आप पहले किसे देखना चाहेंगे?",
                    "hinglish": "Filing mein risk ke alag topics hain. Aap pehle kis par baat karna chahenge?",
                }
                choice_questions = {
                    "delivery_network": {
                        "en": "What risk did the filing identify about delivery partners?",
                        "hi": "डिलीवरी पार्टनरों से जुड़ा कौन-सा जोखिम बताया गया?",
                        "hinglish": "Delivery partners se juda kaunsa risk bataya gaya?",
                    },
                    "dark_store_operations": {
                        "en": "What risk did the filing identify about Dark Store costs?",
                        "hi": "डार्क स्टोर की लागत से जुड़ा कौन-सा जोखिम बताया गया?",
                        "hinglish": "Dark Store ke kharch se juda kaunsa risk tha?",
                    },
                    "competition": {
                        "en": "What competition risk did the filing disclose?",
                        "hi": "प्रतिस्पर्धा से जुड़ा कौन-सा जोखिम बताया गया?",
                        "hinglish": "Competition se juda kaunsa risk bataya gaya?",
                    },
                    "profitability": {
                        "en": "What risk did the filing disclose about losses and cash flow?",
                        "hi": "नुकसान और नकदी प्रवाह से जुड़ा कौन-सा जोखिम बताया गया?",
                        "hinglish": "Losses aur cash flow se juda kaunsa risk bataya gaya?",
                    },
                    "deployment_risk": {
                        "en": "What risks did the filing disclose about estimated spending plans?",
                        "hi": "अनुमानित खर्च की योजना से जुड़े कौन-से जोखिम बताए गए?",
                        "hinglish": "Estimated spending plan se jude kaun se risks bataye gaye?",
                    },
                }
                choices = [Choice(id=group_id, label=choice_questions[group_id][request.locale]) for group_id in risk_groups]
                return AskResponse(
                    outcome="clarify", mode=request.mode,
                    citations=self._citations(risk_passages),
                    related_passages=[self._passage_view(p) for p, _ in risk_matches[:3]],
                    clarification=Clarification(question=prompt_copy[request.locale], choices=choices),
                    call_count=call_count, reason="multiple_risk_topics_need_narrowing",
                )
        if group_hint is None and context_passage and context_passage.get("topic") == intent:
            prior_group = context_passage.get("answer_group")
            if isinstance(prior_group, str) and prior_group:
                group_hint = prior_group
        if group_hint:
            group_matches = [(p, score) for p, score in ranked if p.get("answer_group") == group_hint]
            if group_matches:
                ranked = group_matches
        if not ranked:
            return AskResponse(outcome="abstain", mode=request.mode, call_count=call_count, reason="no_compatible_evidence")

        top_passage, top_score = ranked[0]
        group = top_passage.get("answer_group")
        winning = [(p, score) for p, score in ranked if p.get("answer_group") == group]
        group_passages = [p for p in passages if p.get("answer_group") == group]
        winning_ids = {p["id"] for p in group_passages}
        citations = self._citations(group_passages)
        facts = self._facts_for_group(ipo_id, winning_ids, intent, required_subject, required_basis, required_year)
        terms = self._matching_terms(ipo_id, intent, request.locale)
        related = [self._passage_view(p) for p, _ in ranked[:3]]

        if intent is None and group_hint is None:
            return AskResponse(
                outcome="related_evidence", mode=request.mode, citations=citations,
                related_passages=related, call_count=call_count,
                reason="question_topic_not_supported_by_reviewed_corpus",
            )

        if request.mode == "semantic" and not self._passes_calibration(calibration_ranked, str(group)):
            return AskResponse(
                outcome="related_evidence", mode=request.mode, facts=facts, citations=citations,
                related_passages=related, terms=terms, call_count=call_count,
                reason="retrieval_policy_not_calibrated_or_match_ambiguous",
            )

        summary_topic = group or intent or top_passage.get("topic", "")
        summary = self.store.summary(ipo_id, request.locale, str(summary_topic))
        if summary is None and intent and intent != summary_topic:
            summary = self.store.summary(ipo_id, request.locale, intent)
        if summary is None or summary.get("review_status") != "approved":
            return AskResponse(
                outcome="related_evidence", mode=request.mode, facts=facts, citations=citations,
                related_passages=related, terms=terms, call_count=call_count,
                reason="reviewed_copy_unavailable",
            )
        summary_sources = set(summary.get("source_passage_ids", []))
        if not summary_sources or not summary_sources.intersection(winning_ids):
            return AskResponse(outcome="abstain", mode=request.mode, related_passages=related, call_count=call_count, reason="copy_evidence_mismatch")
        summary_facts = self.store.facts(ipo_id, summary.get("fact_ids", []))
        facts = [
            display_money(fact) for fact in summary_facts
            if set(fact.get("source_passage_ids", [])) & winning_ids
            and self._fact_compatible(fact, required_subject, required_basis, required_year)
        ]
        if _asks_amount(request.question) and not facts:
            return AskResponse(outcome="clarify", mode=request.mode, citations=citations, related_passages=related,
                               clarification=Clarification(question="Which date or reporting basis do you mean?", choices=[]),
                               call_count=call_count, reason="numeric_claim_missing_compatible_fact")
        if not summary_sources.issubset(winning_ids):
            return AskResponse(
                outcome="related_evidence", mode=request.mode, facts=facts, citations=citations,
                related_passages=related, terms=terms, call_count=call_count,
                reason="localized_copy_covers_unretrieved_claims",
            )
        copy = {
            "locale": summary["locale"],
            "text": summary["text"],
            "review_status": summary["review_status"],
            "source_passage_ids": sorted(summary_sources),
        }
        answer = AskAnswer(kind="direct_fact" if facts else "source_explanation", text=summary["text"], passage_ids=sorted(summary_sources))
        return AskResponse(
            outcome="answer" if facts else "localized_explanation", mode=request.mode,
            answer=answer, localized_copy=copy, facts=facts,
            citations=self._citations([p for p in group_passages if p["id"] in summary_sources]),
            related_passages=related, terms=terms, call_count=call_count,
        )

    @staticmethod
    def _passage_matches_year(passage: dict[str, Any], year: str) -> bool:
        if str(passage.get("period_end") or "").startswith(year):
            return True
        return year in str(passage.get("text", ""))

    @staticmethod
    def _fact_compatible(fact: dict[str, Any], subject: str | None, basis: str | None, year: str | None) -> bool:
        if subject and subject not in str(fact.get("subject", "")).casefold():
            return False
        if basis and fact.get("basis") not in (basis, "not_applicable"):
            return False
        if year and year not in str(fact.get("period_end") or ""):
            return False
        if not fact.get("source_passage_ids"):
            return False
        return True

    def _facts_for_group(self, ipo_id: str, passage_ids: set[str], intent: str | None, subject: str | None,
                         basis: str | None, year: str | None) -> list[dict[str, Any]]:
        facts = self.store.facts(ipo_id)
        return [
            display_money(fact) for fact in facts
            if set(fact.get("source_passage_ids", [])) & passage_ids
            and (not intent or intent in fact.get("topics", [intent]))
            and self._fact_compatible(fact, subject, basis, year)
        ]

    def _validated_history(self, ipo_id: str, request: AskRequest) -> list[dict[str, Any]]:
        valid: list[dict[str, Any]] = []
        for turn in request.history[-4:]:
            for evidence_id in turn.evidence_ids:
                passage = self.store.passage(evidence_id)
                if passage is None or passage.get("ipo_id") != ipo_id:
                    raise SearchUnavailable("invalid_or_cross_ipo_history", 422)
                valid.append(passage)
        # Context is server-validated but never used to invent a fact or bypass current evidence retrieval.
        return valid

    def _passes_calibration(self, ranked: list[tuple[dict[str, Any], float]], selected_group: str) -> bool:
        policy = self.policy
        if not policy:
            return False
        # New policies bind calibration to the ordered evidence passages, so
        # summary-only copy edits do not invalidate retrieval thresholds.
        # Legacy policies remain bound to their full content snapshot.
        policy_passage_hash = policy.get("passage_hash")
        if policy_passage_hash:
            if policy_passage_hash != self.store.passage_hash:
                return False
        elif policy.get("content_hash") != self.store.content_hash:
            return False
        if not ranked:
            return False
        answer_groups: dict[str, float] = {}
        for passage, score in ranked:
            key = str(passage.get("answer_group", passage["id"]))
            answer_groups[key] = max(score, answer_groups.get(key, -1.0))
        selected_score = answer_groups.get(selected_group)
        if selected_score is None:
            return False
        competitor_scores = [score for group, score in answer_groups.items() if group != selected_group]
        margin = selected_score - max(competitor_scores) if competitor_scores else selected_score
        return selected_score >= float(policy["min_cosine"]) and margin >= float(policy["min_margin"])

    def _keyword_rank(self, question: str, passages: list[dict[str, Any]]) -> list[tuple[dict[str, Any], float]]:
        query = set(normalize_tokens(question))
        if not query:
            return []
        scored = []
        for passage in passages:
            tokens = set(normalize_tokens(passage.get("text", "")))
            score = len(query & tokens) / len(query)
            if score > 0:
                scored.append((passage, score))
        return sorted(scored, key=lambda item: (-item[1], item[0]["id"]))

    def _citation(self, passage: dict[str, Any]) -> Citation | None:
        doc = next((d for d in self.store.documents(passage["ipo_id"]) if d["id"] == passage["document_id"]), None)
        if not doc:
            return None
        return Citation(
            passage_id=passage["id"], document_id=doc["id"], title=doc.get("title", doc["type"]),
            section=passage.get("section", ""), printed_page=str(passage["printed_page"]) if passage.get("printed_page") is not None else None,
            pdf_page=passage.get("pdf_page"), url=doc.get("pdf_url") or doc["listing_url"],
        )

    def _citations(self, passages: list[dict[str, Any]]) -> list[Citation]:
        seen: set[str] = set()
        result: list[Citation] = []
        for passage in passages:
            if passage["id"] in seen:
                continue
            citation = self._citation(passage)
            if citation:
                result.append(citation)
                seen.add(passage["id"])
        return result

    @staticmethod
    def _passage_view(passage: dict[str, Any]) -> dict[str, Any]:
        return {
            "passage_id": passage["id"],
            "section": passage.get("section", ""),
            "snippet": passage.get("text", "")[:420],
            "language": passage.get("language", "en"),
        }

    def _matching_terms(self, ipo_id: str, intent: str | None, locale: str) -> list[str]:
        terms = self.store.terms(locale)
        if not intent:
            return [term["id"] for term in terms[:3]]
        matched = [term["id"] for term in terms if intent in str(term.get("topic", "")) or intent in str(term.get("label", "")).casefold()]
        return matched[:4]

# BharatIPO competitive review and release readiness

**Reviewed:** 17 December 2026, India time
**Scope:** the active local build, its Swiggy 2024 prospectus coverage, public competitor product pages, and the UI redesign completed in this sprint.

## Verdict

**6.4/10 against broad Indian IPO-information products. 7.8/10 for the narrower job of helping a reader understand and verify a long prospectus.** The scores answer different questions. IPOWatch, Chittorgarh, and InvestorGain cover the active IPO lifecycle and market-facing updates. BharatIPO is presently a focused filing reader. Its strongest value is turning selected prospectus disclosures into easier explanations and letting a reader follow each explanation back to the official filing.

The active release covers one historical issuer, Swiggy Limited, and one prospectus dated 8 November 2024. It contains 27 reviewed passages, 72 source-linked facts, and 16 summary groups in each of English, Hindi, and Hinglish. It does not provide a current IPO calendar, live subscription data, GMP, allotment results, listing performance, or advice. That scope is the main reason its broad-market score is lower.

## Scoring method

This is a product review, not a market ranking or user study. The weighted score combines the six criteria below. Scores reflect the current local release and public pages inspected on the same date.

| Criterion | Weight | Score | Why |
| --- | ---: | ---: | --- |
| Prospectus explanation and source trail | 25% | 8.5 | Approved explanations and figures cite reviewed passages with official filing-page navigation. |
| Plain-language experience and localization | 15% | 7.8 | English, Hindi, and Hinglish summaries are active. The owner approved both localized sets. They have not had separate native-speaker validation. |
| Reader workflow and visual clarity | 15% | 7.8 | Filing sections, offer mix, source controls, and the Ask-the-filing flow are present. This sprint added the IPOEasy-inspired chapter rail and framed dossier. |
| Retrieval quality and evaluation discipline | 15% | 6.0 | There is a held-out set and citation validation, but it is small. On nine held-out questions, semantic Recall@3 was 0.822 versus 0.689 for keyword. Semantic Hit@1 was 0.556 versus 0.778, and MRR@3 was 0.759 versus 0.778. This is mixed evidence, not proof of a universal semantic-search advantage. |
| Issuer breadth and information freshness | 20% | 2.5 | One historical issuer, no live issue discovery, and no market-update feeds. |
| Release and operating maturity | 10% | 5.0 | The local reader and provider readiness checks work. Public deployment, multi-issuer operations, and longer-term event-key availability are not established. |

Weighted result: **6.365, rounded to 6.4/10.** For the narrower task of reading and checking this one filing, breadth and live-market coverage matter less, which supports the separate **7.8/10** task-fit score.

## What the peer pages offer

| Product | Publicly visible strengths on pages inspected | Relative to BharatIPO |
| --- | --- | --- |
| [Chittorgarh IPO Dashboard](https://www.chittorgarh.com/ipo/ipo_dashboard.asp) | Mainboard and SME issue lists, issue timing, listed/upcoming categories, and IPO review signals. Its [Swiggy page](https://www.chittorgarh.com/ipo/swiggy-ipo/1896/) summarizes offer structure, price, lot size, dates, minimum investment, and links to the SEBI filing. | Much wider lifecycle and issuer coverage. The reviewed page links to the RHP, while BharatIPO’s selected explanations expose passage-level source controls within the reader. |
| [IPOWatch subscription page](https://ipowatch.in/ipo-subscription-status-today/) | Open-issue status with date, price band, category-wise subscription, shares offered, bids received, and bid amount. The [Harit Industries detail page](https://ipowatch.in/harit-industries-ipo-details/) adds issue structure, price band, lot, schedule, financial/review paths, and links to subscription data. | Stronger live demand and application utility. BharatIPO focuses on unpacking filing statements with evidence rather than current bidding status. |
| [InvestorGain Mainboard IPO Dashboard](https://www.investorgain.com/ipo/) | Upcoming/open/closed IPO lists, price and date details, live subscription links, GMP and listing/performance reports. Its [current IPO table](https://www.investorgain.com/ipo/ipo-gmp/current/) includes status, issue size, P/E, offer price, lot, open/close, allotment, and listing dates. | Much broader market tracking. BharatIPO has a narrower, more explicit source-verification path for its selected filing facts. |

Competitor pages are publishers’ own product descriptions and live tables. This review did not independently audit their underlying market data. Natural-language evidence navigation and competitor localization were scored only where visible in the pages inspected. Moneycontrol returned an access-denied page to the public-page fetcher, so it is excluded from the feature comparison.

## What BharatIPO does well

- Separates fresh-issue proceeds from Offer for Sale proceeds, and distinguishes money received by the company from money received by selling shareholders.
- Keeps units, dates, qualifications, and official filing pages alongside the explanations and facts.
- Makes historical status visible. It does not pass Swiggy’s 2024 IPO off as current.
- Supports English, Hindi, and Hinglish summaries in the active release, with the same source and fact links retained.
- Uses a small, explicit retrieval evaluation and reports its weak spots rather than presenting a single favorable metric.
- The new reader layout adapts IPOEasy T7/T8’s numbered chapter rail, paper dossier, dark selected state, and restrained forest/olive palette. It keeps evidence navigation and the mobile reading flow, and adds no decorative motion to financial reading.

## Fast improvements completed

1. **Activated the owner-approved localized copy.** Sixteen Hindi and sixteen Hinglish summaries are now in the active corpus. The release note is explicit that owner approval is not a separate native-speaker language audit.
2. **Redesigned the filing reader.** On large screens it now has a numbered chapter rail, a framed reading surface, and a persistent source-evidence column. Tablet and phone layouts keep a compact horizontal section navigator. The existing source links and search controls remain in place.
3. **Updated the release documentation and corpus manifest.** The active hashes match, and copy-only changes leave the evidence passage fingerprint unchanged.
4. **Kept the differentiated scope honest.** No second issuer or live market data was rushed into this release.

## Highest-value next work

| Priority | Improvement | Why it matters |
| --- | --- | --- |
| 1 | Add two or three more historical issuers with the same source-first review standard. | More breadth gives users repeat use and makes comparisons possible. This is the largest product and competition gap. |
| 2 | Have Hindi and Hinglish copy reviewed by fluent readers, then run a concise usability test with Indian retail investors. | Owner approval establishes release intent; it does not establish clarity for the target audience. |
| 3 | Expand held-out retrieval questions and rebalance for top-ranked results. | Recall@3 improved, while Hit@1 and MRR did not. More examples should test whether source selection is reliably useful on the first result. |
| 4 | Add a dated filing index only after source rights and update operations are defined. | Live IPO calendars and subscription feeds are table stakes against the reviewed peers, but unsupported “live” data would reduce trust. |
| 5 | Recheck provider credentials, expiry, and deployment secrets before any public deployment. | The successful provider smoke was point-in-time evidence. It does not establish ongoing event access or a production secret lifecycle. |

## Release decision

**Ready for a local demonstration and a focused product submission, with stated limits. Not yet a broad public IPO platform or a top-tier all-purpose IPO tracker.** The strongest submission framing is “an evidence-first prospectus reader that makes selected IPO disclosures easier to understand and verify.” Do not claim market coverage, investment performance, native-validated localization, or a general semantic-search win.

No public deployment or external submission was made in this pass.

## Sources and limits

- [Chittorgarh IPO Dashboard](https://www.chittorgarh.com/ipo/ipo_dashboard.asp)
- [Chittorgarh Swiggy IPO page](https://www.chittorgarh.com/ipo/swiggy-ipo/1896/)
- [IPOWatch live subscription status](https://ipowatch.in/ipo-subscription-status-today/)
- [IPOWatch Harit Industries IPO details](https://ipowatch.in/harit-industries-ipo-details/)
- [InvestorGain Mainboard IPO Dashboard](https://www.investorgain.com/ipo/)
- [InvestorGain Current IPOs](https://www.investorgain.com/ipo/ipo-gmp/current/)
- [SEBI Swiggy prospectus record](https://www.sebi.gov.in/filings/public-issues/nov-2024/swiggy-limited-prospectus_88320.html)
- [SEBI prospectus PDF](https://www.sebi.gov.in/sebi_data/attachdocs/nov-2024/1731315962150.pdf)

Public peer pages were fetched on 17 December 2026. Page content changes over time. This is a short competitive feature benchmark, not investor research, a market-share analysis, or an independent accuracy audit of competitor data.

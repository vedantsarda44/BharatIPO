# Interface design notes

## Product task

BharatIPO helps a reader understand one historical IPO filing and verify each material statement against the official prospectus page. The interface puts dates, issuer identity, offer economics and source controls ahead of conversational styling.

## Reference use

The UIUX reference library's Mobbin finance-flow entry was used as a prompt to review full research tasks across desktop and mobile. Quartr was treated as a research-product reference for source-first hierarchy. IPOEasy T7/T8 were used as in-workspace references for the ruled dossier, restrained cream-and-sage surfaces, stronger reading hierarchy, and numbered chapter rail with a dark selected state. Those patterns are adapted to BharatIPO's source-backed filing workflow. The Taste Skill informed critique of typography width, hierarchy, spacing and interaction feedback. Its cinematic landing-page motion rules were not used in this fact-heavy reader. No IPOEasy company imagery, fixture figures, or branded assets were copied.

## Visual system

- Warm paper surfaces keep long disclosures readable.
- Deep forest green marks primary actions and fresh-issue proceeds.
- Muted copper marks the Offer for Sale portion. Percentages, labels and source buttons preserve meaning without color alone.
- Editorial serif type is reserved for the issuer and section headings. The system sans stack carries body copy, labels and controls.
- Numeric facts retain units, basis, period and qualifiers beside their source controls.

## Layout and interaction

- The desktop reader uses an IPOEasy-inspired chapter rail, source-backed filing content in a framed reading surface, and a persistent evidence rail. Narrow layouts return to a compact horizontal section navigator and use the existing mobile evidence interaction.
- The mobile section navigation wraps so every label remains visible at 320 and 390 pixels. It has no horizontal page overflow.
- The offer mix compares fresh-issue and OFS amounts, shares and percentages. Each portion links to filing evidence and the chart is omitted when its required reviewed facts are missing or inconsistent.
- Search distinguishes keyword and semantic modes. Semantic requests report one Param 2 call. Evidence-only, ambiguity and provider-error outcomes remain visible.
- Source controls open the passage, filing date, PDF page and official links.
- Focus indicators, keyboard activation and `prefers-reduced-motion` support remain part of the system.

Decorative scroll effects were avoided because reading and verifying a filing is the main task. Motion is limited to interaction feedback that preserves layout stability and user control.

## Review status

Earlier visual checks covered the reader at 320, 390, 800 and 1440 pixels. The 17 December chapter-rail redesign was visually checked at 320, 390 and 1440 pixels. A section jump correctly updates the active chapter, and the evidence button opens the source pane. Its persisted screenshot set and full keyboard audit are still outstanding. English, Hindi, and Hinglish summaries are active. The owner approved the Hindi and Hinglish copy for release on 2026-12-17, without separate native-speaker validation. Marathi, Gujarati, Tamil, and Bengali were exercised as query languages only; localized answer summaries are not provided for those languages.

---
name: atelier
description: "Produces distinctive, human-grade visual and structured outputs for any significant human-facing deliverable. Use whenever creating a report, brief, digest, summary, memo, one-pager, news roundup, research analysis, executive overview, long read, or any substantial document or structured content intended for human consumption. Applies subject-grounded design direction, strong hierarchy, tables, scannability, and anti-AI-slop principles. Reports are a single self-contained HTML file. Long reads add illustrated-feature habits: a story headline, a 3-bullet verdict, a visual about every screen, and inline SVG."
type: workflow
lifecycle: active
---

# Atelier — Distinctive Human-Grade Output

Atelier produces reports, briefs, digests, and documents that feel designed for the specific subject and audience, not templated. It grounds visual choices in the content, prioritizes scannability and hierarchy, and avoids common AI aesthetic defaults.

## When to Activate

Activate for any request that produces a significant human-facing artifact:
- Reports, research briefs, executive summaries, long reads
- News digests, technology signal digests, weekly roundups
- Memos, one-pagers, decision briefs
- Structured analyses with tables, findings, recommendations

Do not activate for pure code, data queries, or short factual answers.

## Core Process

1. **Ground in the subject.** Identify the content’s domain, audience, and primary job before any visual or structural choices. A finance brief and a product design critique must look and feel different.

2. **Invent a short design direction.** Create a compact, unique aesthetic direction for this piece only. Name it in 2–4 words (e.g., “Quiet Ledger”, “Signal Paper”, “Field Notes”). Do not reuse previous directions. Base it on the subject’s materials, tone, or vernacular.

3. **Plan tokens and structure.** Write a brief internal DESIGN.md-style plan (do not show the user unless asked):
   - **Overview**: 1–2 sentence personality and emotional tone.
   - **Colors**: 3–5 named roles with hex (primary text/ink, surface, accents, neutrals). Justify each by the subject. Accents encode a status or an outcome.
   - **Typography**: Display, prose, and label roles. Avoid Inter, Arial, or system defaults unless the subject demands them.
   - **Layout & hierarchy**: How information will be scanned (chapters, tables, figures, callouts, density).
   - **Do’s and Don’ts**: Explicit anti-patterns for this piece.

4. **Review against AI defaults.** Check the plan for common tells and revise if present:
   - Warm cream (#F4F1EA) + terracotta/clay accent
   - Near-black + single acid-green or vermilion
   - Identical rounded cards with soft gray shadows
   - Single-word color accents in headlines
   - ALL-CAPS eyebrows on every section
   - Generic “01 / 02 / 03” numbering unless content is truly sequential

5. **Produce the output.** Reports are HTML. Write one self-contained file: inline CSS, inline SVG, optional web fonts with a serif fallback, and a layout that works on a phone.
   - Reports, memos, briefs, digests, and long reads → that HTML file. Do not produce a docx or a Google Doc.
   - Slide-based decks → use the **pptx** skill.
   - Short in-chat answers → rich markdown with tables, bold labels, and short paragraphs.
   On a long piece, spend the memorable elements on the cover and the figures. Keep palette and type quiet.

   **Use visuals wherever they help the reader understand faster than text alone.** On a long read, aim for a figure, quote, timeline, table, or bar about every screen.
   - Draw diagrams, icons, and illustrations as inline SVG in the piece’s own palette. Flat shapes, captions, `role="img"`, and an `aria-label` that states the point.
   - For a photograph or a picture that cannot be drawn as simple shapes, compose it via `skills/image-gen/SKILL.md` (`image-gen`).
   - For a short motion clip inside HTML or a deck, compose it via `skills/video-gen/SKILL.md` (`video-gen`).
   - Caption every visual and tie it to a fact. Do not decorate.

6. **Critique and deliver.** Check scannability, contrast, and consistent spacing. Screenshot desktop and mobile. If any screen is a wall of text, add a figure. Deliver the file.

## Illustrated long-form

When the piece is a review, retrospective, story, or explainer of about 1,500 words or more, read `references/illustrated-longform.md` and follow it. In short:

- Cover headline that states the story, then a 3-bullet verdict.
- 5 to 8 short chapters. Prose blocks of 2–4 sentences, measure under about 70 characters.
- One hero SVG on the cover. A small recurring icon per actor. Diagrams that explain a mechanism or a number, each captioned.
- Small data visuals: tally grids, thin bars, timelines, and status stamps that pair a colour with a word.
- Pull quotes copied from real sources and checked word for word, with the speaker's name and a source beside the icon. Never invent a quote. Leave out private details.
- Paper and ink, plus 2–3 semantic accents. Display serif, book serif, and a clean sans, each with one job.

## Design Principles (Mandatory)

- **Subject-specific, not thematic.** Every piece invents its own direction. Never apply a fixed theme library.
- **Hierarchy is structure.** Use heading levels, tables, and spatial grouping to encode meaning. Avoid decorative elements that do not carry information.
- **Restraint in palette and type, generosity in explanation.** Few colours, clear type roles, no decoration. Be generous with figures that carry a fact. Remove one accessory before finishing; keep the diagram.
- **Typography carries personality.** Choose type deliberately. Three roles on a long read: display, prose, labels. Line length under ~70 characters for long-form prose, under ~80 otherwise.
- **Tables and scannability.** Prefer tables for any comparison, metrics, or multi-item data. Bold key terms and labels.
- **Visuals where they help.** Prefer inline SVG for diagrams and illustrations. Caption them.
- **Accessibility floor.** Readable contrast. Every SVG has `role="img"` and an `aria-label`. Do not rely on colour alone. Respect reduced motion where relevant.

## Output Preferences

| Request type | Preferred format | Notes |
|--------------|------------------|-------|
| Report, memo, brief, digest, long read | HTML | One self-contained file. No docx or Google Doc |
| Slide deck | pptx | One idea per slide, strong hierarchy |
| Quick in-chat summary | Markdown | Tables, short sections, bold labels |

Always offer the file for download when generating one.

## Anti-Patterns to Reject

- Generic SaaS card grids
- Warm cream + clay/terracotta palettes
- Monospace for non-code labels
- Decorative numbered markers on non-sequential content
- Accent colours that do not encode a status or an outcome
- Colour used alone to show status
- Walls of text with no figure, table, or quote
- Generated or stock pictures standing in for a simple diagram
- Invented quotations
- docx or Google Doc reports

## References

- `references/design-principles.md` — subject-grounded direction, planning, AI tells, hierarchy.
- `references/illustrated-longform.md` — cover, chapters, SVG, data visuals, quotes, type, and the screenshot check for long HTML reads.

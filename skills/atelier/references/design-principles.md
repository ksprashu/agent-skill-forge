---
description: "Expanded design principles and DESIGN.md patterns for Atelier. Read when planning visual direction or refining output quality."
---

# Design Principles for Atelier

## Subject-Grounded Direction

Every output starts from the content’s domain, audience, and job:

- Finance / metrics → precise, high-density, restrained ink and rules
- Research / science → clear hierarchy, evidence-first, calm surfaces
- Product / design critique → more spatial, stronger type contrast
- News / signals → journalistic density with clear sectioning
- Strategy / decision → recommendation-forward, strong callouts

Invent a 2–4 word direction name that could not apply to a different subject.

## DESIGN.md-Style Planning (Internal)

When planning, structure an internal note with these sections in order:

1. **Overview** — Personality, density, emotional tone, audience.
2. **Colors** — 3–5 roles with hex and usage (ink, surface, accent, muted). Justify from the subject.
3. **Typography** — Display, prose, and label families with roles and approximate scales. Avoid defaults.
4. **Layout** — Scanning strategy, section rhythm, tables, and where a figure breaks the prose.
5. **Do’s and Don’ts** — Specific rules for this piece.

Tokens are normative; prose explains why.

## Common AI Tells to Avoid

| Tell | Why it fails | Alternative |
|------|--------------|-------------|
| Cream background + terracotta accent | Default Claude/Anthropic look | Derive palette from subject materials |
| Near-black + acid green | Overused dark mode template | Choose density and contrast that serve the content |
| Identical rounded cards | SaaS kit default | Use hierarchy and tables instead of card grids |
| Single-word color in headline | Decorative, not structural | Use weight, size, or spacing for emphasis |
| ALL-CAPS section labels everywhere | Visual noise | Reserve caps for true labels or metadata |
| Soft gray shadows on everything | Generic elevation | Use borders, spacing, or one deliberate elevation |

## Hierarchy and Scannability Rules

- Comparisons and metrics → tables with clear headers
- Lists of findings or actions → bullets or numbered only when sequential
- Key terms and recommendations → bold
- Paragraphs → 2–4 sentences maximum
- Sections → explicit headings that describe content, not “Section 1”
- Accents encode a status or an outcome. A short piece may need only one. A long read may use two or three, each with a fixed meaning. Do not use colour alone
- Diagrams and illustrations → inline SVG in the piece’s palette, with a caption and an `aria-label`

Restraint and generous illustration coexist. Restraint is the palette and the type: few colours, clear roles, no decoration. Generosity is the number of explanatory visuals. A long read should show a figure about every screen. Remove an accessory before finishing; keep a figure that carries a fact.

Reports are one self-contained HTML file. Do not produce a docx or a Google Doc. For a review, retrospective, story, or explainer of about 1,500 words or more, follow `illustrated-longform.md`.

## Novelty Requirement

Do not reuse a previous aesthetic direction within the same conversation or for similar subjects. Each piece must invent its own short design direction grounded in that specific content. Serendipity comes from subject-specific choices, not random decoration.

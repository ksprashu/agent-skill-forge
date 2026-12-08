---
description: "Editorial and illustration habits for long HTML reports. Read when the piece is a review, retrospective, story, or explainer of about 1,500 words or more."
---

# Illustrated long-form HTML

A companion to the atelier process, not a replacement. Still ground the piece in its subject, invent a fresh direction, plan tokens, and avoid AI defaults. These habits make a long read feel like an illustrated feature.

Use them when the piece is a review, retrospective, story, or explainer of about 1,500 words or more. Shorter briefs keep the same HTML and SVG rules, without forcing a chapter structure.

## 1. A feature, not a memo

- The cover headline states the story in plain words. Under it, a 3-bullet verdict so a reader who stops there is done. Example headline: "The branch library stays open, with a smaller staff." Example verdict: "Keep the Saturday hours. Cut the unused evening desk. Decide the budget by Friday."
- Write 5 to 8 short chapters. Each has a chapter number, a headline that says what happens, and one opening line. Use a drop cap on the first chapter only.
- Keep prose blocks to 2–4 sentences, and keep the measure under about 70 characters.

## 2. A visual about every screen

The reader should not scroll a full screen of plain text. Alternate prose with a figure, quote, timeline, table, or bar.

Draw the art as inline SVG, in the report's own palette. It stays crisp, light, offline, and on-palette. Simple flat shapes beat detailed scenes. Do not use stock images or generated pictures for diagrams and icons.

- **One hero illustration** on the cover that tells the whole story as a picture. Example: a set of scales, one pan holding a stack of open hours, the other a smaller stack of staff.
- **A recurring cast of icons.** If the subject has actors (teams, products, places), give each a small consistent SVG glyph and reuse it on quotes, tallies, and timelines.
- **Explanatory diagrams.** Each figure shows a mechanism or a number. Example: a long scroll with one line highlighted, captioned "Most of the weekly note is unread." Caption every figure with the point it makes.

## 3. Data as small visuals

- Tallies as a grid of labelled cells, coloured by outcome.
- Shares as thin horizontal bars with the value at the end. No chart library.
- Events as a vertical timeline: a dot rail, dates, and the important days marked.
- Status as a stamp or tag (keep, narrow, stop). Pair the colour with a word. Never use colour alone.

## 4. Voices

Pull quotes come from real sources, checked word for word. Put the speaker's name and a source citation beside each quote. The speaker's icon is an extra visual identifier, not the attribution. Use one or two large pull quotes. Put the rest on a wall of small cards.

Never invent a quote. Leave out private details such as health, accounts, and travel.

## 5. Palette and type

Paper-and-ink base, plus 2 to 3 semantic accents that carry meaning. Example: red for stop, amber for narrow, teal for keep. Accents encode data. They are not decoration.

Three type roles:

- A characterful display serif for headlines and numbers.
- A readable book serif for prose.
- A clean sans for labels, data, and captions.

## 6. Finish

- One self-contained HTML file. Inline the SVG and CSS. Web fonts are optional and need a serif fallback. The page must work on a phone.
- Every SVG has `role="img"` and an `aria-label` that describes the point, not only the object. Example: "Scales with open hours outweighing staff" rather than "picture of scales".
- Screenshot desktop and mobile before delivering. If any screen is a wall of text, add a figure.

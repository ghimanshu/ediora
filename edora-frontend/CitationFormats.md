# Generated article citations

Citations are generated from saved article authors/title and journal name, volume, issue, pages, publication date and DOI. Editors and visitors no longer enter citation prose; legacy text remains stored for compatibility. Missing values are omitted or represented using the selected CSL style's normal conventions; no DOI, date or page range is invented.

The browser uses citeproc-js 2.4.63 and pinned styles from the [official Citation Style Language repository](https://github.com/citation-style-language/styles). All assets are packaged locally in the ZIP, so formatting requires no external citation service. Live article metadata still comes from the website's internal GET API. Preview and ZIP use the same runtime, styles and locale data; ACM is selected by default.

## Variants

ACM; American Chemical Society; APA 7; ABNT (IBICT NBR 6023); Chicago author-date; Harvard Cite Them Right; IEEE; MLA 9; Turabian notes/bibliography; Vancouver (NLM citation-sequence). ABNT uses Portuguese (Brazil), Harvard uses English (UK), and the others use English (US). Chicago and Turabian have multiple systems; these named variants remove ambiguity. Turabian's official CSL dependent style resolves to its Chicago notes/bibliography parent. See the [Turabian publisher's guide](https://www.chicagomanualofstyle.org/turabian/citation-guide.html) and `src/data/citation-source.json` for exact sources and pinned commit.

Names entered as `Family, Given` preserve explicit family-name grouping; other multi-word author names use the last word as the family name. Single-word names are literal names. The displayed result is a plain-text bibliography entry, so it can be copied without HTML. Numerical styles show a standalone reference number; numbering in a manuscript's full bibliography is determined by that manuscript.

Styles retain their original author/license notices inside the vendored XML. `assets/CITATION_LICENSE.txt` ships with exported websites and contains citeproc-js licensing and CSL attribution. Update the pinned source manifest and matching preview/ZIP assets together when changing styles. Run `npm test` to verify all ten styles, selection behavior and preview/ZIP parity.

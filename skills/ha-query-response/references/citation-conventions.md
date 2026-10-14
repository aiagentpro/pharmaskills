# Citation conventions for health authority responses

Project notes used by `pharmaskills docs check-citations`.

## Marker forms

| Marker | Resolves to |
| --- | --- |
| `[ICH E3 12.3]` | A bibliography entry whose id is `ICH E3` (the section number is a suffix) |
| `[Study report TOX-201]` | A bibliography entry with id `Study report TOX-201` |
| `[Source: fixtures/data.csv]` | A file passed with `--source`, or listed in the bibliography |

## What the checker treats as an assertion paragraph

Any paragraph or list item outside these places: headings, tables, the draft banner, the
restated question, the commitments section, the bibliography, the provenance block and the data
gaps list. Paragraphs shorter than four words are ignored. A paragraph is cited when it holds at
least one marker, and every marker must resolve. A `[DATA NEEDED: ...]` placeholder is not a
marker and does not make a paragraph cited.

## Writing rules

- One assertion per paragraph so the marker sits next to the claim it supports.
- Cite guidance by identifier and section; if the section is uncertain, say so in the
  bibliography entry.
- Cite a data file for every number. A number with no source is removed or becomes a placeholder.
- A claim about what the agency said cites the correspondence file, not memory.

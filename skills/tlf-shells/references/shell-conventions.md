# TLF shell conventions

Notes written for this project. Numbering follows the ICH E3 section 14 pattern (tables and
figures in 14.1 demographic and disposition, 14.2 efficacy, 14.3 safety; listings in 16.2);
verify against ICH E3 and any sponsor standard.

## Numbering

- `Table n.n.n`, `Listing n.n.n`, `Figure n.n.n`; the number is unique across types in one
  index, so a figure that illustrates a table takes the next number in the section.
- The SAP lists planned outputs as `Table 14.1.1 Title (population)`; the index copies the id
  and title exactly.

## Shell layout

- Title line: type, number, title. Then population, source dataset and SAP section.
- Column headers: one per treatment arm with `(N=xx)`, plus Total when relevant.
- Cells hold placeholders (`xx`, `xx.x`, `xx (xx.x)`, `x.xxxx`); never values.
- Rows follow the SAP definition: continuous n, mean (SD), median, min, max; categorical n (%).
- Adverse event tables by system organ class and preferred term: rows `SOC 1`, `PT 1.1`
  indented, columns n (%) per arm, sorted by descending frequency in the final table;
  dictionary and version `[DATA NEEDED: dictionary and version]`.
- Footnotes: percentage denominator, derivation reference, analysis set.
- Figures: describe axes, series, legend, at-risk table, source.

## Index columns

`table_id`, `title` required; `type`, `population`, `source_dataset`, `sap_section`, `file`
recommended. The checker `pharmaskills protocol check-tlf-shells` compares the index with the
SAP planned outputs and optionally with the shell document.

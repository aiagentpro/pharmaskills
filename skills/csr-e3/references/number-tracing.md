# What `pharmaskills docs trace-numbers` does

- Indexes every numeric token of every table in the TLF files (CSV, DOCX tables, RTF, text,
  PDF with `pypdf`). The table id comes from `tlf_index.csv`, the file name or a caption.
- Extracts numbers from the document and ignores section numbers, table and figure references,
  dates, citation numbers, identifiers such as PSK-001 and schedule words (12 weeks, Day 14).
- A number is traced when a table cell rounds to it at the precision printed; the report gives
  table id, file and cell. Anything else is untraceable, exit code 2.
- `n (x%)` pairs are checked for consistency when both appear.

Limits: it proves a value exists in a table, not that the sentence is right; a number copied
from the wrong cell can still trace. Numbers inside images and unsupported formats are not
indexed (the report lists skipped files). It never edits the document or the tables.

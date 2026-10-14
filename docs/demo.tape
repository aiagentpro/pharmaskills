# PharmaSkills demo, recorded with VHS (https://github.com/charmbracelet/vhs).
# Render with:  vhs docs/demo.tape      (writes docs/assets/demo.gif)
# Raw EDC folder to SDTM and Define-XML, then a CSR section with traced numbers.
# Target length: under 30 seconds. All data is the synthetic study PSK-001 shipped in this repository.

Output docs/assets/demo.gif

Set Shell "bash"
Set FontSize 16
Set Width 1200
Set Height 700
Set TypingSpeed 12ms
Set Theme "Dracula"

Hide
Type "export PS1='$ '" Enter
Type "rm -rf /tmp/psk001 && cp -r synthetic/studies/PSK-001 /tmp/psk001 && clear" Enter
Show

Type "# 1. A raw EDC export folder" Enter
Type "ls /tmp/psk001/raw" Enter
Sleep 1500ms

Type "# 2. Raw EDC to SDTM, validation, Define-XML 2.1, reviewer's guide draft" Enter
Type "uv run pharmaskills sdtm run /tmp/psk001 --spec /tmp/psk001/gold/spec.yaml --ct-file tests/fixtures/ct/sdtm_terminology_subset.txt --no-model" Enter
Sleep 4s

Type "# 3. What was written" Enter
Type "ls /tmp/psk001/out /tmp/psk001/out/define" Enter
Sleep 2s

Type "# 4. A CSR section with every number traced to a table" Enter
Type "uv run pharmaskills docs trace-numbers examples/regulatory/csr-e3/out/csr_sections.docx --tlf skills/csr-e3/evals/fixtures/tlf --out /tmp/csr_trace.json" Enter
Sleep 3s

Type "# Drafts for qualified review. Not validated GxP software." Enter
Sleep 2s

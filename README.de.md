<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img alt="PharmaSkills" src="docs/assets/wordmark-light.svg" width="420">
  </picture>
</p>

# PharmaSkills

**Die getestete Engine für KI-Agenten in der Pharmaindustrie.**

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.de.md">Deutsch</a> ·
  <a href="README.fr.md">Français</a>
</p>

> Dies ist eine Übersetzung. Maßgeblich ist die englische [README.md](README.md); die Übersetzung kann hinterherhinken.

PharmaSkills ist ein ganzes Ökosystem, nicht nur eine Sammlung von Skills: 36 Skills, die den Lebenszyklus der Arzneimittelentwicklung kennen, auf einer getesteten deterministischen Engine, einem MCP-Server, Live-Datenconnectoren und Prüfmodulen. Vom Target bis zur Fachinformation: SDTM, Define-XML, ADaM, Prüfpläne, CSRs, E2B(R3)-Sicherheitsfälle und CMC. **Der Agent entwirft. Die Werkzeuge rechnen und prüfen. Sie geben frei.**

| 36 Skills | 104 CLI-Befehle | 115 MCP-Werkzeuge | 18.771 SDTM-Datensätze, 100 % Übereinstimmung |
| :---: | :---: | :---: | :---: |
| neun Lebenszyklus-Phasen | deterministisch, bytegleich | für jeden MCP-Agenten | 0 Fehler in zwei synthetischen Studien |

**Eine Engine für jede Phase.** Die Aufzeichnung unten zeigt sechs echte Läufe mit synthetischen Daten, einen pro Lebenszyklus-Phase: SDTM aus Roh-EDC-Exporten, ein Substanzprofil, eine Erstdosis am Menschen, eine Fallzahl für eine Studie, ein Sicherheitssignal-Screening und Grenzwerte für Verunreinigungen nach ICH Q3A. Jede Zahl stammt aus getestetem Code, nicht vom Modell.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/demo-dark.svg">
    <img alt="Terminalaufzeichnung mit synthetischen Daten, eine Szene pro Lebenszyklus-Phase: pharmaskills sdtm run und bench sdtm erstellen SDTM mit 0 Validierungsfehlern und 100 % Übereinstimmung der Datensätze; chem profile prüft eine Substanz nach Lipinski und Veber; stats hed ermittelt die Erstdosis am Menschen; stats sample-size ergibt 64 pro Arm; stats disproportionality liefert PRR, ROR und IC mit eigenen Einschränkungen; cmc impurity-thresholds liefert die Grenzwerte nach ICH Q3A" src="docs/assets/demo-light.svg" width="100%">
  </picture>
</p>

```bash
uvx pharmaskills setup     # installiert Werkzeuge, 36 Skills und den MCP-Server in jeden gefundenen Agenten
```

> Alles, was PharmaSkills erzeugt, ist ein **Entwurf** zur Prüfung durch qualifizierte Personen. Es ist **keine validierte GxP-Software**. Siehe [DISCLAIMER.md](DISCLAIMER.md).

## Warum PharmaSkills

Die meisten KI-Skills für Pharma sind Prompts. Das Modell liest eine Anweisung, mappt die SDTM-Variablen, wählt die kontrollierten Begriffe, berechnet die Fallzahl und bewertet seine Arbeit selbst. Nichts prüft das, und dieselbe Anfrage kann morgen eine andere Antwort liefern. PharmaSkills überlässt diese Arbeit getestetem Code: In zwei synthetischen Studien führt der Weg von Roh-EDC zu SDTM zu 0 Validierungsfehlern, 100 % Übereinstimmung der Datensätze mit den Referenzdaten und bytegleichen Ergebnissen bei jedem Neuaufbau.

## Ein vollständiges Ökosystem

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ecosystem-dark.svg">
    <img alt="PharmaSkills-Ökosystem: Der Agent nutzt 36 Skills, die 115 MCP-Werkzeuge oder 104 CLI-Befehle auf einer deterministischen Engine mit Live-Datenconnectoren und Prüfmodulen aufrufen, bevor qualifizierte Personen prüfen" src="docs/assets/ecosystem-light.svg" width="100%">
  </picture>
</p>

- **36 Skills**: einer pro Aufgabe im Lebenszyklus, mit der Struktur des Standards, Vorlagen, Referenzen und Ablehnungsregeln.
- **Deterministische Engine**: 104 CLI-Befehle für SDTM, Define-XML 2.1, ADaM, SEND, CDASH, E2B(R3), NCA, Fallzahl, HED, PRR/ROR/IC, Haltbarkeit, ICH-Q3-Grenzwerte und ICER. Gleiche Eingaben, gleiche Ausgaben.
- **MCP-Server**: 115 Werkzeuge für Claude Code, Codex, Cursor, Gemini CLI, OpenCode oder jeden MCP-Client.
- **Live-Datenconnectoren**: PubMed, ClinicalTrials.gov, openFDA (FAERS), DailyMed, Open Targets, UniProt, ChEMBL und CDISC Library. Aussagen tragen Quellenkennungen wie PMID und NCT.
- **Prüfmodule**: Pflichtabschnitte für ICH E3, M4, M11, IB, PBRER und DSUR; jede Zahl im CSR bis zur Tabelle zurückverfolgt; Estimands; Elemente und Lesbarkeit der Einwilligung; Zitate; personenbezogene Daten.
- **Evaluierungen und Benchmarks**: 197 Evaluierungsfälle (54 adversarial), 26 Sicherheits- und Ehrlichkeitstests, Referenzberechnungen und ein Regressionsschutz.
- **Synthetische Studien und Beispiele**: zwei vollständige synthetische Studien (PSK-001, PSK-002) und ein eingechecktes Beispiel pro Skill.
- **Leitplanken und Audit-Trail**: Entwurfsbanner auf jedem Dokument, `[DATA NEEDED]` statt erfundener Werte und ein Manifest mit SHA-256-Hashes zu jedem Bericht.

## Was Sie damit tun können

- **Aus Roh-EDC ein Studiendatenpaket machen**: `pharmaskills sdtm run` erzeugt SDTM-Datensätze, die Mapping-Spezifikation, Define-XML 2.1 und einen Entwurf des Reviewer's Guide und validiert und repariert in einer Schleife. `adam build` leitet ADSL und ADAE ab.
- **Prüfpläne und Analysepläne, deren Zahlen stimmen**: `stats sample-size` stimmt mit veröffentlichten Referenzwerten überein, `protocol check-estimands` prüft die fünf Attribute aus ICH E9(R1).
- **Berichte mit nachverfolgbaren Zahlen**: `docs trace-numbers` verknüpft jede Zahl im CSR mit ihrer Quelltabelle, `docs check-structure` prüft die Gliederung.
- **Vom Sicherheitsfall zu E2B(R3)**: `safety build-e2b` und `validate-e2b`. `stats disproportionality` berechnet PRR, ROR und IC aus openFDA FAERS.
- **Zahlen für Discovery, Präklinik und CMC aus Code**: `chem profile`, `stats nca`, `stats hed`, `cmc impurity-thresholds` und `stats shelf-life`.

## Installation und Agent verbinden

Ein Befehl genügt (benötigt [uv](https://docs.astral.sh/uv/)). Er installiert Werkzeug, Skills und MCP-Server in jeden gefundenen Agenten und führt anschließend `doctor` aus:

```bash
uvx pharmaskills setup                       # alle Agenten auf diesem Rechner
uvx pharmaskills setup --agent claude-code   # oder gezielt: codex, cursor, gemini-cli, opencode
uvx pharmaskills setup --dry-run             # zeigt nur die Änderungen
```

Claude Code von Hand verbinden: `claude mcp add pharmaskills -- uvx pharmaskills mcp serve`. Für andere Clients gibt `pharmaskills mcp install --client <agent> --dry-run` den genauen Eintrag aus. Fragen Sie dann in einem Klon dieses Repositorys (`git clone https://github.com/aiagentpro/pharmaskills`, dort liegen die synthetischen Studien) Ihren Agenten:

> Mappe die Roh-EDC-Exporte in `synthetic/studies/PSK-001/raw` auf SDTM und zeige mir die Mappings, die geprüft werden müssen.

## Vertrauen und Leitplanken

- **Entwürfe, keine validierte Software**: nicht konform mit 21 CFR Part 11 oder EU-GMP Annex 11. Der Skill `csv-gamp5` erklärt, wie Sie das Werkzeug für Ihren Einsatzzweck validieren.
- **Deterministisch**: gleiche Eingaben ergeben auf jedem Betriebssystem bytegleiche Ausgaben.
- **Nichts erfunden**: fehlende Eingaben werden zu `[DATA NEEDED: ...]`.
- **Lokal und privat**: keine Telemetrie. Connectoren fragen nur öffentliche Quellen ab.
- **Keine lizenzierten Inhalte**: MedDRA, WHODrug, SNOMED CT und UMLS sind nicht enthalten.

Den vollständigen Skill-Katalog und die Benchmarks finden Sie in der englischen [README.md](README.md#skill-catalogue).

## Mehr erfahren

[Dokumentation](https://aiagentpro.github.io/pharmaskills/) · [Schnellstart](docs/quickstart.md) · [CLI-Referenz](docs/reference/cli.md) · [MCP-Werkzeuge](docs/reference/mcp-tools.md) · [Mitwirken](CONTRIBUTING.md) · [Übersetzungsleitfaden](docs/translations.md) · [Änderungen](CHANGELOG.md)

Verwenden Sie nur synthetische Daten: niemals echte Patientendaten, vertrauliche Dokumente oder lizenzierte Wörterbuchinhalte in Issues oder Fixtures. Melden Sie Sicherheitsprobleme vertraulich ([SECURITY.md](SECURITY.md)).

## Lizenz

Code: Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Beispiele und synthetische Daten: CC BY 4.0.

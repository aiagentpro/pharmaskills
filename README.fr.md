<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img alt="PharmaSkills" src="docs/assets/wordmark-light.svg" width="420">
  </picture>
</p>

# PharmaSkills

**Le moteur testé pour les agents IA dans l'industrie pharmaceutique.**

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.de.md">Deutsch</a> ·
  <a href="README.fr.md">Français</a>
</p>

> Ceci est une traduction. La référence est le [README.md](README.md) en anglais ; la traduction peut avoir du retard.

PharmaSkills est un écosystème complet, pas seulement un ensemble de skills : 36 skills qui connaissent le cycle de vie du développement du médicament, au-dessus d'un moteur déterministe testé, d'un serveur MCP, de connecteurs de données en direct et de vérificateurs. De la cible au RCP : SDTM, Define-XML, ADaM, protocoles, CSR, cas de sécurité E2B(R3) et CMC. **L'agent rédige. Les outils calculent et vérifient. Vous relisez.**

| 36 skills | 104 commandes CLI | 115 outils MCP | 18 771 enregistrements SDTM, 100 % de concordance |
| :---: | :---: | :---: | :---: |
| neuf étapes du cycle de vie | déterministes, identiques à l'octet | pour tout agent MCP | 0 erreur sur deux études synthétiques |

**Un moteur pour chaque étape.** L'enregistrement ci-dessous montre six exécutions réelles sur données synthétiques, une par étape du cycle de vie : SDTM construit à partir d'exports EDC bruts, un profil de composé, une première dose chez l'humain, une taille d'échantillon pour un essai, un criblage de signaux de sécurité et les seuils d'impuretés ICH Q3A. Chaque chiffre vient de code testé, pas du modèle.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/demo-dark.svg">
    <img alt="Enregistrement de terminal sur données synthétiques, une scène par étape du cycle de vie : pharmaskills sdtm run et bench sdtm construisent le SDTM avec 0 erreur de validation et 100 % de correspondance des enregistrements ; chem profile évalue un composé selon Lipinski et Veber ; stats hed calcule la première dose chez l'humain ; stats sample-size donne 64 par bras ; stats disproportionality donne PRR, ROR et IC avec ses propres réserves ; cmc impurity-thresholds donne les seuils ICH Q3A" src="docs/assets/demo-light.svg" width="100%">
  </picture>
</p>

```bash
uvx pharmaskills setup     # installe les outils, les 36 skills et le serveur MCP dans chaque agent trouvé
```

> Tout ce que produit PharmaSkills est un **brouillon** destiné à une relecture par une personne qualifiée. Ce **n'est pas un logiciel validé GxP**. Voir [DISCLAIMER.md](DISCLAIMER.md).

## Pourquoi PharmaSkills

La plupart des skills d'IA pour la pharma sont des prompts. Le modèle lit une consigne, mappe les variables SDTM, choisit les termes contrôlés, calcule l'effectif et note son propre travail. Rien ne le vérifie, et la même demande peut donner une autre réponse demain. PharmaSkills confie ce travail à du code testé : sur deux études synthétiques, de l'EDC brut au SDTM avec 0 erreur de validation, 100 % de concordance des enregistrements avec les jeux de référence et des résultats identiques à l'octet à chaque reconstruction.

## Un écosystème complet

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ecosystem-dark.svg">
    <img alt="Écosystème PharmaSkills : l'agent utilise 36 skills, qui appellent 115 outils MCP ou 104 commandes CLI sur un moteur déterministe alimenté par des connecteurs de données en direct et des vérificateurs, avant la relecture par une personne qualifiée" src="docs/assets/ecosystem-light.svg" width="100%">
  </picture>
</p>

- **36 skills** : une par tâche du cycle de vie, avec la structure de la norme, des modèles, des références et des règles de refus.
- **Moteur déterministe** : 104 commandes CLI pour SDTM, Define-XML 2.1, ADaM, SEND, CDASH, E2B(R3), NCA, effectif, HED, PRR/ROR/IC, durée de conservation, limites ICH Q3 et ICER. Mêmes entrées, mêmes sorties.
- **Serveur MCP** : 115 outils pour Claude Code, Codex, Cursor, Gemini CLI, OpenCode ou tout client MCP.
- **Connecteurs de données en direct** : PubMed, ClinicalTrials.gov, openFDA (FAERS), DailyMed, Open Targets, UniProt, ChEMBL et CDISC Library. Les affirmations portent des identifiants de source comme PMID et NCT.
- **Vérificateurs** : sections obligatoires ICH E3, M4, M11, IB, PBRER et DSUR ; chaque chiffre du CSR relié à son tableau ; estimands ; éléments et lisibilité du consentement ; citations ; données personnelles.
- **Évaluations et benchmarks** : 197 cas d'évaluation (54 adversariaux), 26 tests de sécurité et d'honnêteté, des calculs de référence et une garde contre les régressions.
- **Études synthétiques et exemples** : deux études synthétiques complètes (PSK-001, PSK-002) et un exemple versionné par skill.
- **Garde-fous et piste d'audit** : bandeau de brouillon sur chaque document, `[DATA NEEDED]` au lieu de valeurs inventées et un manifeste avec empreintes SHA-256 pour chaque rapport.

## Ce que vous pouvez en faire

- **Transformer l'EDC brut en dossier de données d'étude** : `pharmaskills sdtm run` produit les jeux SDTM, la spécification de mapping, Define-XML 2.1 et un brouillon du guide du relecteur, puis valide et corrige en boucle. `adam build` dérive ADSL et ADAE.
- **Des protocoles et des plans dont les chiffres tiennent** : `stats sample-size` concorde avec des valeurs de référence publiées et `protocol check-estimands` vérifie les cinq attributs de l'ICH E9(R1).
- **Des rapports où chaque chiffre est tracé** : `docs trace-numbers` relie chaque chiffre du CSR à son tableau source et `docs check-structure` vérifie le plan.
- **Du cas de sécurité à l'E2B(R3)** : `safety build-e2b` et `validate-e2b`. `stats disproportionality` calcule PRR, ROR et IC à partir d'openFDA FAERS.
- **Des chiffres de découverte, de préclinique et de CMC calculés par du code** : `chem profile`, `stats nca`, `stats hed`, `cmc impurity-thresholds` et `stats shelf-life`.

## Installation et connexion de votre agent

Une seule commande (nécessite [uv](https://docs.astral.sh/uv/)). Elle installe l'outil, les skills et le serveur MCP dans chaque agent trouvé, puis lance `doctor` :

```bash
uvx pharmaskills setup                       # tous les agents de cette machine
uvx pharmaskills setup --agent claude-code   # ou un seul : codex, cursor, gemini-cli, opencode
uvx pharmaskills setup --dry-run             # affiche seulement les changements
```

Connexion manuelle à Claude Code : `claude mcp add pharmaskills -- uvx pharmaskills mcp serve`. Pour les autres clients, `pharmaskills mcp install --client <agent> --dry-run` affiche l'entrée exacte. Ensuite, dans un clone de ce dépôt (`git clone https://github.com/aiagentpro/pharmaskills`, qui contient les études synthétiques), demandez à votre agent :

> Mappe en SDTM les exports EDC bruts de `synthetic/studies/PSK-001/raw` et montre-moi les mappings à relire.

## Confiance et garde-fous

- **Des brouillons, pas un logiciel validé** : non conforme au 21 CFR Part 11 ni à l'annexe 11 des BPF de l'UE. La skill `csv-gamp5` explique comment le valider pour votre usage.
- **Déterministe** : les mêmes entrées donnent des sorties identiques à l'octet sur tout système d'exploitation.
- **Rien d'inventé** : les entrées manquantes deviennent `[DATA NEEDED: ...]`.
- **Local et privé** : aucune télémétrie. Les connecteurs n'interrogent que des sources publiques.
- **Aucun contenu sous licence** : MedDRA, WHODrug, SNOMED CT et UMLS ne sont pas inclus.

Le catalogue complet des skills et les benchmarks se trouvent dans le [README.md](README.md#skill-catalogue) en anglais.

## En savoir plus

[Site de documentation](https://aiagentpro.github.io/pharmaskills/) · [Démarrage rapide](docs/quickstart.md) · [Référence CLI](docs/reference/cli.md) · [Outils MCP](docs/reference/mcp-tools.md) · [Contribuer](CONTRIBUTING.md) · [Guide de traduction](docs/translations.md) · [Modifications](CHANGELOG.md)

Utilisez uniquement des données synthétiques : jamais de données réelles de patients, de documents confidentiels ni de contenu de dictionnaires sous licence dans les issues ou les fixtures. Signalez les problèmes de sécurité en privé ([SECURITY.md](SECURITY.md)).

## Licence

Code : Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Exemples et données synthétiques : CC BY 4.0.

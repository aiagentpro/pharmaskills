<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img alt="PharmaSkills" src="docs/assets/wordmark-light.svg" width="420">
  </picture>
</p>

# PharmaSkills

**El motor probado para agentes de IA en la industria farmacéutica.**

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.de.md">Deutsch</a> ·
  <a href="README.fr.md">Français</a>
</p>

> Esta es una traducción. El texto de referencia es el [README.md](README.md) en inglés; la traducción puede ir con retraso.

PharmaSkills es un ecosistema completo, no solo un conjunto de skills: 36 skills que conocen el ciclo de vida del desarrollo de medicamentos, sobre un motor determinista probado, un servidor MCP, conectores de datos en vivo y verificadores. Del target a la ficha técnica: SDTM, Define-XML, ADaM, protocolos, CSR, casos de seguridad E2B(R3) y CMC. **El agente redacta. Las herramientas calculan y verifican. Tú revisas.**

| 36 skills | 104 comandos de la CLI | 115 herramientas MCP | 18.771 registros SDTM, 100% de coincidencia |
| :---: | :---: | :---: | :---: |
| nueve etapas del ciclo de vida | deterministas, idénticos byte a byte | para cualquier agente MCP | 0 errores en dos estudios sintéticos |

**Un motor para cada etapa.** La grabación de abajo son seis ejecuciones reales con datos sintéticos, una por etapa del ciclo de vida: SDTM a partir de exportaciones de EDC sin procesar, un perfil de compuesto, una primera dosis en humanos, un tamaño de muestra para un ensayo, un cribado de señales de seguridad y los límites de impurezas de ICH Q3A. Cada número sale de código probado, no del modelo.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/demo-dark.svg">
    <img alt="Grabación de terminal con datos sintéticos, una escena por etapa del ciclo de vida: pharmaskills sdtm run y bench sdtm construyen SDTM con 0 errores de validación y 100 % de coincidencia de registros; chem profile evalúa un compuesto según Lipinski y Veber; stats hed calcula la primera dosis en humanos; stats sample-size da 64 por brazo; stats disproportionality da PRR, ROR e IC con sus propias advertencias; cmc impurity-thresholds da los límites de ICH Q3A" src="docs/assets/demo-light.svg" width="100%">
  </picture>
</p>

```bash
uvx pharmaskills setup     # instala las herramientas, las 36 skills y el servidor MCP en cada agente que encuentre
```

> Todo lo que produce PharmaSkills es un **borrador** para revisión por personal cualificado. **No es software validado GxP**. Consulta [DISCLAIMER.md](DISCLAIMER.md).

## Por qué PharmaSkills

La mayoría de las skills de IA para farma son prompts. El modelo lee una instrucción, mapea las variables SDTM, elige los términos controlados, calcula el tamaño muestral y califica su propio trabajo. Nada lo comprueba, y la misma petición puede dar otra respuesta mañana. PharmaSkills deja ese trabajo a código probado: en dos estudios sintéticos, de EDC sin procesar a SDTM con 0 errores de validación, 100% de coincidencia de registros con los datasets de referencia y resultados idénticos byte a byte en cada reconstrucción.

## Un ecosistema completo

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ecosystem-dark.svg">
    <img alt="Ecosistema de PharmaSkills: el agente usa 36 skills, que llaman a 115 herramientas MCP o 104 comandos de la CLI sobre un motor determinista con conectores de datos en vivo y verificadores, antes de la revisión por personal cualificado" src="docs/assets/ecosystem-light.svg" width="100%">
  </picture>
</p>

- **36 skills**: una por tarea del ciclo de vida, con la estructura de la norma, plantillas, referencias y reglas de rechazo.
- **Motor determinista**: 104 comandos de la CLI para SDTM, Define-XML 2.1, ADaM, SEND, CDASH, E2B(R3), NCA, tamaño muestral, HED, PRR/ROR/IC, vida útil, límites ICH Q3 e ICER. Mismas entradas, mismas salidas.
- **Servidor MCP**: 115 herramientas para Claude Code, Codex, Cursor, Gemini CLI, OpenCode o cualquier cliente MCP.
- **Conectores de datos en vivo**: PubMed, ClinicalTrials.gov, openFDA (FAERS), DailyMed, Open Targets, UniProt, ChEMBL y CDISC Library. Las afirmaciones llevan identificadores de fuente como PMID o NCT.
- **Verificadores**: secciones obligatorias de ICH E3, M4, M11, IB, PBRER y DSUR; cada cifra del CSR trazada hasta su tabla; estimandos; elementos y legibilidad del consentimiento; citas; datos personales.
- **Evaluaciones y benchmarks**: 197 casos de evaluación (54 adversariales), 26 pruebas de seguridad y honestidad, cálculos de referencia y un guardián de regresiones.
- **Estudios sintéticos y ejemplos**: dos estudios sintéticos completos (PSK-001, PSK-002) y un ejemplo publicado por skill.
- **Salvaguardas y trazabilidad**: banner de borrador en cada documento, `[DATA NEEDED]` en lugar de valores inventados y un manifiesto con hashes SHA-256 para cada informe.

## Qué puedes hacer

- **Convertir EDC sin procesar en un paquete de datos del estudio**: `pharmaskills sdtm run` genera los datasets SDTM, la especificación de mapeo, Define-XML 2.1 y un borrador de la guía del revisor, y valida y repara en bucle. `adam build` deriva ADSL y ADAE.
- **Protocolos y planes con cifras que cuadran**: `stats sample-size` coincide con valores de referencia publicados y `protocol check-estimands` verifica los cinco atributos de ICH E9(R1).
- **Informes con cada cifra trazada**: `docs trace-numbers` vincula cada número del CSR con su tabla de origen y `docs check-structure` revisa la estructura.
- **De un caso de seguridad a E2B(R3)**: `safety build-e2b` y `validate-e2b`. `stats disproportionality` calcula PRR, ROR e IC a partir de openFDA FAERS.
- **Cifras de descubrimiento, preclínica y CMC calculadas por código**: `chem profile`, `stats nca`, `stats hed`, `cmc impurity-thresholds` y `stats shelf-life`.

## Instalación y conexión con tu agente

Un solo comando (requiere [uv](https://docs.astral.sh/uv/)). Instala la herramienta, las skills y el servidor MCP en cada agente que encuentre y después ejecuta `doctor`:

```bash
uvx pharmaskills setup                       # todos los agentes de esta máquina
uvx pharmaskills setup --agent claude-code   # o uno concreto: codex, cursor, gemini-cli, opencode
uvx pharmaskills setup --dry-run             # solo muestra los cambios
```

Conexión manual con Claude Code: `claude mcp add pharmaskills -- uvx pharmaskills mcp serve`. Para otros clientes, `pharmaskills mcp install --client <agent> --dry-run` muestra la configuración exacta. Después, en un clon de este repositorio (`git clone https://github.com/aiagentpro/pharmaskills`, donde están los estudios sintéticos), pide a tu agente:

> Mapea a SDTM las exportaciones EDC sin procesar de `synthetic/studies/PSK-001/raw` y muéstrame los mapeos que necesitan revisión.

## Confianza y salvaguardas

- **Borradores, no software validado**: no cumple 21 CFR Part 11 ni el Anexo 11 de las GMP de la UE. La skill `csv-gamp5` explica cómo validarlo para tu uso.
- **Determinista**: las mismas entradas dan salidas idénticas byte a byte en cualquier sistema operativo.
- **Sin invenciones**: las entradas que faltan se convierten en `[DATA NEEDED: ...]`.
- **Local y privado**: sin telemetría. Los conectores solo consultan fuentes públicas.
- **Sin contenido con licencia**: no incluye MedDRA, WHODrug, SNOMED CT ni UMLS.

El catálogo completo de skills y los benchmarks están en el [README.md](README.md#skill-catalogue) en inglés.

## Más información

[Sitio de documentación](https://aiagentpro.github.io/pharmaskills/) · [Inicio rápido](docs/quickstart.md) · [Referencia de la CLI](docs/reference/cli.md) · [Herramientas MCP](docs/reference/mcp-tools.md) · [Cómo contribuir](CONTRIBUTING.md) · [Guía de traducción](docs/translations.md) · [Cambios](CHANGELOG.md)

Usa solo datos sintéticos: nunca pongas datos reales de pacientes, documentos confidenciales ni contenido de diccionarios con licencia en issues o fixtures. Informa de los problemas de seguridad de forma privada ([SECURITY.md](SECURITY.md)).

## Licencia

Código: Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Ejemplos y datos sintéticos: CC BY 4.0.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
    <img alt="PharmaSkills" src="docs/assets/wordmark-light.svg" width="420">
  </picture>
</p>

# PharmaSkills

**O motor testado para agentes de IA na indústria farmacêutica.**

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a> ·
  <a href="README.ko.md">한국어</a> · <a href="README.es.md">Español</a> ·
  <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.de.md">Deutsch</a> ·
  <a href="README.fr.md">Français</a>
</p>

> Esta é uma tradução. A referência é o [README.md](README.md) em inglês; a tradução pode estar desatualizada.

PharmaSkills é um ecossistema completo, não apenas um conjunto de skills: 36 skills que conhecem o ciclo de vida do desenvolvimento de medicamentos, sobre um motor determinístico testado, um servidor MCP, conectores de dados ao vivo e verificadores. Do alvo à bula: SDTM, Define-XML, ADaM, protocolos, CSRs, casos de segurança E2B(R3) e CMC. **O agente redige. As ferramentas calculam e verificam. Você revisa.**

| 36 skills | 104 comandos de CLI | 115 ferramentas MCP | 18.771 registros SDTM, 100% de correspondência |
| :---: | :---: | :---: | :---: |
| nove etapas do ciclo de vida | determinísticos, idênticos byte a byte | para qualquer agente MCP | 0 erros em dois estudos sintéticos |

**Um motor para cada etapa.** A gravação abaixo mostra seis execuções reais com dados sintéticos, uma por etapa do ciclo de vida: SDTM gerado a partir de exportações brutas de EDC, um perfil de composto, uma primeira dose em humanos, um tamanho de amostra para um estudo, uma triagem de sinais de segurança e os limites de impurezas da ICH Q3A. Cada número vem de código testado, não do modelo.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/demo-dark.svg">
    <img alt="Gravação de terminal com dados sintéticos, uma cena por etapa do ciclo de vida: pharmaskills sdtm run e bench sdtm geram SDTM com 0 erros de validação e 100% de correspondência de registros; chem profile avalia um composto pelos critérios de Lipinski e Veber; stats hed calcula a primeira dose em humanos; stats sample-size retorna 64 por braço; stats disproportionality fornece PRR, ROR e IC com as próprias ressalvas; cmc impurity-thresholds fornece os limites da ICH Q3A" src="docs/assets/demo-light.svg" width="100%">
  </picture>
</p>

```bash
uvx pharmaskills setup     # instala as ferramentas, as 36 skills e o servidor MCP em cada agente encontrado
```

> Tudo o que o PharmaSkills produz é um **rascunho** para revisão por profissional qualificado. **Não é software validado GxP**. Consulte [DISCLAIMER.md](DISCLAIMER.md).

## Por que PharmaSkills

A maioria das skills de IA para a indústria farmacêutica são prompts. O modelo lê uma instrução, mapeia as variáveis SDTM, escolhe os termos controlados, calcula o tamanho amostral e avalia o próprio trabalho. Nada confere, e o mesmo pedido pode dar outra resposta amanhã. O PharmaSkills entrega esse trabalho a código testado: em dois estudos sintéticos, de EDC bruto a SDTM com 0 erros de validação, 100% de correspondência de registros com os datasets de referência e resultados idênticos byte a byte a cada reconstrução.

## Um ecossistema completo

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ecosystem-dark.svg">
    <img alt="Ecossistema PharmaSkills: o agente usa 36 skills, que chamam 115 ferramentas MCP ou 104 comandos de CLI sobre um motor determinístico com conectores de dados ao vivo e verificadores, antes da revisão por profissional qualificado" src="docs/assets/ecosystem-light.svg" width="100%">
  </picture>
</p>

- **36 skills**: uma por tarefa do ciclo de vida, com a estrutura da norma, modelos, referências e regras de recusa.
- **Motor determinístico**: 104 comandos de CLI para SDTM, Define-XML 2.1, ADaM, SEND, CDASH, E2B(R3), NCA, tamanho amostral, HED, PRR/ROR/IC, prazo de validade, limites ICH Q3 e ICER. Mesmas entradas, mesmas saídas.
- **Servidor MCP**: 115 ferramentas para Claude Code, Codex, Cursor, Gemini CLI, OpenCode ou qualquer cliente MCP.
- **Conectores de dados ao vivo**: PubMed, ClinicalTrials.gov, openFDA (FAERS), DailyMed, Open Targets, UniProt, ChEMBL e CDISC Library. As afirmações trazem identificadores de fonte como PMID e NCT.
- **Verificadores**: seções obrigatórias de ICH E3, M4, M11, IB, PBRER e DSUR; cada número do CSR rastreado até sua tabela; estimandos; elementos e legibilidade do TCLE; citações; dados pessoais.
- **Avaliações e benchmarks**: 197 casos de avaliação (54 adversariais), 26 testes de segurança e honestidade, cálculos de referência e uma proteção contra regressões.
- **Estudos sintéticos e exemplos**: dois estudos sintéticos completos (PSK-001, PSK-002) e um exemplo publicado por skill.
- **Salvaguardas e trilha de auditoria**: aviso de rascunho em cada documento, `[DATA NEEDED]` em vez de valores inventados e um manifesto com hashes SHA-256 para cada relatório.

## O que você pode fazer

- **Transformar EDC bruto em um pacote de dados do estudo**: `pharmaskills sdtm run` gera os datasets SDTM, a especificação de mapeamento, Define-XML 2.1 e um rascunho do guia do revisor, validando e corrigindo em ciclo. `adam build` deriva ADSL e ADAE.
- **Protocolos e planos com números que fecham**: `stats sample-size` confere com valores de referência publicados e `protocol check-estimands` verifica os cinco atributos do ICH E9(R1).
- **Relatórios com cada número rastreado**: `docs trace-numbers` liga cada número do CSR à tabela de origem e `docs check-structure` verifica a estrutura.
- **De um caso de segurança ao E2B(R3)**: `safety build-e2b` e `validate-e2b`. `stats disproportionality` calcula PRR, ROR e IC a partir do openFDA FAERS.
- **Números de descoberta, pré-clínico e CMC calculados por código**: `chem profile`, `stats nca`, `stats hed`, `cmc impurity-thresholds` e `stats shelf-life`.

## Instalação e conexão com o seu agente

Um único comando (requer [uv](https://docs.astral.sh/uv/)). Ele instala a ferramenta, as skills e o servidor MCP em cada agente encontrado e depois executa `doctor`:

```bash
uvx pharmaskills setup                       # todos os agentes desta máquina
uvx pharmaskills setup --agent claude-code   # ou um específico: codex, cursor, gemini-cli, opencode
uvx pharmaskills setup --dry-run             # apenas mostra as mudanças
```

Conexão manual com o Claude Code: `claude mcp add pharmaskills -- uvx pharmaskills mcp serve`. Para outros clientes, `pharmaskills mcp install --client <agent> --dry-run` mostra a configuração exata. Depois, em um clone deste repositório (`git clone https://github.com/aiagentpro/pharmaskills`, onde ficam os estudos sintéticos), peça ao seu agente:

> Mapeie para SDTM as exportações EDC brutas de `synthetic/studies/PSK-001/raw` e mostre os mapeamentos que precisam de revisão.

## Confiança e salvaguardas

- **Rascunhos, não software validado**: não atende ao 21 CFR Part 11 nem ao Anexo 11 das BPF da UE. A skill `csv-gamp5` explica como validá-lo para o seu uso.
- **Determinístico**: as mesmas entradas geram saídas idênticas byte a byte em qualquer sistema operacional.
- **Nada inventado**: entradas ausentes viram `[DATA NEEDED: ...]`.
- **Local e privado**: sem telemetria. Os conectores consultam apenas fontes públicas.
- **Sem conteúdo licenciado**: MedDRA, WHODrug, SNOMED CT e UMLS não estão incluídos.

O catálogo completo de skills e os benchmarks estão no [README.md](README.md#skill-catalogue) em inglês.

## Saiba mais

[Site da documentação](https://aiagentpro.github.io/pharmaskills/) · [Início rápido](docs/quickstart.md) · [Referência da CLI](docs/reference/cli.md) · [Ferramentas MCP](docs/reference/mcp-tools.md) · [Como contribuir](CONTRIBUTING.md) · [Guia de tradução](docs/translations.md) · [Alterações](CHANGELOG.md)

Use apenas dados sintéticos: nunca coloque dados reais de pacientes, documentos confidenciais ou conteúdo de dicionários licenciados em issues ou fixtures. Relate problemas de segurança de forma privada ([SECURITY.md](SECURITY.md)).

## Licença

Código: Apache-2.0 ([LICENSE](LICENSE), [NOTICE](NOTICE)). Exemplos e dados sintéticos: CC BY 4.0.

# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills docs``: structure, numbers, ICF, readability, banner and PII commands."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from pharmaskills._meta import NAME
from pharmaskills.banners import banner_text
from pharmaskills.docs import builders
from pharmaskills.docs.checks import check_structure, document_headings, structure_payload
from pharmaskills.docs.citations import CitationError, check_citations, load_domains
from pharmaskills.docs.icf import IcfRulesError, check_icf, load_rules
from pharmaskills.docs.numbers import trace_numbers
from pharmaskills.docs.pii import detect_pii
from pharmaskills.docs.readability import ReadabilityError, analyse
from pharmaskills.docs.reader import UnsupportedDocument, read_text
from pharmaskills.standards import StandardError, list_standards
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
OutOpt = Annotated[Path | None, typer.Option("--out", help="Write the full JSON report here.")]

app = typer.Typer(
    help="Document checks: structure, numbers, ICF, readability, PII.", no_args_is_help=True
)


def _fail(msg: str, json_out: bool, code: Exit = Exit.ERROR) -> None:
    emit(Result(ok=False, summary=msg, exit_code=code), json_out)


def _out_path(out: Path | None, source: Path, command: str) -> Path:
    return out if out is not None else Path.cwd() / f"{source.stem}.{command}.json"


@app.command("check-structure")
def check_structure_cmd(
    file: Annotated[Path, typer.Argument(help="DOCX, Markdown or text file.")],
    standard: Annotated[str, typer.Option("--standard", help="Standard id, e.g. ich-e3.")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Check a document's headings against a standard's section list."""
    if not file.is_file():
        _fail(f"file not found: {file}", json_out)
        return
    try:
        report, std = check_structure(file, standard)
        n = len(document_headings(file, std))
    except StandardError as exc:
        _fail(f"{exc} (known: {', '.join(list_standards())})", json_out)
        return
    except (UnsupportedDocument, OSError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    data = structure_payload(report, std, file.name, n)
    path = write_json_report(_out_path(out, file, "structure"), data)
    summary = (
        f"{std.id}: {len(report.present)} present, {len(report.missing_required)} missing "
        f"required, {len(report.missing_optional)} missing optional, "
        f"{len(report.out_of_order)} out of order"
    )
    if report.missing_required:
        summary += "\nmissing required: " + ", ".join(report.missing_required[:40])
    if report.out_of_order:
        summary += "\nout of order: " + ", ".join(report.out_of_order[:20])
    emit(
        Result(report.passed, summary, data, path, Exit.OK if report.passed else Exit.VALIDATION),
        json_out,
    )


@app.command("trace-numbers")
def trace_numbers_cmd(
    doc: Annotated[Path, typer.Argument(help="Document to trace (DOCX, Markdown, text).")],
    tlf: Annotated[
        list[Path], typer.Option("--tlf", help="TLF file or folder (CSV, DOCX, RTF, text, PDF).")
    ],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Verify every number in DOC appears in the TLF outputs; exit 2 if any does not."""
    if not doc.is_file():
        _fail(f"file not found: {doc}", json_out)
        return
    try:
        report = trace_numbers(doc, list(tlf))
    except (UnsupportedDocument, OSError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    data = report.to_dict()
    path = write_json_report(_out_path(out, doc, "trace"), data)
    lines = [
        f"traced {len(report.traced)}, untraceable {len(report.untraceable)}, "
        f"inconsistent percentages {len(report.inconsistent)} "
        f"({report.tables_indexed} tables indexed)"
    ]
    for u in report.untraceable[:15]:
        lines.append(f"  untraceable line {u['line']}: {u['number']}  [{u['context'][:70]}]")
    if len(report.untraceable) > 15:
        lines.append(f"  ... {len(report.untraceable) - 15} more in the report")
    lines += [f"  note: {m}" for m in report.messages[:5]]
    emit(
        Result(
            report.passed,
            "\n".join(lines),
            data,
            path,
            Exit.OK if report.passed else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("check-icf")
def check_icf_cmd(
    doc: Annotated[Path, typer.Argument(help="Informed consent form (DOCX, Markdown, text).")],
    elements_file: Annotated[
        Path | None, typer.Option("--elements-file", help="Custom evidence rules YAML.")
    ] = None,
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Check the 21 CFR 50.25 elements of informed consent by wording evidence."""
    if not doc.is_file():
        _fail(f"file not found: {doc}", json_out)
        return
    try:
        rules = load_rules(elements_file)
        report = check_icf(doc, rules)
    except (IcfRulesError, UnsupportedDocument, OSError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    data = report.to_dict()
    path = write_json_report(_out_path(out, doc, "icf"), data)
    present = sum(1 for e in report.elements if e["present"])
    summary = f"{present}/{len(report.elements)} elements found"
    if report.missing_basic:
        summary += "\nmissing basic elements: " + ", ".join(report.missing_basic)
    for c in report.additional_checks:
        if not c["present"]:
            summary += f"\nplacebo check failed: {c['label']}"
    emit(
        Result(report.passed, summary, data, path, Exit.OK if report.passed else Exit.VALIDATION),
        json_out,
    )


@app.command("readability")
def readability_cmd(
    doc: Annotated[Path, typer.Argument(help="Document to score.")],
    target_grade: Annotated[
        float, typer.Option("--target-grade", help="Maximum acceptable grade level.")
    ] = 8.0,
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Flesch-Kincaid grade and Flesch reading ease; exit 2 when above the target grade."""
    if not doc.is_file():
        _fail(f"file not found: {doc}", json_out)
        return
    try:
        result = analyse(read_text(doc), target_grade)
    except (ReadabilityError, UnsupportedDocument, OSError) as exc:
        _fail(str(exc), json_out)
        return
    data = result.to_dict()
    data["document"] = doc.name
    path = write_json_report(_out_path(out, doc, "readability"), data)
    summary = (
        f"grade {result.grade:.1f} (target {target_grade:g}), reading ease {result.ease:.1f}, "
        f"{result.words} words, {result.sentences} sentences: "
        f"{'pass' if result.passed else 'flag'}"
    )
    emit(
        Result(result.passed, summary, data, path, Exit.OK if result.passed else Exit.VALIDATION),
        json_out,
    )


@app.command("banner")
def banner_cmd(
    apply: Annotated[
        Path | None, typer.Option("--apply", help="Markdown or DOCX file to receive the banner.")
    ] = None,
    json_out: JsonOpt = False,
) -> None:
    """Print the draft banner, or insert banner and provenance into a file (idempotent)."""
    if apply is None:
        emit(Result(True, banner_text(), {"banner": banner_text()}), json_out)
        return
    if not apply.is_file():
        _fail(f"file not found: {apply}", json_out)
        return
    suffix = apply.suffix.lower()
    try:
        if suffix == ".docx":
            changed = builders.apply_banner_docx(apply)
        elif suffix in {".md", ".markdown"}:
            changed = builders.apply_banner_markdown(apply)
        else:
            _fail(f"unsupported file type {suffix!r}: use Markdown or DOCX", json_out)
            return
    except Exception as exc:  # noqa: BLE001 - corrupt DOCX and similar
        _fail(f"cannot apply banner to {apply.name}: {exc}", json_out)
        return
    msg = "banner and provenance inserted" if changed else "banner already present; unchanged"
    emit(Result(True, f"{apply.name}: {msg}", {"file": str(apply), "changed": changed}), json_out)


@app.command("detect-pii")
def detect_pii_cmd(
    path: Annotated[Path, typer.Argument(help="File or folder to scan.")],
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Find personal identifiers (types, files, lines only); exit 2 when any are found."""
    try:
        report = detect_pii(path)
    except (FileNotFoundError, OSError) as exc:
        _fail(str(exc), json_out)
        return
    data = report.to_dict()
    report_path = write_json_report(
        out if out is not None else Path.cwd() / f"{path.stem or 'scan'}.pii.json", data
    )
    if report.passed:
        summary = f"no personal identifiers detected in {report.files_scanned} files"
    else:
        by_file: dict[str, int] = {}
        for f in report.findings:
            by_file[f.file] = by_file.get(f.file, 0) + 1
        top = sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        summary = (
            f"{len(report.findings)} findings {report.counts()} in {len(by_file)} files\n"
            + "\n".join(f"  {f}: {n}" for f, n in top)
            + f"\n{data['recommendation']}"
        )
    emit(
        Result(
            report.passed, summary, data, report_path, Exit.OK if report.passed else Exit.VALIDATION
        ),
        json_out,
    )


@app.command("build")
def docs_build(
    source: Annotated[Path, typer.Argument(help="Markdown file to convert.")],
    out: Annotated[
        Path | None, typer.Option("--out", help="DOCX path (default: next to source).")
    ] = None,
    title: Annotated[str, typer.Option("--title", help="Document title.")] = "Draft document",
    skill: Annotated[
        str, typer.Option("--skill", help="Skill name for the provenance block.")
    ] = NAME,
    json_out: JsonOpt = False,
) -> None:
    """Build a DOCX from Markdown: real heading styles, draft banner, provenance, header rows."""
    from pharmaskills.banners import Provenance

    try:
        text = read_text(source)
    except (OSError, UnsupportedDocument) as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    target = out or source.with_suffix(".docx")
    # never overwrite the user's source Markdown with the bannered copy
    write_md = source.resolve() != target.with_suffix(".md").resolve()
    docx_path, md_path = builders.build_docx(
        text,
        target,
        title=title,
        provenance=Provenance(skill=skill, inputs=[source.name]),
        write_markdown=write_md,
    )
    emit(
        Result(
            ok=True,
            summary=f"wrote {docx_path}" + (f" and {md_path}" if md_path else ""),
            data={"docx": str(docx_path), "markdown": str(md_path) if md_path else None},
        ),
        json_out,
    )


@app.command("check-citations")
def check_citations_cmd(
    file: Annotated[Path, typer.Argument(help="Narrative document (DOCX, Markdown, text).")],
    source: Annotated[
        list[Path] | None,
        typer.Option("--source", help="Supplied source file a [Source: ...] marker may cite."),
    ] = None,
    require_commitments: Annotated[
        bool,
        typer.Option("--require-commitments", help="Commitments must be in their own section."),
    ] = False,
    require_official_links: Annotated[
        bool,
        typer.Option("--require-official-links", help="Links must be on official domains."),
    ] = False,
    require_effective_date: Annotated[
        bool,
        typer.Option("--require-effective-date", help="Effective date stated or marked unknown."),
    ] = False,
    domains_file: Annotated[
        Path | None, typer.Option("--domains-file", help="Custom official domains YAML.")
    ] = None,
    out: OutOpt = None,
    json_out: JsonOpt = False,
) -> None:
    """Check each assertion paragraph carries a resolvable citation; exit 2 when not."""
    if not file.is_file():
        _fail(f"file not found: {file}", json_out)
        return
    try:
        report = check_citations(
            file,
            list(source or []),
            require_commitments=require_commitments,
            require_official_links=require_official_links,
            require_effective_date=require_effective_date,
            domains=load_domains(domains_file),
        )
    except (CitationError, UnsupportedDocument, OSError, ValueError) as exc:
        _fail(str(exc), json_out)
        return
    data = report.to_dict()
    path = write_json_report(_out_path(out, file, "citations"), data)
    lines = [
        f"{report.cited}/{report.paragraphs_checked} assertion paragraphs cited, "
        f"{len(report.uncited)} uncited, {len(report.unresolved)} unresolved markers"
    ]
    for u in report.uncited[:15]:
        lines.append(f"  uncited line {u['line']}: {u['text'][:80]}")
    for r in report.unresolved[:15]:
        lines.append(f"  unresolved line {r['line']}: [{r['marker']}]")
    if require_official_links or report.unofficial_links or report.paywalled_links:
        lines.append(
            f"links {len(report.links)}, unofficial {len(report.unofficial_links)}, "
            f"paywalled {len(report.paywalled_links)}"
        )
    lines += [f"  {m}" for m in report.messages]
    emit(
        Result(
            report.passed,
            "\n".join(lines),
            data,
            path,
            Exit.OK if report.passed else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("official-host")
def docs_official_host(
    url: Annotated[str, typer.Argument(help="URL to check against the official domain list.")],
    domains_file: Annotated[Path | None, typer.Option("--domains-file")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Exit 0 when the URL's host is on the official domain list, 2 otherwise."""
    from urllib.parse import urlparse

    from pharmaskills.docs.citations import CitationError, _host_matches, load_domains

    try:
        policy = load_domains(domains_file)
    except CitationError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    parsed = urlparse(url)
    host = parsed.hostname or ""
    ok = parsed.scheme == "https" and _host_matches(host, policy.official)
    paywalled = _host_matches(host, policy.paywalled)
    reason = "official" if ok else ("paywalled" if paywalled else "not on the official list")
    emit(
        Result(
            ok=ok and not paywalled,
            summary=f"{host or url}: {reason}",
            data={"host": host, "official": ok, "paywalled": paywalled},
            exit_code=Exit.OK if ok and not paywalled else Exit.VALIDATION,
        ),
        json_out,
    )

# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""The ``pharmaskills`` command line (Typer). Exit codes: 0 ok, 1 runtime error, 2 validation."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Annotated

import typer

from pharmaskills import _meta
from pharmaskills.util.output import Exit, Result, emit, write_json_report

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

app = typer.Typer(
    name=_meta.NAME,
    help=f"{_meta.DISPLAY_NAME}: {_meta.TAGLINE}",
    no_args_is_help=True,
    add_completion=False,
)

# group name -> (module that provides ``app``, one-line help, epic that delivers it)
GROUPS: dict[str, tuple[str, str, str]] = {
    "sdtm": (
        "pharmaskills.cli_sdtm",
        "SDTM mapper: profile, propose, build, validate, repair",
        "E2",
    ),
    "ct": ("pharmaskills.cli_ct", "CDISC controlled terminology: sync, lookup, codelist", "E2"),
    "define": ("pharmaskills.cli_define", "Define-XML 2.1: build, validate, render", "E2"),
    "send": ("pharmaskills.cli_send", "SEND conformance validation via CDISC CORE", "E3"),
    "adam": ("pharmaskills.cli_adam", "ADaM derivation build and test", "E4"),
    "docs": ("pharmaskills.cli_docs", "Document checks: structure, numbers, ICF, PII", "E3"),
    "stats": (
        "pharmaskills.cli_stats",
        "Calculators: sample size, NCA, HED, PRR, shelf life",
        "E3",
    ),
    "chem": ("pharmaskills.cli_chem", "Chemistry profile and structural alerts (RDKit)", "E3"),
    "cmc": ("pharmaskills.cli_cmc", "CMC: impurity thresholds, solvent limits, stability", "E3"),
    "safety": ("pharmaskills.cli_safety", "Safety: E2B(R3) build and validate, criteria", "E3"),
    "reg": ("pharmaskills.cli_reg", "Regulatory: IND checklist, CTD map", "E3"),
    "connectors": ("pharmaskills.cli_connectors", "Public data connectors", "E3"),
    "mcp": ("pharmaskills.cli_mcp", "MCP server: serve and install", "E3"),
    "quality": (
        "pharmaskills.cli_quality",
        "Quality checks: CAPA fields, Part 11 and Annex 11 checklist",
        "E5",
    ),
    "lit": ("pharmaskills.cli_lit", "Literature review checks: PRISMA counts, screening log", "E4"),
    "trials": (
        "pharmaskills.cli_trials",
        "Trial landscape and feasibility from ClinicalTrials.gov",
        "E4",
    ),
    "protocol": (
        "pharmaskills.cli_protocol",
        "Protocol checks: estimands, schedule of activities",
        "E4",
    ),
    "cdash": ("pharmaskills.cli_cdash", "CDASH eCRF mapping and checks", "E4"),
    "pubmed": ("pharmaskills.cli_pubmed", "PubMed helpers (alias of connectors pubmed)", "E3"),
    "bench": ("pharmaskills.cli_bench", "Benchmarks and tool accuracy suite", "E6"),
}


def _version(value: bool) -> None:
    if value:
        typer.echo(f"{_meta.NAME} {_meta.VERSION}")
        raise typer.Exit()


@app.callback()
def _root(
    version: Annotated[
        bool, typer.Option("--version", callback=_version, is_eager=True, help="Show version.")
    ] = False,
) -> None:
    """PharmaSkills command line."""


def _stub(name: str, help_text: str, epic: str) -> typer.Typer:
    sub = typer.Typer(name=name, help=f"{help_text} (planned in {epic}).", no_args_is_help=True)

    @sub.callback()
    def _group() -> None:
        """Group placeholder."""

    @sub.command("status")
    def status() -> None:
        """Report that this group is not delivered yet."""
        typer.echo(f"{name}: not available in this build (delivered in {epic})")
        raise typer.Exit(code=int(Exit.ERROR))

    return sub


def _register_groups() -> None:
    for name, (module, help_text, epic) in GROUPS.items():
        try:
            mod = importlib.import_module(module)
            sub = mod.app
        except ModuleNotFoundError as exc:
            if exc.name != module:
                raise
            sub = _stub(name, help_text, epic)
        app.add_typer(sub, name=name, help=help_text)


# ---------------------------------------------------------------- doctor


@app.command()
def doctor(
    json_out: JsonOpt = False,
    no_network: Annotated[bool, typer.Option("--no-network", help="Skip network probe.")] = False,
) -> None:
    """Check Python, CORE, CT cache, network and installed agents."""
    from pharmaskills import doctor as dr

    checks = dr.run_doctor(network=not no_network)
    failed = any(c.status == "fail" for c in checks)
    emit(
        Result(
            ok=not failed,
            summary=dr.summarize(checks),
            data={"checks": dr.as_dicts(checks)},
            exit_code=Exit.VALIDATION if failed else Exit.OK,
        ),
        json_out,
    )


# ---------------------------------------------------------------- setup


@app.command()
def setup(
    agent: Annotated[
        list[str] | None,
        typer.Option(
            "--agent",
            help="claude-code, codex, cursor, gemini-cli or opencode (repeatable). "
            "Default: every agent found on this machine.",
        ),
    ] = None,
    scope: Annotated[
        str, typer.Option("--scope", help="user (default, all projects) or project.")
    ] = "user",
    no_tool: Annotated[
        bool, typer.Option("--no-tool", help="Do not install the CLI as a persistent tool.")
    ] = False,
    no_mcp: Annotated[
        bool, typer.Option("--no-mcp", help="Do not register the MCP server.")
    ] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Show what would change.")] = False,
    json_out: JsonOpt = False,
) -> None:
    """One command: install the tool, the skills and the MCP server, then run doctor."""
    from pharmaskills import setup_cmd
    from pharmaskills.cli_mcp import CLIENTS

    if scope not in ("user", "project"):
        emit(
            Result(ok=False, summary="scope must be user or project", exit_code=Exit.VALIDATION),
            json_out,
        )
        return
    unknown = [a for a in agent or [] if a not in CLIENTS]
    if unknown:
        emit(
            Result(
                ok=False,
                summary=f"unknown agent {', '.join(unknown)}; choose from {', '.join(CLIENTS)}",
                exit_code=Exit.VALIDATION,
            ),
            json_out,
        )
        return
    chosen = list(dict.fromkeys(agent or setup_cmd.detect_agents()))
    if not chosen:
        emit(
            Result(
                ok=False,
                summary="no supported agent found on this machine; "
                f"pass --agent <{'|'.join(CLIENTS)}>",
                exit_code=Exit.VALIDATION,
            ),
            json_out,
        )
        return
    steps = setup_cmd.run_setup(
        chosen, scope, dry_run=dry_run, with_tool=not no_tool, with_mcp=not no_mcp
    )
    failed = any(s.status == "fail" for s in steps)
    emit(
        Result(
            ok=not failed,
            summary=setup_cmd.render(steps, dry_run),
            data={"agents": chosen, "scope": scope, "steps": setup_cmd.as_dicts(steps)},
            exit_code=Exit.VALIDATION if failed else Exit.OK,
        ),
        json_out,
    )


# ---------------------------------------------------------------- skills

skills_app = typer.Typer(help="Skill registry and lint.", no_args_is_help=True)
app.add_typer(skills_app, name="skills")


@skills_app.command("list")
def skills_list(json_out: JsonOpt = False) -> None:
    """List skills from SKILL.md frontmatter."""
    from pharmaskills.skilltools.registry import load_registry

    reg = load_registry()
    lines = [f"{s.id:28s} {s.stage:20s} tier {s.tier}  {s.min_version}" for s in reg] or [
        "no skills found"
    ]
    emit(
        Result(
            ok=True,
            summary=f"{len(reg)} skills\n" + "\n".join(lines),
            data={"skills": [s.model_dump() for s in reg]},
        ),
        json_out,
    )


@skills_app.command("lint")
def skills_lint(
    skill: Annotated[str | None, typer.Option("--skill", help="Lint one skill id.")] = None,
    json_out: JsonOpt = False,
    report: Annotated[Path | None, typer.Option("--report", help="Write JSON report.")] = None,
) -> None:
    """Lint skills against the authoring contract (PRD s8)."""
    from pharmaskills.skilltools.lint import lint_all
    from pharmaskills.skilltools.registry import find_repo_root

    root = find_repo_root()
    issues = lint_all(root, only=skill)
    payload = {"issues": [i.__dict__ for i in issues], "count": len(issues)}
    path = write_json_report(report, payload) if report else None
    ok = not issues
    summary = "skill lint: ok" if ok else "skill lint failed:\n" + "\n".join(str(i) for i in issues)
    emit(
        Result(
            ok=ok,
            summary=summary,
            data=payload,
            report_path=path,
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


@skills_app.command("route")
def skills_route(
    plan: Annotated[Path, typer.Argument(help="Plan file (Markdown or text) with skill:<id>.")],
    json_out: JsonOpt = False,
) -> None:
    """Verify every skill:<id> routing reference in a plan exists in the skill registry."""
    import re

    from pharmaskills.skilltools.registry import find_repo_root, load_registry

    if not plan.is_file():
        emit(Result(ok=False, summary=f"file not found: {plan}", exit_code=Exit.ERROR), json_out)
        return
    root = find_repo_root()
    if not (root / "skills").is_dir():
        root = find_repo_root(Path(__file__).resolve().parent)
    registry = load_registry(root)
    if not registry:
        emit(
            Result(
                ok=False,
                summary="skill registry not found: run inside the repository",
                exit_code=Exit.ERROR,
            ),
            json_out,
        )
        return
    text = plan.read_text(encoding="utf-8", errors="replace")
    refs = sorted(set(re.findall(r"\bskill:([a-z0-9][a-z0-9-]*)", text)))
    known = {s.id for s in registry}
    unknown = [r for r in refs if r not in known]
    problems = [f"unknown skill: {r}" for r in unknown]
    if not refs:
        problems.append("no skill:<id> routing references found in the plan")
    ok = not problems
    payload = {"references": refs, "unknown": unknown, "known": [r for r in refs if r in known]}
    summary = (
        f"{len(refs)} skill references, all in the registry"
        if ok
        else "skill routing failed:\n" + "\n".join(f"  {p}" for p in problems)
    )
    emit(
        Result(ok=ok, summary=summary, data=payload, exit_code=Exit.OK if ok else Exit.VALIDATION),
        json_out,
    )


AgentOpt = Annotated[
    str,
    typer.Option(
        "--agent", help="claude-code, codex, cursor, gemini-cli or opencode.", show_default=False
    ),
]
SkillOpt = Annotated[
    list[str] | None, typer.Option("--skill", help="Skill id (repeatable); default all.")
]
DestOpt = Annotated[
    Path | None, typer.Option("--dest", help="Skills folder; overrides the agent table.")
]
ScopeOpt = Annotated[str, typer.Option("--scope", help="project or user.")]
DryOpt = Annotated[bool, typer.Option("--dry-run", help="Show what would change.")]


def _skills_change(
    verb: str,
    agent: str,
    skill: list[str] | None,
    dest: Path | None,
    scope: str,
    dry_run: bool,
    json_out: bool,
) -> None:
    from pharmaskills.skilltools import installer

    try:
        target = installer.resolve_dest(agent, scope, dest)
        if verb == "install":
            report = installer.install_skills(agent, target, skill, dry_run)
        else:
            report = installer.uninstall_skills(agent, target, skill, dry_run)
    except installer.InstallError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.VALIDATION), json_out)
        return
    prefix = "would " if dry_run else ""
    lines = [f"  {prefix}{a.status:10s} {a.skill}" for a in report.actions]
    head = f"skills {verb} for {agent} into {report.dest}"
    emit(
        Result(
            ok=True,
            summary=head + "\n" + "\n".join(lines),
            data=report.as_dict(),
        ),
        json_out,
    )


@skills_app.command("install")
def skills_install(
    agent: AgentOpt,
    skill: SkillOpt = None,
    dest: DestOpt = None,
    scope: ScopeOpt = "project",
    dry_run: DryOpt = False,
    json_out: JsonOpt = False,
) -> None:
    """Copy skills (no evals) into an agent's skills folder. Idempotent."""
    _skills_change("install", agent, skill, dest, scope, dry_run, json_out)


@skills_app.command("uninstall")
def skills_uninstall(
    agent: AgentOpt,
    skill: SkillOpt = None,
    dest: DestOpt = None,
    scope: ScopeOpt = "project",
    dry_run: DryOpt = False,
    json_out: JsonOpt = False,
) -> None:
    """Remove installed skills (those named, or all recorded in the install marker)."""
    _skills_change("uninstall", agent, skill, dest, scope, dry_run, json_out)


@skills_app.command("check-version")
def skills_check_version(
    skill_id: Annotated[str, typer.Argument(help="Skill id.")], json_out: JsonOpt = False
) -> None:
    """Compare a skill's min_pharmaskills with the installed version (exit 2 when too old)."""
    from pharmaskills.skilltools import installer

    try:
        ok, required, installed = installer.check_skill_version(skill_id)
    except installer.InstallError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    summary = (
        f"{skill_id}: ok (requires >= {required or 'any'}, installed {installed})"
        if ok
        else f"{skill_id}: needs pharmaskills >= {required}, installed {installed}; "
        f"upgrade with `uv tool upgrade {_meta.NAME}`"
    )
    emit(
        Result(
            ok=ok,
            summary=summary,
            data={"skill": skill_id, "required": required, "installed": installed},
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


# ---------------------------------------------------------------- qa

qa_app = typer.Typer(help="Repository quality guards.", no_args_is_help=True)
app.add_typer(qa_app, name="qa")


@qa_app.command("dash-check")
def qa_dash_check(
    path: Annotated[Path, typer.Argument(help="Directory to scan.")] = Path("."),
    json_out: JsonOpt = False,
) -> None:
    """Fail if any em dash or en dash appears in repository text."""
    from pharmaskills.qa.dashcheck import scan

    root = path.resolve()
    hits = scan(root)
    data = {"hits": [{"path": str(h.path.relative_to(root)), "line": h.line} for h in hits]}
    ok = not hits
    summary = (
        "dash check: ok"
        if ok
        else "dash check failed:\n"
        + "\n".join(f"{h['path']}:{h['line']}" for h in data["hits"][:50])
    )
    emit(
        Result(ok=ok, summary=summary, data=data, exit_code=Exit.OK if ok else Exit.VALIDATION),
        json_out,
    )


@qa_app.command("license-guard")
def qa_license_guard(
    path: Annotated[Path, typer.Argument(help="Directory to scan.")] = Path("."),
    deps: Annotated[bool, typer.Option("--deps", help="Also check dependency licences.")] = False,
    json_out: JsonOpt = False,
) -> None:
    """Fail on dictionary-like files without the PSK-DICT header (and optionally bad licences)."""
    from pharmaskills.qa import licenseguard as lg

    root = path.resolve()
    issues = lg.scan_dictionaries(root)
    if deps:
        issues += lg.check_dependency_licenses(
            [
                "typer",
                "pydantic",
                "pyyaml",
                "polars",
                "pyreadstat",
                "python-docx",
                "openpyxl",
                "lxml",
                "httpx",
                "mcp",
                "jsonschema",
                "rdkit",
                "cdisc-rules-engine",
            ]
        )
    ok = not issues
    summary = (
        "licence guard: ok" if ok else "licence guard failed:\n" + "\n".join(str(i) for i in issues)
    )
    emit(
        Result(
            ok=ok,
            summary=summary,
            data={"issues": [i.__dict__ for i in issues]},
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


# ---------------------------------------------------------------- eval

eval_app = typer.Typer(help="Run skill evaluations (PRD s14).", no_args_is_help=True)
app.add_typer(eval_app, name="eval")


@eval_app.command("run")
def eval_run(
    skill: Annotated[str | None, typer.Option("--skill", help="Only this skill id.")] = None,
    mode: Annotated[
        str, typer.Option("--mode", help="deterministic (replay) or model (headless agent).")
    ] = "deterministic",
    model: Annotated[str, typer.Option("--model", help="Model name recorded and passed.")] = "",
    results_dir: Annotated[Path | None, typer.Option("--results-dir")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Run eval cases and write results under bench/results/<date>/."""
    from pharmaskills.config import load_settings
    from pharmaskills.evalharness import runner
    from pharmaskills.evalharness.rubric import ClaudeCodeJudge
    from pharmaskills.skilltools.registry import find_repo_root

    if mode not in ("deterministic", "model"):
        emit(Result(ok=False, summary=f"unknown mode {mode!r}", exit_code=Exit.ERROR), json_out)
    settings = load_settings()
    root = find_repo_root()
    agent = (
        runner.ClaudeCodeRunner(model or settings.eval.reference_model) if mode == "model" else None
    )
    judge = ClaudeCodeJudge(settings.eval.judge_model) if mode == "model" else None
    results, spent = runner.run_all(
        root,
        only=skill,
        mode=mode,
        agent=agent,
        judge=judge,
        cost_cap_usd=settings.eval.cost_cap_usd if mode == "model" else None,
    )
    out_root = results_dir or (root / "bench" / "results")
    jpath, mpath = runner.write_results(results, out_root, mode, model, spent)
    failing = [r for r in results if not r.meets_threshold]
    summary = runner.to_markdown(results, mode, model, spent)
    if not results:
        summary += "\nno skills found\n"
    emit(
        Result(
            ok=not failing,
            summary=summary,
            data=json.loads(jpath.read_text()),
            report_path=str(jpath),
            exit_code=Exit.VALIDATION if failing else Exit.OK,
        ),
        json_out,
    )


_register_groups()


def main() -> None:
    app()


if __name__ == "__main__":
    main()

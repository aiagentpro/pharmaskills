# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic execution of an approved mapping spec over raw data (no model, no codegen).

Every operation of the mapping DSL is implemented here and nowhere else. The only code that
runs is this module; specs are data.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import polars as pl

from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm import dates, units
from pharmaskills.sdtm.expr import ExprError, parse_expression
from pharmaskills.sdtm.metadata import DomainMeta, SdtmigMetadata, load_metadata
from pharmaskills.sdtm.order import OrderError, order_variables
from pharmaskills.sdtm.spec import DomainSpec, Spec, StudyConfig, VarSpec

FILE_COL = "__file"
ROW_COL = "__row"
STUDY_SOURCE = "study.trial_summary"
SUPP_COLUMNS = [
    "STUDYID",
    "RDOMAIN",
    "USUBJID",
    "IDVAR",
    "IDVARVAL",
    "QNAM",
    "QLABEL",
    "QVAL",
    "QORIG",
    "QEVAL",
]
INTEGER_SUFFIXES = ("SEQ", "DY")
MAX_CHAR_LENGTH = 200


class BuildError(RuntimeError):
    """A structural problem that prevents a domain from being built."""


@dataclass
class BuildIssue:
    domain: str
    variable: str
    severity: str  # error | warning | info
    code: str
    message: str
    count: int = 1

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class Dataset:
    name: str  # AE, SUPPAE
    label: str
    df: pl.DataFrame
    meta: DomainMeta | None
    domain: str  # parent domain (AE for SUPPAE)
    supp: bool = False
    lineage: pl.DataFrame | None = None

    def column_labels(self, md: SdtmigMetadata) -> dict[str, str]:
        dm = md.domain("SUPPQUAL" if self.supp else self.domain)
        labels: dict[str, str] = {}
        for c in self.df.columns:
            v = dm.var(c) if dm else None
            labels[c] = (v.label if v else c)[:40]
        return labels

    def is_numeric(self, col: str) -> bool:
        return self.df.schema[col].is_numeric()

    def char_length(self, col: str) -> int:
        longest = max((len(str(v)) for v in self.df[col].to_list() if v is not None), default=1)
        return max(1, min(MAX_CHAR_LENGTH, longest))


@dataclass
class BuildResult:
    datasets: dict[str, Dataset] = field(default_factory=dict)
    issues: list[BuildIssue] = field(default_factory=list)
    ct_version: str = ""

    @property
    def errors(self) -> list[BuildIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def ok(self) -> bool:
        return not self.errors


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        v = value.strip()
        return v if v != "" else None
    return value


class _Context:
    """Per-domain execution state."""

    def __init__(self, name: str, spec: DomainSpec, df: pl.DataFrame) -> None:
        self.name = name
        self.spec = spec
        self.df = df
        self.derived: set[str] = set()
        self.raw_cols: set[str] = set(df.columns)
        self.dmap: dict[str, str] = {}  # derived variable -> column holding it


class Engine:
    def __init__(
        self,
        spec: Spec,
        study: StudyConfig,
        raw: dict[str, pl.DataFrame],
        ct: CTPackage | None = None,
        metadata: SdtmigMetadata | None = None,
    ) -> None:
        self.spec = spec
        self.study = study
        self.raw = raw
        self.ct = ct
        self.md = metadata or load_metadata()
        self.issues: list[BuildIssue] = []
        self.ref: dict[str, dict[str, str | None]] = {}  # USUBJID -> reference dates
        self._seen_issue: set[tuple[str, str, str, str]] = set()

    # ------------------------------------------------------------------ issues
    def _issue(
        self, domain: str, var: str, severity: str, code: str, msg: str, count: int = 1
    ) -> None:
        key = (domain, var, code, msg)
        if key in self._seen_issue:
            return
        self._seen_issue.add(key)
        self.issues.append(BuildIssue(domain, var, severity, code, msg, count))

    # ------------------------------------------------------------------ build
    def build(self) -> BuildResult:
        result = BuildResult(ct_version=self.ct.version if self.ct else "")
        order = sorted(self.spec.domains, key=lambda d: (d != "DM", d != "TS", d))
        for name in order:
            dspec = self.spec.domains[name]
            try:
                ds, supps = self._build_domain(name, dspec)
            except BuildError as exc:
                self._issue(name, "", "error", "B000", str(exc))
                continue
            result.datasets[name] = ds
            for s in supps:
                result.datasets[s.name] = s
        result.issues = self.issues
        return result

    # ------------------------------------------------------------------ domain
    def _source_frame(self, name: str, dspec: DomainSpec) -> pl.DataFrame:
        if dspec.source == STUDY_SOURCE:
            rows = [
                {
                    "TSPARMCD": t.tsparmcd,
                    "TSPARM": t.tsparm,
                    "TSVAL": t.tsval or None,
                    "TSVALCD": t.tsvalcd or None,
                    "TSVCDREF": t.tsvcdref or None,
                    "TSVCDVER": t.tsvcdver or None,
                    "TSGRPID": t.tsgrpid or None,
                }
                for t in self.study.trial_summary
            ]
            df = (
                pl.DataFrame(rows, infer_schema_length=None)
                if rows
                else pl.DataFrame({"TSPARMCD": []}, schema={"TSPARMCD": pl.Utf8})
            )
            return df.with_columns(pl.lit("study.yaml").alias(FILE_COL)).with_row_index(
                ROW_COL, offset=1
            )
        if dspec.source not in self.raw:
            raise BuildError(f"source file {dspec.source!r} not found among {sorted(self.raw)}")
        df = self.raw[dspec.source]
        return df.with_columns(pl.lit(dspec.source).alias(FILE_COL)).with_row_index(
            ROW_COL, offset=1
        )

    def _apply_joins(self, name: str, dspec: DomainSpec, df: pl.DataFrame) -> pl.DataFrame:
        for j in dspec.joins:
            right = self.raw.get(j.file)
            if right is None:
                raise BuildError(f"join file {j.file!r} not found among {sorted(self.raw)}")
            on = {j.on: j.on} if isinstance(j.on, str) else dict(j.on)
            for left_col, right_col in on.items():
                if left_col not in df.columns:
                    raise BuildError(f"join key {left_col!r} not in {dspec.source}")
                if right_col not in right.columns:
                    raise BuildError(f"join key {right_col!r} not in {j.file}")
            rkeys = list(on.values())
            dup = right.height - right.unique(subset=rkeys, keep="first").height
            if dup:
                self._issue(
                    name,
                    j.file,
                    "warning",
                    "B008",
                    f"join to {j.file} on {rkeys} had {dup} duplicate key rows; first kept",
                    dup,
                )
            uniq = right.unique(subset=rkeys, keep="first", maintain_order=True)
            rename = {c: f"{j.file}.{c}" for c in uniq.columns}
            uniq = uniq.rename(rename)
            df = df.join(
                uniq,
                left_on=list(on.keys()),
                right_on=[f"{j.file}.{c}" for c in rkeys],
                how="left",
                maintain_order="left",
            )
        return df

    def _apply_transpose(self, name: str, dspec: DomainSpec, df: pl.DataFrame) -> pl.DataFrame:
        t = dspec.transpose
        assert t is not None
        for c in t.id:
            if c not in df.columns:
                raise BuildError(f"transpose id column {c!r} not in source")
        frames: list[pl.DataFrame] = []
        for col, consts in t.columns.items():
            if col not in df.columns:
                raise BuildError(f"transpose column {col!r} not in source")
            part = df.select([*t.id, FILE_COL, ROW_COL, pl.col(col).alias(t.value_column)])
            part = part.with_columns(pl.lit(col).alias(t.source_column_name))
            for cname, cval in consts.items():
                part = part.with_columns(pl.lit(None if cval is None else str(cval)).alias(cname))
            frames.append(part.filter(pl.col(t.value_column).is_not_null()))
        out = pl.concat(frames, how="vertical_relaxed") if frames else df.head(0)
        return out.sort([ROW_COL, t.source_column_name], maintain_order=True)

    def _build_domain(self, name: str, dspec: DomainSpec) -> tuple[Dataset, list[Dataset]]:
        meta = self.md.domain(name)
        if meta is None:
            raise BuildError(f"domain {name} is not defined in SDTMIG {self.md.version}")
        df = self._source_frame(name, dspec)
        df = self._apply_joins(name, dspec, df)
        if dspec.transpose is not None:
            df = self._apply_transpose(name, dspec, df)
        ctx = _Context(name, dspec, df)
        self._row_filter_and_distinct(ctx)
        try:
            ordered = order_variables(name, dspec, ctx.raw_cols)
        except OrderError as exc:
            raise BuildError(str(exc)) from exc
        for var in ordered:
            vspec = dspec.variables[var]
            if vspec.op == "supp":
                raise BuildError(f"{name}.{var}: op 'supp' belongs in the domain 'supp' list")
            try:
                series = self._run_op(ctx, var, vspec)
            except BuildError:
                raise
            except Exception as exc:
                self._issue(name, var, "error", "B010", f"{vspec.op} failed: {exc}")
                series = pl.Series(var, [None] * ctx.df.height, dtype=pl.Utf8)
            col = f"__d__{var}" if var in ctx.raw_cols else var
            ctx.df = ctx.df.with_columns(series.alias(col))
            ctx.dmap[var] = col
            ctx.derived.add(var)
            if name == "DM" and var in ("RFSTDTC", "RFXSTDTC", "RFENDTC", "RFXENDTC", "RFICDTC"):
                self._update_ref(ctx, var)
        supps = self._build_supp(ctx, meta)
        ds = self._finalise(ctx, meta)
        return ds, supps

    def _update_ref(self, ctx: _Context, var: str) -> None:
        if "USUBJID" not in ctx.dmap:
            return
        for u, v in zip(
            ctx.df[ctx.dmap["USUBJID"]].to_list(), ctx.df[ctx.dmap[var]].to_list(), strict=True
        ):
            if u is not None:
                self.ref.setdefault(u, {})[var] = v

    def _row_filter_and_distinct(self, ctx: _Context) -> None:
        d = ctx.spec
        if d.row_filter:
            try:
                expr = parse_expression(d.row_filter)
            except ExprError as exc:
                raise BuildError(f"{ctx.name}: row_filter: {exc}") from exc
            keep = [
                bool(expr.evaluate(self._env(ctx, row))) for row in ctx.df.iter_rows(named=True)
            ]
            removed = keep.count(False)
            ctx.df = ctx.df.filter(pl.Series(keep, dtype=pl.Boolean))
            if removed:
                self._issue(
                    ctx.name,
                    "",
                    "info",
                    "B011",
                    f"row_filter removed {removed} source rows",
                    removed,
                )
        if d.distinct:
            for c in d.distinct:
                if c not in ctx.df.columns:
                    raise BuildError(f"{ctx.name}: distinct column {c!r} not in source")
            before = ctx.df.height
            ctx.df = ctx.df.unique(subset=d.distinct, keep="first", maintain_order=True)
            if before - ctx.df.height:
                self._issue(
                    ctx.name,
                    "",
                    "info",
                    "B011",
                    f"distinct on {d.distinct} removed {before - ctx.df.height} duplicate rows",
                    before - ctx.df.height,
                )

    # ------------------------------------------------------------------ column resolution
    def _env(self, ctx: _Context, row: dict[str, Any]) -> dict[str, Any]:
        """Expression environment: raw columns by name, derived variables as ``v_NAME`` (and by
        plain name when it does not collide with a raw column)."""
        env: dict[str, Any] = {}
        for k, v in row.items():
            if k.startswith("__d__"):
                continue
            env[k] = _clean(v)
            if "." in k:
                env[k.replace(".", "__")] = _clean(v)
        for var, col in ctx.dmap.items():
            env[f"v_{var}"] = _clean(row.get(col))
            if var not in ctx.raw_cols:
                env[var] = _clean(row.get(col))
        return env

    def _resolve(self, ctx: _Context, ref: str, prefer: str = "raw") -> str:
        """Column holding ``ref``. See ``order.py`` for the reference semantics."""
        if ref.startswith("@"):
            name = ref[1:]
            if name in ctx.dmap:
                return ctx.dmap[name]
            raise BuildError(f"{ctx.name}: derived variable {name!r} is not available yet")
        if "." in ref:
            file, col = ref.split(".", 1)
            if file == ctx.spec.source and col in ctx.raw_cols:
                return col
            if ref in ctx.raw_cols:
                return ref
        else:
            derived = ctx.dmap.get(ref)
            raw = ref if ref in ctx.raw_cols else None
            order = (derived, raw) if prefer == "derived" else (raw, derived)
            for cand in order:
                if cand:
                    return cand
        raise BuildError(
            f"{ctx.name}: source column {ref!r} not found; available: "
            f"{[c for c in ctx.df.columns if not c.startswith('__')][:25]}"
        )

    def _values(self, ctx: _Context, ref: str, prefer: str = "raw") -> list[Any]:
        return [_clean(v) for v in ctx.df[self._resolve(ctx, ref, prefer)].to_list()]

    # ------------------------------------------------------------------ dispatch
    def _run_op(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        handlers: dict[str, Callable[[_Context, str, VarSpec], pl.Series]] = {
            "direct": self._op_direct,
            "constant": self._op_constant,
            "concat": self._op_concat,
            "ct_map": self._op_ct_map,
            "iso8601": self._op_iso8601,
            "study_day": self._op_study_day,
            "seq": self._op_seq,
            "epoch": self._op_epoch,
            "lookup": self._op_lookup,
            "unit_convert": self._op_unit_convert,
            "baseline_flag": self._op_baseline_flag,
            "expr": self._op_expr,
        }
        fn = handlers.get(vs.op)
        if fn is None:
            raise BuildError(f"{ctx.name}.{var}: unknown operation {vs.op!r}")
        return fn(ctx, var, vs)

    @staticmethod
    def _series(name: str, values: list[Any]) -> pl.Series:
        if (
            values
            and all(v is None or isinstance(v, bool | int | float) for v in values)
            and any(v is not None for v in values)
        ):
            return pl.Series(
                name, [None if v is None else float(v) for v in values], dtype=pl.Float64
            )
        return pl.Series(name, [None if v is None else str(v) for v in values], dtype=pl.Utf8)

    # ------------------------------------------------------------------ operations
    def _op_direct(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        src = vs.sources()
        if len(src) != 1:
            raise BuildError(f"{ctx.name}.{var}: direct needs exactly one src")
        return self._series(var, self._values(ctx, src[0]))

    def _op_constant(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        if vs.value is None:
            raise BuildError(f"{ctx.name}.{var}: constant needs a value")
        return self._series(var, [vs.value] * ctx.df.height)

    def _op_concat(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        cols = [self._values(ctx, s) for s in vs.sources()]
        if not cols:
            raise BuildError(f"{ctx.name}.{var}: concat needs src")
        out: list[Any] = []
        for parts in zip(*cols, strict=True):
            out.append(
                None if any(p is None for p in parts) else vs.sep.join(str(p) for p in parts)
            )
        return self._series(var, out)

    def _op_ct_map(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        src = vs.sources()
        if len(src) != 1 or vs.values is None:
            raise BuildError(f"{ctx.name}.{var}: ct_map needs one src and a values table")
        table = {str(k): v for k, v in vs.values.items()}
        folded = {k.lower(): v for k, v in table.items()} if vs.ci else {}
        out: list[Any] = []
        unmapped: dict[str, int] = defaultdict(int)
        for raw in self._values(ctx, src[0]):
            if raw is None:
                out.append(None)
                continue
            key = str(raw)
            if key in table:
                out.append(table[key])
            elif vs.ci and key.lower() in folded:
                out.append(folded[key.lower()])
            elif vs.passthrough:
                out.append(key)
            else:
                out.append(None)
                unmapped[key] += 1
        for value, n in sorted(unmapped.items()):
            self._issue(
                ctx.name,
                var,
                "error",
                "B001",
                f"value {value!r} from {src[0]} has no mapping in ct_map",
                n,
            )
        if vs.codelist and self.ct is not None:
            self._check_codelist(ctx.name, var, vs.codelist, [v for v in out if v is not None])
        return self._series(var, out)

    def _check_codelist(self, domain: str, var: str, codelist: str, values: list[Any]) -> None:
        cl = self.ct.codelist(codelist) if self.ct else None
        if cl is None:
            self._issue(
                domain,
                var,
                "warning",
                "B002",
                f"codelist {codelist} not found in CT {self.ct.version if self.ct else ''}",
            )
            return
        bad: dict[str, int] = defaultdict(int)
        for v in values:
            if str(v) not in cl.terms:
                bad[str(v)] += 1
        for value, n in sorted(bad.items()):
            sev = "warning" if cl.extensible else "error"
            self._issue(
                domain,
                var,
                sev,
                "B002",
                f"value {value!r} is not a submission value of {cl.code} ({cl.name})"
                + (" [extensible]" if cl.extensible else ""),
                n,
            )

    def _op_iso8601(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        src = vs.sources()
        if not src or len(src) > 2:
            raise BuildError(f"{ctx.name}.{var}: iso8601 needs src [date] or [date, time]")
        formats = vs.formats or ["%Y-%m-%d"]
        dts = self._values(ctx, src[0])
        tms = self._values(ctx, src[1]) if len(src) == 2 else [None] * len(dts)
        out: list[Any] = []
        bad: dict[str, int] = defaultdict(int)
        for d, t in zip(dts, tms, strict=True):
            if d is None:
                out.append(None)
                continue
            iso = dates.parse_date_value(str(d), formats)
            if iso is None:
                bad[str(d)] += 1
                out.append(None)
            else:
                out.append(dates.combine_date_time(iso, None if t is None else str(t)))
        for value, n in sorted(bad.items()):
            self._issue(
                ctx.name,
                var,
                "warning",
                "B003",
                f"date {value!r} cannot be interpreted with formats {formats}; "
                "left blank for a data management query",
                n,
            )
        return self._series(var, out)

    def _ref_date(self, usubjid: Any, key: str = "RFSTDTC") -> str | None:
        if usubjid is None:
            return None
        return self.ref.get(str(usubjid), {}).get(key)

    def _dtc_values(self, ctx: _Context, var: str, dtc: str | None) -> list[Any]:
        if not dtc:
            raise BuildError(f"{ctx.name}.{var}: needs 'dtc'")
        return self._values(ctx, dtc, "derived")

    def _op_study_day(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        dtcs = self._dtc_values(ctx, var, vs.dtc)
        subj = (
            self._values(ctx, "USUBJID", "derived") if "USUBJID" in ctx.dmap else [None] * len(dtcs)
        )
        out: list[Any] = []
        missing_ref = 0
        for d, u in zip(dtcs, subj, strict=True):
            ref = self._ref_date(u)
            if d is not None and ref is None:
                missing_ref += 1
            out.append(dates.study_day(None if d is None else str(d), ref))
        if missing_ref:
            self._issue(
                ctx.name,
                var,
                "warning",
                "B012",
                f"{missing_ref} records have no RFSTDTC; study day left null",
                missing_ref,
            )
        return self._series(var, out)

    def _op_epoch(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        dtcs = self._dtc_values(ctx, var, vs.dtc)
        subj = (
            self._values(ctx, "USUBJID", "derived") if "USUBJID" in ctx.dmap else [None] * len(dtcs)
        )
        out: list[Any] = []
        for d, u in zip(dtcs, subj, strict=True):
            day = dates.study_day(None if d is None else str(d), self._ref_date(u))
            label = None
            if day is not None:
                for ep in self.study.epochs:
                    lo = ep.start_day if ep.start_day is not None else -(10**9)
                    hi = ep.end_day if ep.end_day is not None else 10**9
                    if lo <= day <= hi:
                        label = ep.name
                        break
            out.append(label)
        return self._series(var, out)

    def _op_seq(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        by = vs.by if vs.by is not None else ["USUBJID"]
        sort = vs.sort or []
        cols = [self._resolve(ctx, c, "derived") for c in [*by, *sort]]
        n = ctx.df.height
        keyed = ctx.df.select(
            [pl.col(c).alias(f"k{i}") for i, c in enumerate(cols)] + [pl.col(ROW_COL)]
        ).with_row_index("__i")
        sort_cols = [f"k{i}" for i in range(len(cols))] + [ROW_COL]
        ordered = keyed.sort(sort_cols, nulls_last=True, maintain_order=True)
        group_cols = [f"k{i}" for i in range(len(by))]
        if group_cols:
            seq = ordered.with_columns((pl.int_range(pl.len()).over(group_cols) + 1).alias("__seq"))
        else:
            seq = ordered.with_columns((pl.int_range(pl.len()) + 1).alias("__seq"))
        back = seq.sort("__i")["__seq"].to_list()
        assert len(back) == n
        return pl.Series(var, back, dtype=pl.Int64)

    def _lookup_source(self, ctx: _Context, var: str, ref: str) -> tuple[pl.DataFrame, str]:
        if "." not in ref:
            raise BuildError(f"{ctx.name}.{var}: lookup 'from' must be file.COLUMN")
        file, col = ref.split(".", 1)
        frame = self.raw.get(file)
        if frame is None:
            raise BuildError(f"{ctx.name}.{var}: lookup file {file!r} not found")
        if col not in frame.columns:
            raise BuildError(f"{ctx.name}.{var}: column {col!r} not in {file}")
        return frame, col

    def _op_lookup(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        if not vs.from_ or vs.on is None:
            raise BuildError(f"{ctx.name}.{var}: lookup needs 'from' and 'on'")
        frame, col = self._lookup_source(ctx, var, vs.from_)
        on = {vs.on: vs.on} if isinstance(vs.on, str) else dict(vs.on)
        for _, rcol in on.items():
            if rcol not in frame.columns:
                raise BuildError(f"{ctx.name}.{var}: key {rcol!r} not in {vs.from_.split('.')[0]}")

        def norm(x: Any) -> Any:
            x = _clean(x)
            return x.lower() if vs.ci and isinstance(x, str) else x

        index: dict[tuple[Any, ...], list[Any]] = defaultdict(list)
        keycols = [frame[r].to_list() for r in on.values()]
        vals = frame[col].to_list()
        for i, v in enumerate(vals):
            key = tuple(norm(kc[i]) for kc in keycols)
            if any(k is None for k in key):
                continue
            index[key].append(_clean(v))
        left_cols = [self._values(ctx, left, "derived") for left in on]
        out: list[Any] = []
        miss = amb = 0
        for i in range(ctx.df.height):
            key = tuple(norm(lc[i]) for lc in left_cols)
            if any(k is None for k in key):
                out.append(None)
                continue
            hits = [h for h in index.get(key, []) if h is not None]
            if not hits:
                miss += 1
                out.append(None)
                continue
            if vs.formats:
                hits = [h for h in (dates.parse_date_value(str(x), vs.formats) for x in hits) if h]
                if not hits:
                    out.append(None)
                    continue
            if vs.agg in ("min", "first_date"):
                out.append(min(hits))
            elif vs.agg == "max":
                out.append(max(hits))
            elif vs.agg == "last":
                out.append(hits[-1])
            else:
                if len(set(map(str, hits))) > 1 and vs.agg != "first":
                    amb += 1
                out.append(hits[0])
        if miss:
            self._issue(
                ctx.name, var, "info", "B005", f"{miss} records have no match in {vs.from_}", miss
            )
        if amb:
            self._issue(
                ctx.name,
                var,
                "warning",
                "B006",
                f"{amb} records matched several different values in {vs.from_}; first used",
                amb,
            )
        return self._series(var, out)

    def _op_unit_convert(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        if not (vs.test and vs.src is not None and vs.unit):
            raise BuildError(f"{ctx.name}.{var}: unit_convert needs test, src (value) and unit")
        tests = self._values(ctx, vs.test, "derived")
        results = self._values(ctx, vs.sources()[0])
        raw_units = self._values(ctx, vs.unit, "derived")
        out: list[Any] = []
        problems: dict[str, int] = defaultdict(int)
        for t, r, u in zip(tests, results, raw_units, strict=True):
            if r is None or t is None:
                out.append(None)
                continue
            try:
                number = float(str(r))
            except ValueError:
                out.append(None)  # non-numeric result: no standard numeric value
                continue
            if u is None and units.standard_unit(str(t)) is None:
                out.append(number if vs.output == "value" else None)
                continue
            try:
                value, std_unit = units.convert(str(t), number, None if u is None else str(u))
            except units.UnitConversionError as exc:
                problems[str(exc)] += 1
                out.append(None)
                continue
            out.append(value if vs.output == "value" else std_unit)
        for msg, n in sorted(problems.items()):
            self._issue(ctx.name, var, "error", "B007", msg, n)
        return self._series(var, out)

    def _op_baseline_flag(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        dtcs = self._dtc_values(ctx, var, vs.dtc)
        prefix = ctx.name[:2]
        result_var = vs.result or f"{prefix}ORRES"
        by = vs.by or [f"{prefix}TESTCD"]
        subj = self._values(ctx, "USUBJID", "derived")
        results = self._values(ctx, result_var, "derived")
        groups = [self._values(ctx, b, "derived") for b in by]
        best: dict[tuple[Any, ...], tuple[str, int]] = {}
        for i, (d, u, r) in enumerate(zip(dtcs, subj, results, strict=True)):
            if d is None or r is None or u is None:
                continue
            ref = self._ref_date(u, "RFXSTDTC") or self._ref_date(u, "RFSTDTC")
            if ref is None:
                continue
            cmp = dates.compare_iso(str(d), ref)
            if cmp is None or cmp > 0:
                continue  # after first dose
            key = (u, *[g[i] for g in groups])
            cur = best.get(key)
            if cur is None or (str(d), i) >= cur:
                best[key] = (str(d), i)
        winners = {v[1] for v in best.values()}
        return self._series(var, ["Y" if i in winners else None for i in range(len(dtcs))])

    def _op_expr(self, ctx: _Context, var: str, vs: VarSpec) -> pl.Series:
        if not isinstance(vs.value, str):
            raise BuildError(f"{ctx.name}.{var}: expr needs a string value")
        try:
            expr = parse_expression(vs.value)
        except ExprError as exc:
            raise BuildError(f"{ctx.name}.{var}: {exc}") from exc
        out = [expr.evaluate(self._env(ctx, row)) for row in ctx.df.iter_rows(named=True)]
        return self._series(var, out)

    # ------------------------------------------------------------------ supplemental
    def _build_supp(self, ctx: _Context, meta: DomainMeta) -> list[Dataset]:
        if not ctx.spec.supp:
            return []
        name = ctx.name
        idvar = "" if name == "DM" else f"{name}SEQ"
        if idvar and idvar not in ctx.dmap:
            raise BuildError(f"{name}: supplemental qualifiers need {idvar} to be derived")
        if "USUBJID" not in ctx.dmap:
            raise BuildError(f"{name}: supplemental qualifiers need USUBJID to be derived")
        usubj = ctx.df[ctx.dmap["USUBJID"]].to_list()
        studyid = (
            ctx.df[ctx.dmap["STUDYID"]].to_list()
            if "STUDYID" in ctx.dmap
            else [self.spec.studyid] * len(usubj)
        )
        idvals = ctx.df[ctx.dmap[idvar]].to_list() if idvar else [None] * len(usubj)
        rows: list[dict[str, Any]] = []
        for s in ctx.spec.supp:
            if not s.qnam or not s.sources():
                raise BuildError(f"{name}: supp entries need qnam and src")
            if len(s.qnam) > 8:
                raise BuildError(f"{name}: QNAM {s.qnam!r} is longer than 8 characters")
            col = self._values(ctx, s.sources()[0])
            if s.values:
                table = {str(k).lower(): v for k, v in s.values.items()}
                col = [table.get(str(v).lower(), v) if v is not None else None for v in col]
            for i, v in enumerate(col):
                if v is None:
                    continue
                if isinstance(v, float) and v == int(v):
                    v = int(v)
                rows.append(
                    {
                        "STUDYID": studyid[i],
                        "RDOMAIN": name,
                        "USUBJID": usubj[i],
                        "IDVAR": idvar,
                        "IDVARVAL": _idval(idvals[i]),
                        "QNAM": s.qnam,
                        "QLABEL": (s.qlabel or s.qnam)[:40],
                        "QVAL": str(v),
                        "QORIG": s.qorig,
                        "QEVAL": s.qeval,
                    }
                )
        schema = {c: pl.Utf8 for c in SUPP_COLUMNS}
        df = pl.DataFrame(rows, schema=schema) if rows else pl.DataFrame(schema=schema)
        df = (
            df.with_columns(pl.col("IDVARVAL").cast(pl.Int64, strict=False).alias("__idn"))
            .sort(["USUBJID", "__idn", "QNAM"], nulls_last=True, maintain_order=True)
            .drop("__idn")
        )
        md = self.md.domain("SUPPQUAL")
        return [
            Dataset(f"SUPP{name}", f"Supplemental Qualifiers for {name}", df, md, name, supp=True)
        ]

    # ------------------------------------------------------------------ finalise
    def _finalise(self, ctx: _Context, meta: DomainMeta) -> Dataset:
        name = ctx.name
        df = ctx.df
        unknown = [v for v in ctx.spec.variables if meta.var(v) is None and not v.startswith("_")]
        for v in unknown:
            self._issue(
                name,
                v,
                "error",
                "B013",
                f"{v} is not an SDTMIG {self.md.version} variable of {name}; use supp",
            )
        order = [v.name for v in meta.variables if v.name in ctx.spec.variables]
        casts: list[pl.Expr] = []
        for v in order:
            vm = meta.var(v)
            assert vm is not None
            col = ctx.dmap.get(v)
            if col is None:  # operation failed before producing a column
                casts.append(pl.lit(None, dtype=pl.Utf8).alias(v))
                continue
            if vm.is_num:
                bad = (
                    df.filter(
                        pl.col(col).is_not_null()
                        & pl.col(col).cast(pl.Float64, strict=False).is_null()
                    ).height
                    if df.schema[col] == pl.Utf8
                    else 0
                )
                if bad:
                    self._issue(
                        name, v, "error", "B004", f"{bad} non-numeric values in numeric {v}", bad
                    )
                casts.append(pl.col(col).cast(pl.Float64, strict=False).alias(v))
            else:
                casts.append(
                    pl.col(col).map_elements(_char_value, return_dtype=pl.Utf8).alias(v)
                    if df.schema[col] != pl.Utf8
                    else pl.col(col).alias(v)
                )
        lineage = df.select([FILE_COL, ROW_COL])
        out = df.select(casts) if casts else df.select([])
        # integer-valued numerics (SEQ, DY, AGE) are carried as Int64 for clean output
        for v in order:
            vm = meta.var(v)
            if vm and vm.is_num and (v.endswith(INTEGER_SUFFIXES) or v == "AGE"):
                out = out.with_columns(pl.col(v).round(0).cast(pl.Int64, strict=False).alias(v))
        out = out.with_columns(lineage)
        sort_cols = [c for c in ("USUBJID", f"{name}SEQ", "TSSEQ") if c in out.columns]
        if sort_cols:
            out = out.sort(sort_cols, nulls_last=True, maintain_order=True)
        lin = out.select([FILE_COL, ROW_COL])
        data = out.drop([FILE_COL, ROW_COL])
        lin_cols = {c: data[c] for c in ("USUBJID", f"{name}SEQ", "TSSEQ") if c in data.columns}
        lin = lin.with_columns(*[s.alias(k) for k, s in lin_cols.items()])
        return Dataset(name, meta.label, data, meta, name, lineage=lin)


def _idval(v: Any) -> str:
    if v is None:
        return ""
    return str(int(float(v)))


def _char_value(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)

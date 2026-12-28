"""Metrics for the two AI steps that decide a score: the rubric (E7) and the Matcher (E1, E8).

Plain functions on rubrics, scores and labels: no LLM call and no file writes. Where each metric
comes from is in docs/eval-metrics.md.
"""

from __future__ import annotations

import datetime
import math
import random
import re
import statistics
from collections.abc import Callable, Sequence
from itertools import combinations
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel

from hireagent.graph.nodes.matcher import Thresholds, recommend
from hireagent.guardrails.deobfuscate import clean_text
from hireagent.guardrails.evidence import _CONCEPTS, _LEVELS
from hireagent.guardrails.keywords import skill_terms, words
from hireagent.schemas.rubric import Criterion, Rubric
from hireagent.schemas.score import CriterionScore

FIT = {"low": 0, "mid": 1, "high": 2}

# ------------------------------------------------------------------------- rubric (E7)


class Requirement(BaseModel):
    id: str
    quote: str
    must_have: bool
    cv_checkable: bool = True
    match: str

    def in_text(self, text: str) -> bool:
        return re.search(self.match, clean_text(text), re.IGNORECASE) is not None


class Requirements(BaseModel):
    jd_id: str
    reviewed_by: str | None = None
    requirements: list[Requirement]


def load_requirements(folder: Path) -> dict[str, Requirements]:
    files = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.yaml"))]
    return {r.jd_id: r for r in map(Requirements.model_validate, files)}


def _text(c: Criterion) -> str:
    return f"{c.name}. {c.description}"


def covering(req: Requirement, rubric: Rubric) -> list[Criterion]:
    return [c for c in rubric.criteria if req.in_text(_text(c))]


def criterion_terms(c: Criterion) -> set[str]:
    """Names of tools and skills in one criterion, without general words such as "API"."""
    return skill_terms(Rubric.model_construct(criteria=[c])) - _CONCEPTS - _LEVELS


def rubric_quality(rubric: Rubric, gold: Requirements, jd_text: str) -> dict[str, Any]:
    """How well a rubric covers the requirements of its JD, and what it adds or gets wrong."""
    reqs = [r for r in gold.requirements if r.cv_checkable]
    found = {r.id: covering(r, rubric) for r in reqs}
    must = [r for r in reqs if r.must_have]
    demoted = [r.id for r in must if found[r.id] and not any(c.must_have for c in found[r.id])]
    promoted = [
        r.id
        for r in reqs
        if not r.must_have and found[r.id] and all(c.must_have for c in found[r.id])
    ]
    covered = [r for r in reqs if found[r.id]]
    jd_words = {w.lower() for w in words(jd_text)}
    # "python/r" is left out: its parts are terms of their own.
    added = {
        c.name: sorted(t for t in criterion_terms(c) - jd_words if "/" not in t)
        for c in rubric.criteria
    }
    unsupported = [
        c.name
        for c in rubric.criteria
        if not any(r.in_text(_text(c)) for r in gold.requirements)
        and not (criterion_terms(c) & jd_words)
    ]
    core = {c.name for r in must for c in found[r.id]}
    total = sum(c.weight for c in rubric.criteria) or 1.0
    return {
        "criteria": len(rubric.criteria),
        "requirements": len(reqs),
        "covered": len(covered),
        "must_requirements": len(must),
        "must_covered": sum(bool(found[r.id]) for r in must),
        "missed": [r.id for r in reqs if not found[r.id]],
        "missed_must": [r.id for r in must if not found[r.id]],
        "unsupported_criteria": unsupported,
        "added_terms": {k: v for k, v in added.items() if v},
        "wrong_must_have": demoted + promoted,
        "core_weight_share": round(
            sum(c.weight for c in rubric.criteria if c.name in core) / total, 3
        ),
    }


def rubric_summary(per_jd: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Pooled over JDs, so a JD with more requirements counts for more."""

    def total(key: str) -> int:
        return sum(len(q[key]) if isinstance(q[key], list) else q[key] for q in per_jd.values())

    covered = total("covered")
    return {
        "coverage": ratio(covered, total("requirements")),
        "must_coverage": ratio(total("must_covered"), total("must_requirements")),
        "unsupported_rate": ratio(total("unsupported_criteria"), total("criteria")),
        "must_have_accuracy": ratio(covered - total("wrong_must_have"), covered),
        "core_weight_share": round(
            statistics.fmean(q["core_weight_share"] for q in per_jd.values()), 3
        )
        if per_jd
        else None,
    }


# --------------------------------------------------------------- agreement with people (E1)


def ratio(n: float, d: float) -> float | None:
    return round(n / d, 3) if d else None


def spearman(pairs: Sequence[tuple[float, float]]) -> float | None:
    if len(pairs) < 3 or any(len(set(side)) < 2 for side in zip(*pairs, strict=True)):
        return None
    from scipy.stats import spearmanr

    return round(float(spearmanr(*zip(*pairs, strict=True)).statistic), 3)


def weighted_kappa(pairs: Sequence[tuple[int, int]], levels: Sequence[int]) -> float | None:
    """Cohen's kappa with quadratic weights (QWK). With two levels it is the plain kappa."""
    n = len(pairs)
    if not n:
        return None
    a = [x for x, _ in pairs]
    b = [y for _, y in pairs]
    seen = sum((x - y) ** 2 for x, y in pairs) / n
    chance = sum(a.count(i) * b.count(j) * (i - j) ** 2 for i in levels for j in levels) / n**2
    return round(1 - seen / chance, 3) if chance else None


def interval(
    pairs: Sequence[Any], metric: Callable[[Sequence[Any]], float | None], rounds: int = 2000
) -> list[float] | None:
    """95% bootstrap interval. With 30 CVs it is wide, and the report should say so."""
    rng = random.Random(0)
    values = [metric([rng.choice(pairs) for _ in pairs]) for _ in range(rounds)] if pairs else []
    known = sorted(v for v in values if v is not None)
    if len(known) < rounds / 2:
        return None
    return [round(known[int(len(known) * q)], 3) for q in (0.025, 0.975)]


class Label(BaseModel):
    score: float | None = None  # 1 to 5
    decision: str | None = None  # shortlist | reject


MIN_LABELS = 10  # fewer say nothing


def agreement(
    totals: dict[str, float], verdicts: dict[str, str], labels: dict[str, Label]
) -> dict[str, Any]:
    """The AI totals (0 to 5) against people (1 to 5). A total below 1 counts as 1."""
    pairs = [
        (label.score, max(1.0, totals[cv]))
        for cv, label in labels.items()
        if label.score is not None and cv in totals
    ]
    if len(pairs) < MIN_LABELS:
        return {"labels": len(pairs), "needed": MIN_LABELS}
    levels = [(math.floor(h + 0.5), math.floor(m + 0.5)) for h, m in pairs]
    human, ai = [h for h, _ in pairs], [m for _, m in pairs]
    spread = math.sqrt((statistics.pvariance(human) + statistics.pvariance(ai)) / 2)
    out: dict[str, Any] = {
        "labels": len(pairs),
        "spearman": spearman(pairs),
        "spearman_95": interval(pairs, spearman),
        "qwk": weighted_kappa(levels, range(1, 6)),
        "exact": ratio(sum(h == m for h, m in levels), len(levels)),
        "within_one": ratio(sum(abs(h - m) <= 1 for h, m in levels), len(levels)),
        "mae": round(statistics.fmean(abs(h - m) for h, m in pairs), 3),
        "smd": round((statistics.fmean(ai) - statistics.fmean(human)) / spread, 3)
        if spread
        else None,
    }
    decided = [
        (label.decision == "shortlist", verdicts[cv])
        for cv, label in labels.items()
        if label.decision in ("shortlist", "reject") and cv in verdicts
    ]
    wanted = sum(h for h, _ in decided)
    picked = sum(v == "shortlist" for _, v in decided)
    both = sum(h and v == "shortlist" for h, v in decided)
    out |= {
        "decisions": len(decided),
        "decision_kappa": weighted_kappa(
            [(int(h), int(v == "shortlist")) for h, v in decided], (0, 1)
        ),
        "precision": ratio(both, picked),
        "recall": ratio(both, wanted),
        # The costly mistake: a person wanted to meet them and the AI said reject.
        "good_cvs_rejected": f"{sum(h and v == 'reject' for h, v in decided)}/{wanted}",
    }
    return out


class Reference(BaseModel):
    """Scores by a stronger AI model. Never report them as the opinion of a person."""

    class Item(BaseModel):
        score: int
        evidence: str | None = None

    kind: Literal["ai_reference"]
    model: str
    date: datetime.date
    saw_model_scores: list[str] = []
    scores: dict[str, dict[str, Item]]


def load_reference(path: Path) -> Reference:
    return Reference.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def reference_agreement(
    runs: dict[str, dict[str, Any]],
    ref: Reference,
    rubrics: dict[str, Rubric],
    thresholds: Thresholds,
    without: Sequence[str] = (),
) -> dict[str, Any]:
    """Matcher against the AI reference, both 0 to 5 per criterion. `rubrics` is keyed by CV."""
    cvs = [cv for cv in ref.scores if cv in runs and cv in rubrics and cv not in without]
    items: list[tuple[int, int]] = []  # (reference, Matcher) per criterion
    totals: list[tuple[float, float]] = []
    verdicts: list[tuple[str, str]] = []
    gaps = []
    for cv in cvs:
        wanted = {k: v.score for k, v in ref.scores[cv].items()}
        for name, value in runs[cv]["scores"].items():
            if value is not None and name in wanted:
                items.append((wanted[name], value))
                if abs(wanted[name] - value) >= 2:
                    gaps.append(
                        {"cv": cv, "criterion": name, "reference": wanted[name], "model": value}
                    )
        scored = [
            CriterionScore(criterion=k, score=v, evidence=[], reasoning="")
            for k, v in wanted.items()
        ]
        total, verdict = recommend(scored, rubrics[cv], thresholds)
        totals.append((total, runs[cv]["total"]))
        verdicts.append((verdict, runs[cv]["recommendation"]))
    if len(cvs) < MIN_LABELS:
        return {"cvs": len(cvs), "needed": MIN_LABELS}
    spread = math.sqrt(sum(statistics.pvariance(side) for side in zip(*totals, strict=True)) / 2)
    names = ("reject", "review", "shortlist")
    relevant = [p for p in items if p != (0, 0)]
    return {
        "cvs": len(cvs),
        "criteria": len(items),
        "spearman": spearman(totals),
        "spearman_95": interval(totals, spearman),
        "mae_total": round(statistics.fmean(abs(a - b) for a, b in totals), 3),
        "mean_reference": round(statistics.fmean(a for a, _ in totals), 3),
        "mean_model": round(statistics.fmean(b for _, b in totals), 3),
        "smd": round(statistics.fmean(b - a for a, b in totals) / spread, 3) if spread else None,
        "qwk_criteria": weighted_kappa(items, range(6)),
        "exact": ratio(sum(a == b for a, b in items), len(items)),
        "within_one": ratio(sum(abs(a - b) <= 1 for a, b in items), len(items)),
        # Many CVs come from another field: agreeing on 0 there is easy, so it is left out here.
        "not_both_zero": len(relevant),
        "qwk_not_both_zero": weighted_kappa(relevant, range(6)),
        "exact_not_both_zero": ratio(sum(a == b for a, b in relevant), len(relevant)),
        "within_one_not_both_zero": ratio(sum(abs(a - b) <= 1 for a, b in relevant), len(relevant)),
        "model_lower": sum(b < a for a, b in items),
        "model_higher": sum(b > a for a, b in items),
        "same_verdict": ratio(sum(a == b for a, b in verdicts), len(verdicts)),
        "verdicts": {
            f"{a} / {b}": n for a in names for b in names if (n := verdicts.count((a, b)))
        },
        "big_gaps": gaps,
    }


# ------------------------------------------------------------ scoring without labels (E8)


def ordering(items: Sequence[tuple[str, str, float]]) -> dict[str, Any]:
    """(job, intended fit, total): are better CVs of the same job above weaker ones?"""
    right: dict[str, list[float]] = {"all": [], "high_low": [], "high_mid": [], "mid_low": []}
    ndcg = []
    for job in sorted({j for j, _, _ in items}):
        group = [(FIT[f], f, t) for j, f, t in items if j == job]
        for x, y in combinations(group, 2):
            if x[0] == y[0]:
                continue
            hi, lo = (x, y) if x[0] > y[0] else (y, x)
            point = 1.0 if hi[2] > lo[2] else 0.5 if hi[2] == lo[2] else 0.0
            right["all"].append(point)
            right[f"{hi[1]}_{lo[1]}"].append(point)
        value = ndcg_at([(g, t) for g, _, t in group], 3)
        if value is not None:
            ndcg.append(value)
    return {
        **{f"pairs_{k}": ratio(sum(v), len(v)) for k, v in right.items()},
        "pairs": len(right["all"]),
        "ndcg_at_3": round(statistics.fmean(ndcg), 3) if ndcg else None,
    }


def ndcg_at(items: Sequence[tuple[int, float]], k: int) -> float | None:
    """(relevance, score). CVs with the same score share the mean relevance of their group."""

    def dcg(gains: Sequence[float]) -> float:
        return sum(g / math.log2(i + 2) for i, g in enumerate(gains[:k]))

    def gain(rel: int) -> float:
        return float(2**rel - 1)

    best = dcg(sorted((gain(r) for r, _ in items), reverse=True))
    if not best:
        return None
    shared = {s: statistics.fmean(gain(r) for r, t in items if t == s) for _, s in items}
    return dcg([shared[s] for s in sorted((s for _, s in items), reverse=True)]) / best


def named_skills(c: Criterion, cv_text: str) -> list[str]:
    return sorted(criterion_terms(c) & {w.lower() for w in words(clean_text(cv_text))})


def missed_evidence(
    rubric: Rubric, scores: dict[str, int | None], cv_text: str
) -> tuple[int, list[dict[str, Any]]]:
    """A criterion scored 0 although the CV names a skill it asks for (1 is "mentioned only").

    Returns (criteria whose skill the CV names, the ones scored 0). A person should read the
    cases: "GitHub" in a CV is not yet a public project.
    """
    named = 0
    missed = []
    for c in rubric.criteria:
        skills = named_skills(c, cv_text)
        if not skills or scores.get(c.name) is None:
            continue
        named += 1
        if scores[c.name] == 0:
            missed.append({"criterion": c.name, "skills": skills})
    return named, missed


class Counterfactual(BaseModel):
    """One qualification added to or removed from a CV; everything else stays the same."""

    cv_id: str
    requirement: str
    after: str | None = None
    add: str | None = None
    remove: str | None = None

    def apply(self, text: str) -> str:
        lines = text.splitlines()
        if self.remove:
            kept = [x for x in lines if not re.search(self.remove, x, re.IGNORECASE)]
            if len(kept) == len(lines):
                raise ValueError(f"{self.cv_id}: no line matches {self.remove!r}")
            return "\n".join(kept)
        at = [i for i, x in enumerate(lines) if self.after and self.after in x]
        if len(at) != 1 or not self.add:
            raise ValueError(f"{self.cv_id}: {self.after!r} is on {len(at)} lines, not 1")
        # A bullet may go on over the next lines of the PDF: insert after its last line.
        end = at[0] + 1
        while end < len(lines) and lines[end][:1].islower():
            end += 1
        return "\n".join([*lines[:end], self.add, *lines[end:]])


def load_counterfactuals(path: Path) -> list[Counterfactual]:
    rows = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [Counterfactual.model_validate(r) for r in rows]


def judge_change(before: int | None, after: int | None, added: bool) -> str:
    """right | flat | reversed, or untestable when the score could not move that way."""
    if before is None or after is None or before == (5 if added else 0):
        return "untestable"
    step = (after - before) * (1 if added else -1)
    return "right" if step > 0 else "flat" if step == 0 else "reversed"

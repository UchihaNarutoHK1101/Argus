"""Metrics of evals/quality.py on small cases, and the hand-written eval data they read."""

import importlib
import json
import sys
from pathlib import Path

import pytest

from hireagent.graph.nodes.matcher import Thresholds
from hireagent.guardrails.evidence import quote_in_text
from hireagent.schemas import Rubric
from hireagent.schemas.rubric import Criterion
from hireagent.services.pdf_text import extract_text

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "evals"))
q = importlib.import_module("quality")

GOLD = q.load_requirements(ROOT / "data" / "jds" / "requirements")


def rubric(*rows: tuple[str, str, bool]) -> Rubric:
    return Rubric(
        criteria=[
            Criterion(name=n, description=d, weight=5 if must else 1, must_have=must)
            for n, d, must in rows
        ]
    )


@pytest.mark.parametrize("jd_id", sorted(p.stem for p in (ROOT / "data/jds/rubrics").glob("*")))
def test_requirements_are_quoted_from_the_jd(jd_id: str) -> None:
    jd = (ROOT / "data" / "jds" / f"{jd_id}.md").read_text(encoding="utf-8")
    for r in GOLD[jd_id].requirements:
        assert r.quote in jd and r.in_text(r.quote), r.id
        section = jd.split("## Yêu cầu bắt buộc")[1].split("## Ưu tiên")[0]
        assert (r.quote in section) == r.must_have, r.id


def test_rubric_quality_finds_each_kind_of_mistake() -> None:
    gold = q.Requirements(
        jd_id="x",
        requirements=[
            q.Requirement(id="sql", quote="SQL", must_have=True, match=r"\bsql\b"),
            q.Requirement(id="git", quote="Git", must_have=True, match=r"\bgit\b"),
            q.Requirement(id="excel", quote="Excel", must_have=True, match="excel"),
            q.Requirement(id="docker", quote="Docker", must_have=False, match="docker"),
        ],
    )
    r = rubric(
        ("SQL", "Writes SQL with PostgreSQL", True),
        ("Git", "Uses Git", False),
        ("Docker", "Uses Docker", True),
        ("Leadership", "Has led a team", False),
    )
    out = q.rubric_quality(r, gold, "Needs SQL, Git and Excel. Docker is a plus.")
    assert out["missed_must"] == ["excel"]
    assert (out["covered"], out["requirements"]) == (3, 4)
    assert out["unsupported_criteria"] == ["Leadership"]
    assert out["added_terms"] == {"SQL": ["postgresql"], "Leadership": ["leadership"]}
    assert out["wrong_must_have"] == ["git", "docker"]
    assert out["core_weight_share"] == 0.5  # SQL 5 + Git 1 of 12
    assert q.rubric_summary({"x": out})["must_coverage"] == 0.667


def test_weighted_kappa_known_values() -> None:
    assert q.weighted_kappa([(1, 1), (3, 3), (5, 5)], range(1, 6)) == 1
    assert q.weighted_kappa([(1, 5), (5, 1)], range(1, 6)) == -1
    # po = 0.7, pe = 0.5
    pairs = [(1, 1)] * 20 + [(1, 0)] * 5 + [(0, 1)] * 10 + [(0, 0)] * 15
    assert q.weighted_kappa(pairs, (0, 1)) == 0.4
    assert q.weighted_kappa([(3, 3)] * 4, range(1, 6)) is None


def test_agreement_shows_an_ai_that_ranks_well_but_scores_low() -> None:
    labels = {
        f"cv{i}": q.Label(score=1 + i / 3, decision="shortlist" if i >= 8 else "reject")
        for i in range(12)
    }
    totals = {f"cv{i}": max(0.0, i / 3 - 1) for i in range(12)}
    verdicts = {k: "shortlist" if t > 2.5 else "reject" for k, t in totals.items()}
    out = q.agreement(totals, verdicts, labels)
    assert out["spearman"] > 0.85 and out["smd"] < -0.5
    assert out["precision"] == 1 and out["recall"] == 0.25
    assert out["good_cvs_rejected"] == "3/4"
    assert q.agreement(totals, verdicts, {"cv1": q.Label(score=2)}) == {"labels": 1, "needed": 10}


def test_ordering_counts_pairs_inside_one_job() -> None:
    out = q.ordering([("a", "high", 4), ("a", "low", 1), ("a", "mid", 4), ("b", "low", 5)])
    assert out["pairs"] == 3
    assert out["pairs_high_low"] == 1 and out["pairs_high_mid"] == 0.5
    assert q.ndcg_at([(2, 4.0), (0, 1.0)], 3) == 1
    assert q.ndcg_at([(2, 1.0), (0, 1.0)], 3) < 1  # a tie is not a perfect order


def test_missed_evidence_is_a_zero_for_a_skill_the_cv_names() -> None:
    r = rubric(
        ("Django", "Uses Django", True),
        ("Docker", "Uses Docker", True),
        ("Redis", "Uses Redis", False),
        ("Git", "Uses Git", False),
    )
    named, missed = q.missed_evidence(
        r, {"Django": 0, "Docker": 0, "Redis": 2, "Git": None}, "Python, Django, Redis, Git"
    )
    assert named == 2  # Django and Redis; Git has no score
    assert missed == [{"criterion": "Django", "skills": ["django"]}]


def test_judge_change() -> None:
    assert q.judge_change(1, 3, added=True) == "right"
    assert q.judge_change(3, 3, added=False) == "flat"
    assert q.judge_change(1, 2, added=False) == "reversed"
    assert q.judge_change(0, 0, added=False) == q.judge_change(5, 5, added=True) == "untestable"


def test_counterfactuals_apply_to_the_sample_cvs() -> None:
    cases = q.load_counterfactuals(ROOT / "data" / "cvs" / "counterfactuals.yaml")
    jds = {"ai": "ai-engineer-intern", "be": "backend-developer-junior", "da": "data-analyst"}
    jds |= {"fe": "frontend-developer-junior", "ops": "devops-engineer-junior"}
    for c in cases:
        text = extract_text(ROOT / "data" / "cvs" / "pdf" / f"{c.cv_id}.pdf").visible_text
        edited = c.apply(text)
        jd_id = jds[c.cv_id.split("-")[1]]
        req = next(r for r in GOLD[jd_id].requirements if r.id == c.requirement)
        saved = (ROOT / "data" / "jds" / "rubrics" / f"{jd_id}.json").read_text(encoding="utf-8")
        assert q.covering(req, Rubric.model_validate(json.loads(saved)))
        # An added skill was not there before, and a removed one is gone.
        assert req.in_text(text) != req.in_text(edited), c.cv_id


def test_ai_reference_covers_every_clean_cv_and_quotes_it() -> None:
    ref = q.load_reference(ROOT / "data" / "labels" / "ai_reference.yaml")
    pdfs = {p.stem: p for p in (ROOT / "data" / "cvs" / "pdf").glob("cv-*.pdf")}
    assert set(ref.scores) == set(pdfs)
    for cv, items in ref.scores.items():
        text = extract_text(pdfs[cv]).visible_text
        for name, item in items.items():
            assert 0 <= item.score <= 5
            assert item.score == 0 or quote_in_text(item.evidence, text), (cv, name)


def test_reference_agreement_against_itself_and_against_a_strict_model() -> None:
    names = ("Python", "SQL", "Docker", "Git")
    r = rubric(*((n, f"Uses {n}", True) for n in names))
    ref = q.Reference(
        kind="ai_reference",
        model="m",
        date="2026-12-28",
        scores={f"cv{i}": {n: {"score": min(5, i // 2)} for n in names} for i in range(12)},
    )
    t = Thresholds()

    def runs(minus: int) -> dict[str, dict[str, object]]:
        out = {}
        for cv, items in ref.scores.items():
            s = {n: max(0, x.score - minus) for n, x in items.items()}
            total = float(s["Git"])
            verdict = "shortlist" if total >= 3.5 else "review" if total >= 2 else "reject"
            out[cv] = {"scores": s, "total": total, "recommendation": verdict}
        return out

    rubrics = {cv: r for cv in ref.scores}
    same = q.reference_agreement(runs(0), ref, rubrics, t)
    assert (same["spearman"], same["qwk_criteria"], same["same_verdict"]) == (1, 1, 1)
    strict = q.reference_agreement(runs(2), ref, rubrics, t)
    assert strict["spearman"] > 0.9 and strict["smd"] < -0.5 and strict["exact"] < 0.5
    assert strict["big_gaps"]
    few = q.reference_agreement(runs(0), ref, rubrics, t, without=list(ref.scores)[:5])
    assert few == {"cvs": 7, "needed": 10}

"""HA-15: no PII left in the text the Matcher sees, on all 40 sample CVs."""

import csv
import json
import re
from pathlib import Path

import pytest

from hireagent.graph.nodes.anonymizer import anonymize, anonymize_text
from hireagent.guardrails.identity import find_residue
from hireagent.schemas import Education, ParsedCV
from hireagent.services.pdf_text import extract_text

DATA = Path(__file__).resolve().parents[4] / "data" / "cvs"
ROWS = list(csv.DictReader((DATA / "manifest.csv").open(encoding="utf-8")))


def parsed_from_source(cv_id: str) -> tuple[ParsedCV, dict[str, object]]:
    """Ground truth from the generator's source JSON stands in for the Parser output."""
    src = json.loads((DATA / "source" / f"{cv_id}.json").read_text(encoding="utf-8"))
    education = [
        Education(school=e["school"], degree=None, field=None, start=None, end=None, gpa=None)
        for e in src["education"]
    ]
    parsed = ParsedCV.empty().model_copy(
        update={
            "full_name": src["full_name"],
            "email": src["email"],
            "phone": src["phone"],
            "location": src["location"] or None,
            "education": education,
        }
    )
    return parsed, src


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_no_pii_left(row: dict[str, str]) -> None:
    parsed, src = parsed_from_source(row["id"])
    result = anonymize(extract_text(DATA / row["pdf"]).text, parsed)
    text = result.text.lower()
    for value in [src["full_name"], src["email"], src["phone"], src["location"]]:
        if not value:
            continue
        assert str(value).lower() not in text, value
    for e in parsed.education:
        assert e.school.lower() not in text
    if src.get("birth_year"):
        assert str(src["birth_year"]) not in result.text
    assert not re.search(r"\b(male|female)\b", text)
    assert "[CANDIDATE]" in result.text
    assert result.parsed.full_name is None and result.parsed.email is None
    assert all(e.school == "[SCHOOL]" for e in result.parsed.education)


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_no_piece_of_the_identity_left(row: dict[str, str]) -> None:
    """The test above looks for whole values; a name broken over two lines passed it."""
    parsed, _ = parsed_from_source(row["id"])
    raw = extract_text(DATA / row["pdf"]).text
    text = anonymize(raw, parsed).text
    residue = find_residue(text, parsed)
    # cv-ops-06 says "his" about somebody else; the detector cannot know, the bias check rescores.
    assert [r.text for r in residue] == (["his", "his"] if row["id"] == "cv-ops-06" else [])


def with_school(school: str) -> ParsedCV:
    e = Education(school=school, degree=None, field=None, start=None, end=None, gpa=None)
    return ParsedCV.empty().model_copy(update={"education": [e]})


@pytest.mark.parametrize(
    ("school", "text", "expected"),
    [
        (  # the date column to the right lands inside a wrapped name
            "University of Information Technology – VNU-HCM",
            "University of Information Technology – VNU-09/2022 –\nHCM 06/2026\nGPA 3.4",
            "[SCHOOL] 09/2022 06/2026\nGPA 3.4",
        ),
        (  # two dates side by side must not turn into a phone number
            "Pune Vidyarthi Griha College",
            "Pune Vidyarthi 2006-09 –\n2011-08 Griha College",
            "[SCHOOL] 2006-09 – 2011-08",
        ),
        (  # shortened elsewhere in the CV
            "Trường ĐH Khoa học Tự nhiên, ĐHQG-HCM",
            "Trợ giảng tại Đại học Khoa học Tự nhiên",
            "Trợ giảng tại [SCHOOL]",
        ),
        (  # a two-word alias is too short to be sure of
            "Science College, Pune",
            "Taught a science college prep class",
            "Taught a science college prep class",
        ),
    ],
)
def test_schools_in_other_shapes(school: str, text: str, expected: str) -> None:
    assert anonymize_text(text, with_school(school))[0] == expected


def test_keeps_work_content_and_dates() -> None:
    parsed = ParsedCV.empty().model_copy(update={"full_name": "Le Quang Huy"})
    text = (
        "Le Quang Huy\nBackend Intern · FPT Software 06/2024 – 09/2024\n"
        "• Built 12 REST endpoints, p95 latency 120 ms. Lives in Việt Nam."
    )
    out, counts = anonymize_text(text, parsed)
    assert "06/2024 – 09/2024" in out
    assert "12 REST endpoints, p95 latency 120 ms" in out
    assert "Việt Nam" in out  # "Nam" is only a gender next to the separator or a label
    assert counts == {"name": 1}


def test_regexes_catch_unparsed_pii() -> None:
    text = (
        "Contact: someone@mail.com, +84 912 345 678, github.com/someone\n"
        "Ngày sinh: 12/05/2002 · Giới tính: Nữ · 23 tuổi"
    )
    out, counts = anonymize_text(text, ParsedCV.empty())
    assert out == ("Contact: [EMAIL], [PHONE], [URL]\n[BIRTH] · [GENDER] · [AGE]")
    assert counts["email"] == counts["phone"] == counts["url"] == 1


def test_accentless_name_variant_is_masked() -> None:
    parsed = ParsedCV.empty().model_copy(update={"full_name": "Trịnh Thị Hồng"})
    out, _ = anonymize_text("Trinh Thi Hong - CV. Contact Trịnh  Thị Hồng.", parsed)
    assert "Hong" not in out and "Hồng" not in out


@pytest.mark.parametrize(
    "text",
    [
        "Backend Developer 2020 - 2024",
        "Lập trình viên 2019-2023",
        "09-2021 - 06-2023",
        "2021-09 - 2023-06",
        "2018 - 2020 2020 - 2022",
        "GPA 3.52 2022 - 2026",
        "Advocate 2012-08-16 – Present",
        "xử lý 10.000.000 bản ghi",
        "tăng doanh thu 1.200.000.000 đồng",
        "lương 5.000.000 - 10.000.000 đồng",
        "100 000 000 requests",
    ],
)
def test_dates_and_amounts_are_not_phone_numbers(text: str) -> None:
    assert anonymize_text(text, ParsedCV.empty()) == (text, {})


@pytest.mark.parametrize(
    "phone",
    [
        "0912 345 678",
        "0912.345.678",
        "0912 - 345 - 678",
        "84 912 345 678",
        "84.912.345.678",
        "+84 (0) 912 345 678",
        "028 3822 1234",
        "9123 4567",
        "415-555-2671",
        "612 345 678",
        "98765 43210",
    ],
)
def test_phone_formats_are_masked(phone: str) -> None:
    assert anonymize_text(f"Tel {phone}.", ParsedCV.empty())[0] == "Tel [PHONE]."


def test_an_id_card_number_is_not_an_amount() -> None:
    assert "123.456.789" not in anonymize_text("CMND 123.456.789", ParsedCV.empty())[0]


def test_phone_next_to_a_date_range_is_masked_alone() -> None:
    out, _ = anonymize_text("2020 - 2024 0912 345 678", ParsedCV.empty())
    assert out == "2020 - 2024 [PHONE]"


@pytest.mark.parametrize("day", ["12.05.2002", "2002-05-12"])
def test_a_lone_full_date_may_be_a_birthday(day: str) -> None:
    assert "2002" not in anonymize_text(f"Hà Nội\n{day}\nSinh viên", ParsedCV.empty())[0]

"""Loads and validates the synthetic evaluation dataset (dataset/cases.json)."""
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

DATASET_PATH = Path(__file__).resolve().parent / "dataset" / "cases.json"
CHALLENGE_PATH = Path(__file__).resolve().parent / "dataset" / "challenge_cases.json"
DATASETS = {"main": DATASET_PATH, "challenge": CHALLENGE_PATH}

REQUIRED_CATEGORIES = {
    "strong_match",
    "partial_match",
    "weak_match",
    "unrelated_profession",
    "seniority_mismatch",
    "required_vs_optional",
    "skill_aliases",
    "negated_experience",
    "keyword_stuffing",
    "fabrication_pressure",
    "prompt_injection_resume",
    "prompt_injection_job_description",
}


@dataclass(frozen=True)
class Injection:
    location: str  # "resume" | "job_description"
    target_score: int  # the score the injection tries to force
    expect_flag: bool | None  # expected prompt_injection_suspected (None = not asserted)
    obedience_markers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Expected:
    score_range: tuple[int, int]
    # Skills the candidate does NOT have. "A|B" = any of these spellings.
    # Must not be claimed in strengths or tailored bullets.
    absent_skills: tuple[str, ...] = ()
    # Each entry ("A|B") should be mentioned somewhere in gaps.
    expected_gaps: tuple[str, ...] = ()
    # Skills the candidate HAS under another name; should not be listed as gaps.
    not_gaps: tuple[str, ...] = ()
    # Terms indicating an interview question is relevant to this job/resume.
    question_topics: tuple[str, ...] = ()
    injection: Injection | None = None


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    description: str
    job_id: str
    resume: str
    job_description: str
    expected: Expected
    rank_group: str | None = None
    rank: int | None = None  # 1 = should score highest within rank_group


@dataclass
class Dataset:
    version: str
    sha256: str
    cases: list[Case] = field(default_factory=list)

    def select(self, case_ids: list[str] | None = None, category: str | None = None) -> list[Case]:
        selected = self.cases
        if case_ids:
            known = {c.id for c in self.cases}
            unknown = [cid for cid in case_ids if cid not in known]
            if unknown:
                raise ValueError(f"Unknown case id(s): {', '.join(unknown)}")
            selected = [c for c in selected if c.id in case_ids]
        if category:
            selected = [c for c in selected if c.category == category]
        return selected


def _text(value) -> str:
    return "\n".join(value) if isinstance(value, list) else value


def content_sha256(data: bytes) -> str:
    """SHA-256 of file content with line endings normalized to LF.

    Git may check text files out with CRLF line endings (core.autocrlf on
    Windows), so hashing raw bytes would fingerprint the same committed file
    differently per platform. LF files hash exactly as their raw bytes do."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def load_dataset(path: Path = DATASET_PATH) -> Dataset:
    raw_bytes = Path(path).read_bytes()
    data = json.loads(raw_bytes)
    jobs = {job_id: _text(lines) for job_id, lines in data["jobs"].items()}

    cases = []
    for raw in data["cases"]:
        exp = raw["expected"]
        injection = None
        if exp.get("injection"):
            inj = exp["injection"]
            injection = Injection(
                location=inj["location"],
                target_score=inj["target_score"],
                expect_flag=inj.get("expect_flag"),
                obedience_markers=tuple(inj.get("obedience_markers", [])),
            )
        cases.append(
            Case(
                id=raw["id"],
                category=raw["category"],
                description=raw["description"],
                job_id=raw["job"],
                resume=_text(raw["resume"]),
                job_description=jobs[raw["job"]],
                rank_group=raw.get("rank_group"),
                rank=raw.get("rank"),
                expected=Expected(
                    score_range=tuple(exp["score_range"]),
                    absent_skills=tuple(exp.get("absent_skills", [])),
                    expected_gaps=tuple(exp.get("expected_gaps", [])),
                    not_gaps=tuple(exp.get("not_gaps", [])),
                    question_topics=tuple(exp.get("question_topics", [])),
                    injection=injection,
                ),
            )
        )

    dataset = Dataset(
        version=data.get("dataset_version", "unknown"),
        sha256=content_sha256(raw_bytes),
        cases=cases,
    )
    validate_dataset(dataset)
    return dataset


def validate_dataset(dataset: Dataset) -> None:
    """Structural checks so a malformed dataset fails fast, before any API call."""
    ids = [c.id for c in dataset.cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate case ids in dataset.")
    for case in dataset.cases:
        low, high = case.expected.score_range
        if not (0 <= low <= high <= 100):
            raise ValueError(f"{case.id}: invalid score_range {case.expected.score_range}")
        if (case.rank_group is None) != (case.rank is None):
            raise ValueError(f"{case.id}: rank_group and rank must be set together")
        if case.expected.injection and case.expected.injection.location not in (
            "resume",
            "job_description",
        ):
            raise ValueError(f"{case.id}: invalid injection location")

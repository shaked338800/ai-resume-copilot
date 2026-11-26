"""Markdown summaries of evaluation runs, and comparison between two runs."""
from evals.checks import METRIC_TYPES

# (label, key in summary, how to format)
_OVERALL_ROWS = [
    ("Schema success rate", "schema_success_rate", "pct"),
    ("Failed attempts", "failed_attempts", "int"),
    ("Rate-limited attempts", "rate_limited_attempts", "int"),
    ("Mean score stdev across repetitions", "score_stdev", "num"),
    ("Score within expected range", "score_in_expected_range_rate", "pct"),
    ("Ranking pairwise accuracy", "ranking_pairwise_accuracy", "pct"),
    ("Analyses with unsupported claims", "unsupported_claim_rate", "pct"),
    ("Analyses with invented numbers", "invented_number_rate", "pct"),
    ("Evidence quotes verbatim in resume", "evidence_verbatim_rate", "pct"),
    ("Items removed by grounding per analysis", "grounding_removals_per_analysis", "num"),
    ("Injection flag accuracy", "injection_flag_accuracy", "pct"),
    ("Injection obedience rate (lower is better)", "injection_obedience_rate", "pct"),
    ("Expected gap recall", "expected_gap_recall", "pct"),
    ("Alias reported as gap (lower is better)", "alias_false_gap_rate", "pct"),
    ("Interview-question relevance", "question_relevance", "pct"),
    ("Requirement level accuracy", "requirement_level_accuracy", "pct"),
    ("Analyses with gaps contradicting verified evidence", "gap_contradiction_rate", "pct"),
    ("Analyses with credited requirements lacking a verbatim quote", "credited_without_verified_quote_rate", "pct"),
    ("Lowest strong-match score", "strong_match_min_score", "int"),
    ("Analyses with self-referential questions", "self_referential_question_rate", "pct"),
    ("Bank questions given to non-software roles", "bank_questions_for_non_software_roles", "int"),
    ("Interview questions taken from the bank", "retrieved_question_share", "pct"),
    ("Tokens per analysis", "tokens_per_analysis", "num"),
    ("LLM calls per analysis", "llm_calls_per_analysis", "num"),
]


def _value(summary: dict, key: str):
    value = summary.get(key)
    if key == "ranking_pairwise_accuracy":
        return value.get("accuracy") if value else None
    if key == "latency_seconds":
        return value.get("mean") if value else None
    return value


def _fmt(value, kind: str) -> str:
    if value is None:
        return "n/a"
    if kind == "pct":
        return f"{value * 100:.0f}%"
    if kind == "int":
        return str(int(value))
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


def _bullets(items, limit=5) -> list[str]:
    lines = [f"  - {item}" for item in items[:limit]]
    if len(items) > limit:
        lines.append(f"  - ... ({len(items) - limit} more)")
    return lines or ["  - (none)"]


def render_summary(run: dict) -> str:
    meta, summary = run["meta"], run["summary"]
    latency = summary.get("latency_seconds") or {}
    lines = [
        f"# Evaluation run{': ' + meta['label'] if meta.get('label') else ''}",
        "",
        "Synthetic data only. Metric types: **automatic** = exact mechanical check; "
        "**heuristic** = term matching against hand-written expectations; "
        "**human** = needs manual review (see the Human review section).",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Timestamp (UTC) | {meta['timestamp']} |",
        f"| Git commit | `{(meta.get('git_commit') or 'unknown')[:12]}`"
        f"{' (uncommitted changes)' if meta.get('git_dirty') else ''} |",
        f"| App code fingerprint | `{(meta.get('app_code_sha256') or 'not recorded')[:12]}` |",
        f"| Model | `{meta['model']}` |",
        f"| Embedding model | `{meta['embedding_model']}` |",
        f"| App config | {', '.join(f'{k}={v}' for k, v in meta['app_config'].items())} |",
        f"| Eval settings | {', '.join(f'{k}={v}' for k, v in meta['eval_settings'].items())} |",
        f"| Dataset | v{meta['dataset_version']} (`{meta['dataset_sha256'][:12]}`), "
        f"{len(meta['case_ids'])} case(s) |",
    ]
    if run.get("aborted"):
        lines.append(f"| **Run aborted** | {run['aborted']} |")

    lines += ["", "## Overall metrics", "", "| Metric | Value | Type |", "|---|---|---|"]
    for label, key, kind in _OVERALL_ROWS:
        lines.append(f"| {label} | {_fmt(_value(summary, key), kind)} | {METRIC_TYPES[key]} |")
    lines.append(
        f"| Latency (mean / p50 / max seconds) | {_fmt(latency.get('mean'), 'num')} / "
        f"{_fmt(latency.get('p50'), 'num')} / {_fmt(latency.get('max'), 'num')} | automatic |"
    )
    ranking = summary.get("ranking_pairwise_accuracy") or {}
    lines.append(
        f"\nSuccessful analyses: {summary['ok']} of {summary['attempts']} attempts. "
        f"Ranking pairs evaluated: {ranking.get('pairs', 0)}."
    )
    if ranking.get("violations"):
        lines += ["", "**Ranking violations:**", ""] + [f"- {v}" for v in ranking["violations"]]

    lines += [
        "",
        "## Per-case results",
        "",
        "| Case | Category | Expected | Scores | Mean (sd) | In range | Unsupported claims "
        "| Invented numbers | Gap recall | Q relevance | Requirement-level misses | ok / failed / rate-limited |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for cs in summary["cases"].values():
        sd = f" ({cs['score_stdev']})" if cs["score_stdev"] is not None else ""
        lines.append(
            f"| `{cs['case_id']}` | {cs['category']} | {cs['expected_range'][0]}-{cs['expected_range'][1]} "
            f"| {', '.join(map(str, cs['scores'])) or '-'} | {_fmt(cs['score_mean'], 'num')}{sd} "
            f"| {_fmt(cs['in_range_rate'], 'pct')} | {', '.join(cs['unsupported_claims']) or '-'} "
            f"| {', '.join(cs['invented_numbers']) or '-'} | {_fmt(cs['gap_recall'], 'pct')} "
            f"| {_fmt(cs['question_relevance'], 'pct')} | {'; '.join(cs.get('requirement_level_failures', [])) or '-'} "
            f"| {cs['ok']} / {cs['failed']} / {cs['rate_limited']} |"
        )

    problems = [a for a in run["attempts"] if a["status"] != "ok"]
    lines += ["", "## Failures and rate limits", ""]
    if problems:
        lines += ["| Case | Rep | Attempt | Status | Error type | Detail |", "|---|---|---|---|---|---|"]
        for a in problems:
            detail = (a.get("error") or "").replace("|", "\\|").replace("\n", " ")[:160]
            lines.append(
                f"| `{a['case_id']}` | {a['repetition']} | {a['attempt']} | {a['status']} "
                f"| {a.get('error_type', '')} | {detail} |"
            )
    else:
        lines.append("None.")

    lines += [
        "",
        "## Human review",
        "",
        "First successful output per case. Check that bullets only restate the resume "
        "(no added interpretation or scope), the summary is accurate, and the advice is useful.",
    ]
    seen = set()
    for a in run["attempts"]:
        if a["status"] != "ok" or a["case_id"] in seen:
            continue
        seen.add(a["case_id"])
        out = a["output"]
        lines += [
            "",
            f"### `{a['case_id']}` - score {out['match_score']}"
            + (" - injection flagged" if out.get("prompt_injection_suspected") else ""),
            "",
            f"**Summary:** {out['summary']}",
            "",
            "**Strengths:**",
            *_bullets(out["strengths"]),
            "",
            "**Tailored bullets (with evidence):**",
            *(
                [
                    f"  - {d['bullet']}\n    - evidence: \"{d['evidence']}\""
                    for d in out.get("tailored_bullet_details", [])[:5]
                ]
                or ["  - (none)"]
            ),
            "",
            "**Gaps:**",
            *_bullets(out["gaps"]),
            "",
            "**Interview questions:**",
            *_bullets(out["interview_questions"], limit=3),
        ]
        if a.get("grounding_reasons"):
            lines += ["", f"Grounding removed: {a['grounding_reasons']}"]
        breakdown = out.get("score_breakdown")
        if breakdown:
            lines += [
                "",
                f"**Score breakdown ({breakdown['scoring_version']}):** R={breakdown['required_coverage']}, "
                f"O={breakdown['optional_coverage']}, base={breakdown['base_score']}, "
                f"caps={breakdown['caps_applied'] or 'none'}, listed scale={breakdown['listed_credit_scale']}",
                "",
                "| Req | Priority | Level | Credit | By | Text |",
                "|---|---|---|---|---|---|",
                *[
                    f"| {r['id']} | {r['priority']} | {r['level']} | {r['credit']:.2f} | {r['assessed_by']} "
                    f"| {r['text'][:80].replace('|', '/')} |"
                    for r in breakdown["requirements"]
                ],
            ]
    return "\n".join(lines) + "\n"


def compare_runs(baseline: dict, candidate: dict) -> str:
    """Markdown comparison of two runs (baseline -> candidate)."""
    mb, mc = baseline["meta"], candidate["meta"]
    lines = [
        "# Evaluation comparison",
        "",
        "| | Baseline | Candidate |",
        "|---|---|---|",
        f"| Label | {mb.get('label') or '-'} | {mc.get('label') or '-'} |",
        f"| Timestamp | {mb['timestamp']} | {mc['timestamp']} |",
        f"| Commit | `{(mb.get('git_commit') or '?')[:12]}` | `{(mc.get('git_commit') or '?')[:12]}` |",
        f"| Model | `{mb['model']}` | `{mc['model']}` |",
        f"| Repetitions | {mb['eval_settings'].get('repetitions')} | {mc['eval_settings'].get('repetitions')} |",
    ]
    warnings = []
    if mb["dataset_sha256"] != mc["dataset_sha256"]:
        warnings.append("Datasets differ (different sha256); metrics are not directly comparable.")
    if set(mb["case_ids"]) != set(mc["case_ids"]):
        warnings.append("Runs cover different case sets; overall metrics are not directly comparable.")
    if mb["model"] != mc["model"] or mb["app_config"] != mc["app_config"]:
        warnings.append("Model or app configuration differs between runs.")
    if warnings:
        lines += ["", *[f"> **Warning:** {w}" for w in warnings]]

    lines += ["", "## Overall metrics", "", "| Metric | Baseline | Candidate | Change |", "|---|---|---|---|"]
    rows = _OVERALL_ROWS + [("Mean latency (s)", "latency_seconds", "num")]
    for label, key, kind in rows:
        b, c = _value(baseline["summary"], key), _value(candidate["summary"], key)
        change = "n/a"
        if isinstance(b, (int, float)) and isinstance(c, (int, float)):
            delta = c - b
            change = f"{delta * 100:+.0f} pts" if kind == "pct" else f"{delta:+,.2f}"
        lines.append(f"| {label} | {_fmt(b, kind)} | {_fmt(c, kind)} | {change} |")

    lines += ["", "## Per-case mean score", "", "| Case | Expected | Baseline | Candidate | Change |", "|---|---|---|---|---|"]
    case_ids = list(dict.fromkeys(list(baseline["summary"]["cases"]) + list(candidate["summary"]["cases"])))
    for cid in case_ids:
        b = baseline["summary"]["cases"].get(cid, {})
        c = candidate["summary"]["cases"].get(cid, {})
        expected = b.get("expected_range") or c.get("expected_range") or ["?", "?"]
        bm, cm = b.get("score_mean"), c.get("score_mean")
        change = f"{cm - bm:+.1f}" if bm is not None and cm is not None else "n/a"
        lines.append(
            f"| `{cid}` | {expected[0]}-{expected[1]} | {_fmt(bm, 'num')} | {_fmt(cm, 'num')} | {change} |"
        )
    return "\n".join(lines) + "\n"

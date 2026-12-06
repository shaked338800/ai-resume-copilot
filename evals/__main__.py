"""CLI for the evaluation framework. Run from the repository root:

    python -m evals list
    python -m evals run --cases backend_strong,keyword_stuffing --repetitions 2
    python -m evals run --category prompt_injection_resume
    python -m evals run                      # whole dataset, 1 repetition
    python -m evals report evals/results/<run>.json
    python -m evals compare evals/results/<baseline>.json evals/results/<candidate>.json

`run` makes real (free-tier) API calls; everything else is offline.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from app import languages
from evals.dataset import DATASETS, load_dataset
from evals.report import compare_runs, render_summary

DEFAULT_OUT_DIR = Path(__file__).resolve().parent / "results"


def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_list(args) -> int:
    dataset = load_dataset(DATASETS[args.dataset])
    print(f"Dataset v{dataset.version}: {len(dataset.cases)} cases\n")
    for case in dataset.cases:
        low, high = case.expected.score_range
        print(f"  {case.id:34} {case.category:34} expected {low}-{high}")
    return 0


def cmd_run(args) -> int:
    import datetime as dt
    import functools

    from evals.checks import summarize_run
    from evals.runner import TokenPacer, build_meta, real_analyze, run_cases

    dataset = load_dataset(DATASETS[args.dataset])
    reference_date = dt.date.fromisoformat(args.reference_date)
    case_ids = [c.strip() for c in args.cases.split(",")] if args.cases else None
    try:
        cases = dataset.select(case_ids, args.category)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not cases:
        print("error: no cases selected", file=sys.stderr)
        return 2

    settings = {
        "tpm_budget": args.tpm_budget,
        "estimated_tokens_per_analysis": args.estimated_tokens,
        "max_rate_limit_retries": args.max_rate_limit_retries,
        "dataset": args.dataset,
        "reference_date": reference_date.isoformat(),
        "output_language": args.output_language,
    }
    print(
        f"Running {len(cases)} case(s) x {args.repetitions} repetition(s) "
        f"= {len(cases) * args.repetitions} analyses. Paced to {args.tpm_budget} tokens/minute."
    )
    pacer = TokenPacer(budget=args.tpm_budget, estimate=args.estimated_tokens)
    attempts, aborted = run_cases(
        cases,
        repetitions=args.repetitions,
        analyze=functools.partial(real_analyze, reference_date=reference_date, output_language=args.output_language),
        pacer=pacer,
        max_rate_limit_retries=args.max_rate_limit_retries,
    )
    run = {
        "meta": build_meta(dataset, cases, args.repetitions, settings, args.label),
        "aborted": aborted,
        "attempts": attempts,
        "summary": summarize_run(cases, attempts),
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    commit = (run["meta"].get("git_commit") or "nogit")[:7]
    stem = f"{stamp}_{commit}" + (f"_{args.label}" if args.label else "")
    json_path, md_path = out_dir / f"{stem}.json", out_dir / f"{stem}.md"
    json_path.write_text(json.dumps(run, indent=2), encoding="utf-8")
    md_path.write_text(render_summary(run), encoding="utf-8")
    print(f"\nResults: {json_path}\nSummary: {md_path}")
    if aborted:
        print(f"Run aborted early: {aborted}", file=sys.stderr)
    return 0


def cmd_report(args) -> int:
    print(render_summary(_load(args.results)))
    return 0


def cmd_compare(args) -> int:
    markdown = compare_runs(_load(args.baseline), _load(args.candidate))
    if args.out:
        Path(args.out).write_text(markdown, encoding="utf-8")
        print(f"Comparison written to {args.out}")
    else:
        print(markdown)
    return 0


def cmd_embed_bank(args) -> int:
    from app.services import rag_service

    print("Embedding the question bank (paced for Gemini's free-tier per-minute limit)...")
    path = rag_service.build_embeddings_file()
    print(f"Wrote {path}")
    return 0


def cmd_retrieval(args) -> int:
    """Retrieval-only evaluation over labelled cases (embedding calls only)."""
    from evals import retrieval
    from evals.runner import app_code_sha256

    thresholds = [round(0.50 + 0.02 * i, 2) for i in range(9)]
    result = retrieval.run(thresholds)
    result["meta"] = {
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "app_code_sha256": app_code_sha256(),
    }
    lines = [
        "# Retrieval evaluation", "",
        f"Bank: {result['bank_size']} questions. Configured threshold: {result['configured_threshold']}. "
        f"App fingerprint `{result['meta']['app_code_sha256'][:12]}`.", "",
        "Relevance is a heuristic label (topic or skill-tag match, see dataset/retrieval_cases.json).", "",
        "## Threshold calibration (non-held-out cases)", "",
        "| Threshold | Precision | Supported cases with >= 3 questions | Unsupported cases with any question |",
        "|---|---|---|---|",
    ]
    for r in result["calibration"]:
        lines.append(f"| {r['threshold']:.2f} | {r['precision']} | {r['supported_cases_with_3plus']}/{r['supported_cases']} "
                     f"| {r['unsupported_cases_with_any']} |")
    lines += ["", "## All cases at the configured threshold", "",
              "| Case | Held out | Supported expected | Retrieved | Relevant | Precision | Questions (similarity) |",
              "|---|---|---|---|---|---|---|"]
    for c in result["all_at_configured"]["cases"]:
        lines.append(f"| `{c['id']}` | {c['held_out']} | {c['supported_expected']} | {c['retrieved']} | {c['relevant']} "
                     f"| {c['precision']} | {', '.join(c['questions']) or '-'} |")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out_dir / f"{stamp}_retrieval.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (out_dir / f"{stamp}_retrieval.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m evals", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    listing = sub.add_parser("list", help="list dataset cases")
    listing.add_argument("--dataset", choices=sorted(DATASETS), default="main")
    listing.set_defaults(func=cmd_list)

    run = sub.add_parser("run", help="run cases against the live pipeline (uses API quota)")
    run.add_argument("--dataset", choices=sorted(DATASETS), default="main",
                     help="main (baseline cases) or challenge (held-out cases)")
    run.add_argument("--reference-date", default="2026-11-25",
                     help="fixed 'today' for experience calculations (default 2026-11-25)")
    run.add_argument("--cases", help="comma-separated case ids (default: all)")
    run.add_argument("--category", help="only cases in this category")
    run.add_argument("--repetitions", type=int, default=1, help="runs per case (default 1)")
    run.add_argument("--label", help="short name included in result file names")
    run.add_argument(
        "--output-language",
        choices=languages.supported_codes(),
        default=languages.DEFAULT_OUTPUT_LANGUAGE,
        help="language of the model-written analysis text (default en)",
    )
    run.add_argument("--tpm-budget", type=int, default=7500, help="tokens/minute to stay under (default 7500)")
    run.add_argument(
        "--estimated-tokens", type=int, default=6500, help="expected tokens per analysis (default 6500)"
    )
    run.add_argument(
        "--max-rate-limit-retries", type=int, default=1, help="retries after a per-minute rate limit"
    )
    run.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    run.set_defaults(func=cmd_run)

    sub.add_parser("embed-bank", help="regenerate the precomputed question-bank embeddings (uses Gemini quota)").set_defaults(func=cmd_embed_bank)
    retrieval_cmd = sub.add_parser("retrieval", help="labelled retrieval evaluation and threshold calibration (embeddings only)")
    retrieval_cmd.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    retrieval_cmd.set_defaults(func=cmd_retrieval)

    report = sub.add_parser("report", help="print the Markdown summary for a results file")
    report.add_argument("results")
    report.set_defaults(func=cmd_report)

    compare = sub.add_parser("compare", help="compare two results files")
    compare.add_argument("baseline")
    compare.add_argument("candidate")
    compare.add_argument("--out", help="write the comparison to this file")
    compare.set_defaults(func=cmd_compare)
    return parser


def main(argv=None) -> int:
    # Reports contain non-ASCII text; a Windows console may default to a
    # legacy code page (e.g. cp1255) that can't print it.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    if getattr(args, "repetitions", 1) < 1:
        print("error: --repetitions must be at least 1", file=sys.stderr)
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

import argparse
import sys

from jira_to_docs.jira_client import fetch_completed_issues
from jira_to_docs.formatter import (
    apply_heuristic_classifications,
    apply_llm_classifications,
    format_issues,
)
from jira_to_docs.renderer import write_output


def main():
    parser = argparse.ArgumentParser(description="Generate release notes from Jira Cloud")
    parser.add_argument("--start-date", default=None, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default=None, help="End date (YYYY-MM-DD)")
    parser.add_argument(
        "--sprint",
        nargs="+",
        default=None,
        help='Sprint name(s) to query (e.g. --sprint "Sprint 5" "Sprint 6")',
    )
    parser.add_argument("--project", default=None, help="Jira project key")
    parser.add_argument("--output-dir", default="output", help="Output directory (default: output)")
    parser.add_argument(
        "--statuses",
        nargs="+",
        default=None,
        help='Done statuses to query (default: "Done")',
    )
    parser.add_argument(
        "--llm-model",
        default="gpt-5.2",
        help="OpenAI model for LLM tasks (default: gpt-5.2)",
    )
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Skip LLM processing; use heuristic classification only",
    )

    args = parser.parse_args()

    # Validate: need either dates or sprint(s)
    has_any_date = args.start_date or args.end_date
    has_both_dates = args.start_date and args.end_date
    has_sprint = args.sprint is not None
    if has_any_date and has_sprint:
        parser.error("Use either --start-date/--end-date or --sprint, not both")
    if has_any_date and not has_both_dates:
        parser.error("Both --start-date and --end-date are required when using date range")
    if not has_both_dates and not has_sprint:
        parser.error("Provide either --start-date and --end-date, or --sprint")

    if has_sprint:
        label = ", ".join(args.sprint)
        print(f"Fetching issues from sprint(s): {label}...")
    else:
        print(f"Fetching issues from {args.start_date} to {args.end_date}...")

    try:
        issues = fetch_completed_issues(
            start_date=args.start_date,
            end_date=args.end_date,
            project=args.project,
            done_statuses=args.statuses,
            sprints=args.sprint,
        )
    except Exception as e:
        print(f"Error fetching issues: {e}", file=sys.stderr)
        raise SystemExit(1)

    if not issues:
        print("No issues found for the given criteria.")
        raise SystemExit(0)

    print(f"Found {len(issues)} issue(s). Generating release notes...")

    # LLM classification step
    narratives = None
    if not args.skip_llm:
        try:
            from jira_to_docs.llm import classify_and_rewrite, generate_narratives

            print("Classifying and rewriting issues with LLM...")
            classifications = classify_and_rewrite(issues, model=args.llm_model)
            issues = apply_llm_classifications(issues, classifications)

            data = format_issues(issues, args.start_date, args.end_date, sprint_names=args.sprint)

            print("Generating narrative summaries with LLM...")
            narratives = generate_narratives(
                data["categorized"], model=args.llm_model
            )
        except Exception as e:
            print(f"LLM processing failed, falling back to heuristics: {e}", file=sys.stderr)
            issues = apply_heuristic_classifications(issues)
            data = format_issues(issues, args.start_date, args.end_date, sprint_names=args.sprint)
    else:
        print("Skipping LLM (heuristic mode)...")
        issues = apply_heuristic_classifications(issues)
        data = format_issues(issues, args.start_date, args.end_date, sprint_names=args.sprint)

    if narratives:
        data["narratives"] = narratives

    md_path, html_path = write_output(data, args.output_dir)

    print(f"Markdown: {md_path}")
    print(f"HTML:     {html_path}")

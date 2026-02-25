import argparse
import sys

from jira_to_docs.jira_client import fetch_completed_issues
from jira_to_docs.formatter import format_issues
from jira_to_docs.renderer import write_output


def main():
    parser = argparse.ArgumentParser(description="Generate release notes from Jira Cloud")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--project", default=None, help="Jira project key")
    parser.add_argument("--output-dir", default="output", help="Output directory (default: output)")
    parser.add_argument(
        "--statuses",
        nargs="+",
        default=None,
        help='Done statuses to query (default: "Done")',
    )

    args = parser.parse_args()

    print(f"Fetching issues from {args.start_date} to {args.end_date}...")
    try:
        issues = fetch_completed_issues(
            start_date=args.start_date,
            end_date=args.end_date,
            project=args.project,
            done_statuses=args.statuses,
        )
    except Exception as e:
        print(f"Error fetching issues: {e}", file=sys.stderr)
        raise SystemExit(1)

    if not issues:
        print("No issues found for the given date range.")
        raise SystemExit(0)

    print(f"Found {len(issues)} issue(s). Generating release notes...")
    data = format_issues(issues, args.start_date, args.end_date)
    md_path, html_path = write_output(data, args.output_dir)

    print(f"Markdown: {md_path}")
    print(f"HTML:     {html_path}")

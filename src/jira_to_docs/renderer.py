from pathlib import Path

from jinja2 import Environment, FileSystemLoader


TEMPLATE_DIR = Path(__file__).parent / "templates"


def _subtitle(data: dict) -> str:
    sprint_names = data.get("sprint_names")
    if sprint_names:
        return f"**{', '.join(sprint_names)}** — {data['total_count']} issue(s)"
    return f"**{data['start_date']}** to **{data['end_date']}** — {data['total_count']} issue(s)"


def render_markdown(data: dict) -> str:
    lines = [
        f"# Release Notes",
        _subtitle(data),
        "",
    ]

    narratives = data.get("narratives")

    # Section 1: Narrative Summaries
    lines.append("---")
    lines.append("")
    lines.append("## Release Highlights")
    lines.append("")

    if narratives and narratives.get("features_narrative"):
        lines.append("### New Features & Improvements")
        lines.append("")
        lines.append(narratives["features_narrative"])
        lines.append("")

    if narratives and narratives.get("bugfixes_narrative"):
        lines.append("### Bug Fixes")
        lines.append("")
        lines.append(narratives["bugfixes_narrative"])
        lines.append("")

    if narratives and narratives.get("infra_table"):
        lines.append("### Infrastructure Changes")
        lines.append("")
        lines.append("| What | Why |")
        lines.append("|------|-----|")
        for row in narratives["infra_table"]:
            lines.append(f"| {row['what']} | {row['why']} |")
        lines.append("")

    if not narratives:
        # Fallback: list by category
        for category, issues in data.get("categorized", {}).items():
            lines.append(f"### {category} ({len(issues)})")
            lines.append("")
            for issue in issues:
                desc = issue.get("llm_description", issue["summary"])
                lines.append(f"- [{issue['key']}]({issue['url']}) — {desc}")
            lines.append("")

    # Section 2: Team Internal Summary
    lines.append("---")
    lines.append("")
    lines.append("## Team Internal Summary")
    lines.append("")

    # Metrics table
    metrics = data.get("metrics", [])
    if metrics:
        lines.append("### Release Overview")
        lines.append("")
        lines.append("| Category | Count |")
        lines.append("|----------|-------|")
        for row in metrics:
            lines.append(f"| {row['category']} | {row['count']} |")
        lines.append("")

    # Per-sprint tables
    sprint_groups = data.get("sprint_groups", {})
    for sprint_name, issues in sprint_groups.items():
        lines.append(f"### {sprint_name}")
        lines.append("")
        lines.append("| Ticket ID | Description | Detail | Link | Type | Reporter |")
        lines.append("|-----------|-------------|--------|------|------|----------|")
        for issue in issues:
            desc = issue.get("llm_description", issue["summary"])
            detail = issue.get("llm_detail", "")
            link = f"[{issue['key']}]({issue['url']})"
            category = issue.get("llm_category", issue["type"])
            reporter = issue.get("reporter", "Unknown")
            lines.append(f"| {issue['key']} | {desc} | {detail} | {link} | {category} | {reporter} |")
        lines.append("")

    return "\n".join(lines)


def render_html(data: dict) -> str:
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("release_notes.html")
    return template.render(**data)


def write_output(data: dict, output_dir: str) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    sprint_names = data.get("sprint_names")
    if sprint_names:
        slug = "-".join(s.replace(" ", "-") for s in sprint_names)
        basename = f"release-notes-{slug}"
    else:
        basename = f"release-notes-{data['start_date']}-to-{data['end_date']}"
    md_path = out / f"{basename}.md"
    html_path = out / f"{basename}.html"

    md_path.write_text(render_markdown(data))
    html_path.write_text(render_html(data))

    return md_path, html_path

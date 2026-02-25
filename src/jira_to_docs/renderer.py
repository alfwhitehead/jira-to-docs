from pathlib import Path

from jinja2 import Environment, FileSystemLoader


TEMPLATE_DIR = Path(__file__).parent / "templates"


def render_markdown(data: dict) -> str:
    lines = [
        f"# Release Notes",
        f"**{data['start_date']}** to **{data['end_date']}** — {data['total_count']} issue(s)",
        "",
    ]

    for type_name, issues in data["groups"].items():
        lines.append(f"## {type_name} ({len(issues)})")
        lines.append("")
        for issue in issues:
            lines.append(f"- [{issue['key']}]({issue['url']}) — {issue['summary']}")
        lines.append("")

    return "\n".join(lines)


def render_html(data: dict) -> str:
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("release_notes.html")
    return template.render(**data)


def write_output(data: dict, output_dir: str) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    basename = f"release-notes-{data['start_date']}-to-{data['end_date']}"
    md_path = out / f"{basename}.md"
    html_path = out / f"{basename}.html"

    md_path.write_text(render_markdown(data))
    html_path.write_text(render_html(data))

    return md_path, html_path

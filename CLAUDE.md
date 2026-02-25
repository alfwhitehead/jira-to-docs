# jira-to-docs

CLI tool that generates release notes from Jira Cloud issues, enhanced with LLM-generated narratives.

## Quick Reference

```bash
uv run jira-to-docs --start-date 2026-02-01 --end-date 2026-02-25          # by date range
uv run jira-to-docs --sprint "Sprint 8"                                     # by sprint
uv run jira-to-docs --sprint "Sprint 7" "Sprint 8"                          # multiple sprints
uv run jira-to-docs --start-date 2026-02-01 --end-date 2026-02-25 --skip-llm  # heuristic only
uv sync   # install/update dependencies
```

## Project Structure

```
src/jira_to_docs/
├── cli.py          # Entrypoint (main). Argparse flags, orchestrates pipeline
├── jira_client.py  # Jira Cloud REST API client (search/jql, field discovery)
├── formatter.py    # Issue grouping (by category, sprint, type) and metrics
├── llm.py          # OpenAI integration (classify_and_rewrite, generate_narratives)
├── renderer.py     # Markdown renderer + Jinja2 HTML renderer, write_output()
└── templates/
    └── release_notes.html  # Jinja2 HTML template
```

## Architecture / Data Flow

```
Jira API → fetch_completed_issues()
         → classify_and_rewrite()       # LLM: categories + descriptions + details
         → apply_llm_classifications()   # enrich issue dicts
         → format_issues()              # group by category/sprint, compute metrics
         → generate_narratives()        # LLM: prose summaries for features/bugs/infra
         → write_output()               # render markdown + HTML to output/
```

## Key Design Decisions

- **Two LLM calls, not per-issue**: `classify_and_rewrite` sends all issues in one prompt (JSON mode, temp 0.3), `generate_narratives` sends categorized groups in one prompt (temp 0.4). This minimizes API calls and cost.
- **Graceful fallback**: If LLM fails or `--skip-llm` is passed, heuristic classification maps Jira types to Feature/Bug/Infra/Task categories. Labels/components with infra-related keywords trigger Infra classification.
- **ADF to text**: Jira API v3 returns descriptions in Atlassian Document Format (nested JSON). `_adf_to_text()` recursively walks the tree extracting text nodes. Description is truncated to 500 chars before sending to LLM.
- **Sprint field discovery**: Sprint is a custom field; `discover_sprint_field()` calls `/rest/api/3/field` and matches on `com.pyxis.greenhopper.jira:gh-sprint` schema to find the field ID dynamically.
- **Output has two sections**: (1) Release Highlights with narrative prose and infra table, (2) Team Internal Summary with metrics table and per-sprint detail tables.

## Issue Dict Shape

After LLM enrichment, each issue dict contains:

```python
{
    "key": "PROJ-123",
    "url": "https://...",
    "summary": "original Jira summary",
    "description": "plain text from ADF body",
    "type": "Bug",                    # original Jira issue type
    "priority": "High",
    "assignee": "Name",
    "reporter": "Name",
    "sprints": ["Sprint 5"],          # from discovered sprint custom field
    "labels": [...],
    "components": [...],
    "resolution_date": "...",
    "llm_category": "Bug",            # Feature|Bug|Infra|Task
    "llm_description": "rewritten",   # one-line release note description
    "llm_detail": "specifics...",     # one-line detail of what was done
}
```

## Environment Variables

Set in `.env` (see `.env.example`):
- `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` — Jira Cloud credentials
- `JIRA_PROJECT` — optional default project key
- `OPENAI_API_KEY` — required for LLM features

## CLI Flags

Provide either `--start-date`/`--end-date` or `--sprint` (mutually exclusive).

| Flag | Default | Description |
|------|---------|-------------|
| `--start-date` | — | Start date YYYY-MM-DD (requires --end-date) |
| `--end-date` | — | End date YYYY-MM-DD (requires --start-date) |
| `--sprint` | — | Sprint name(s) to query (space-separated) |
| `--project` | env `JIRA_PROJECT` | Jira project key |
| `--output-dir` | `output` | Output directory |
| `--statuses` | `Done` | Done statuses to query (space-separated) |
| `--llm-model` | `gpt-5.2` | OpenAI model name |
| `--skip-llm` | false | Skip LLM, use heuristic classification only |

## Conventions

- Uses `uv` for dependency management (pyproject.toml + uv.lock)
- Build backend: hatchling
- Python >=3.10 (uses `X | Y` union syntax)
- No test suite yet
- Output files: `release-notes-{start}-to-{end}.{md,html}` (date mode) or `release-notes-Sprint-N.{md,html}` (sprint mode)

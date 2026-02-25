import json
import os

from openai import OpenAI


DEFAULT_MODEL = "gpt-5.2"


def _get_client() -> OpenAI:
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        raise ValueError(
            "Missing OPENAI_API_KEY. Set it in your environment or .env file."
        )
    return OpenAI(api_key=api_key)


def classify_and_rewrite(
    issues: list[dict], model: str = DEFAULT_MODEL
) -> dict[str, dict]:
    """Classify issues into Feature/Bug/Infra/Task and rewrite descriptions.

    Sends all issues in one prompt, returns a dict mapping each issue key to
    {"category": "Feature"|"Bug"|"Infra"|"Task", "description": "rewritten text"}.
    """
    client = _get_client()

    issue_summaries = []
    for issue in issues:
        entry = {
            "key": issue["key"],
            "summary": issue["summary"],
            "type": issue["type"],
            "labels": issue.get("labels", []),
            "components": issue.get("components", []),
        }
        if issue.get("description"):
            entry["description"] = issue["description"][:500]
        issue_summaries.append(entry)

    prompt = f"""You are a release notes editor. Given the following Jira issues (with summary and optional description/body text), classify each into exactly one category and rewrite the summary as a clear, concise release note description. Also produce a one-line "detail" that summarizes the specifics of what was done, drawing on the description field if available.

Categories:
- Feature: New features, stories, enhancements, improvements
- Bug: Bug fixes, defect resolutions
- Infra: Infrastructure, DevOps, CI/CD, build system, dependency updates
- Task: Other tasks that don't fit the above

Issues:
{json.dumps(issue_summaries, indent=2)}

Return a JSON object where each key is the issue key and the value is an object with:
- "category" (one of Feature, Bug, Infra, Task)
- "description" (a rewritten one-line description suitable for release notes)
- "detail" (a one-line summary of the specifics of the fix or change, based on the description body if available; if no description was provided, write a brief detail based on the summary)

Example:
{{"PROJ-1": {{"category": "Bug", "description": "Fixed login timeout on slow connections", "detail": "Increased HTTP client timeout from 5s to 30s and added retry logic for token refresh"}}}}

Return ONLY the JSON object, no other text."""

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.3,
    )

    return json.loads(response.choices[0].message.content)


def generate_narratives(
    categorized_issues: dict[str, list[dict]], model: str = DEFAULT_MODEL
) -> dict:
    """Generate narrative prose for release notes sections.

    Takes categorized groups (Feature/Bug/Infra/Task -> list of issues),
    returns a dict with:
    - features_narrative: prose paragraph about new features
    - bugfixes_narrative: prose paragraph about bug fixes
    - infra_table: list of {"what": ..., "why": ...} objects
    """
    client = _get_client()

    sections = {}
    for category, issues in categorized_issues.items():
        sections[category] = [
            {"key": i["key"], "description": i.get("llm_description", i["summary"])}
            for i in issues
        ]

    prompt = f"""You are a technical writer creating release notes. Given the categorized issues below, generate:

1. A "features_narrative" — a 2-4 sentence prose paragraph summarizing the new features and improvements in this release. Write in third person, past tense. Be specific but concise.

2. A "bugfixes_narrative" — a 2-4 sentence prose paragraph summarizing the bug fixes. Write in third person, past tense. Be specific but concise.

3. An "infra_table" — a JSON array of objects with "what" (short description of the infrastructure change) and "why" (brief rationale). One entry per infrastructure issue.

If a category has no issues, return an empty string for narratives or empty array for infra_table.

Categorized issues:
{json.dumps(sections, indent=2)}

Return a JSON object with keys "features_narrative", "bugfixes_narrative", and "infra_table". Return ONLY the JSON object."""

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.4,
    )

    return json.loads(response.choices[0].message.content)

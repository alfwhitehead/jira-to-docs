import os

import requests
from dotenv import load_dotenv


def get_credentials():
    load_dotenv()
    url = os.environ.get("JIRA_URL", "").rstrip("/")
    email = os.environ.get("JIRA_EMAIL", "")
    token = os.environ.get("JIRA_API_TOKEN", "")
    if not all([url, email, token]):
        raise SystemExit(
            "Missing Jira credentials. Set JIRA_URL, JIRA_EMAIL, and JIRA_API_TOKEN "
            "in your environment or .env file."
        )
    return url, email, token


def discover_sprint_field(url: str, email: str, token: str) -> str | None:
    """Find the sprint custom field ID by matching on the Greenhopper sprint schema."""
    resp = requests.get(
        f"{url}/rest/api/3/field",
        auth=(email, token),
        timeout=30,
    )
    if not resp.ok:
        return None
    for field in resp.json():
        schema = field.get("schema", {})
        if schema.get("custom") == "com.pyxis.greenhopper.jira:gh-sprint":
            return field["id"]
    return None


def _adf_to_text(adf: dict | None) -> str:
    """Extract plain text from Atlassian Document Format JSON."""
    if not adf or not isinstance(adf, dict):
        return ""
    parts: list[str] = []

    def walk(node):
        if isinstance(node, str):
            parts.append(node)
            return
        if isinstance(node, dict):
            if node.get("type") == "text":
                parts.append(node.get("text", ""))
            for child in node.get("content", []):
                walk(child)

    walk(adf)
    return " ".join(parts).strip()


def _extract_sprint_names(sprint_data: list | None) -> list[str]:
    """Extract sprint names from the sprint custom field value."""
    if not sprint_data:
        return []
    names = []
    for sprint in sprint_data:
        if isinstance(sprint, dict) and sprint.get("name"):
            names.append(sprint["name"])
        elif isinstance(sprint, str):
            # Fallback: parse "com.atlassian.greenhopper...@abc[...,name=Sprint 1,...]"
            import re
            match = re.search(r"name=([^,\]]+)", sprint)
            if match:
                names.append(match.group(1))
    return names


def fetch_completed_issues(
    start_date: str | None = None,
    end_date: str | None = None,
    project: str | None = None,
    done_statuses: list[str] | None = None,
    sprints: list[str] | None = None,
) -> list[dict]:
    """Fetch issues that moved to done status during a date range or within given sprints."""
    url, email, token = get_credentials()

    if project is None:
        project = os.environ.get("JIRA_PROJECT", "")

    if done_statuses is None:
        done_statuses = ["Done"]

    # Discover sprint custom field
    sprint_field_id = discover_sprint_field(url, email, token)

    # Build JQL based on sprint or date range mode
    status_list = ", ".join(f'"{s}"' for s in done_statuses)
    if sprints:
        sprint_list = ", ".join(f'"{s}"' for s in sprints)
        jql = f"sprint in ({sprint_list}) AND status in ({status_list})"
    else:
        jql = f'status changed to ({status_list}) DURING ("{start_date}", "{end_date}")'
    if project:
        jql = f'project = "{project}" AND {jql}'

    issues: list[dict] = []
    next_page_token = None

    fields_list = [
        "summary", "description", "issuetype", "priority", "assignee",
        "resolutiondate", "labels", "components", "reporter",
    ]
    if sprint_field_id:
        fields_list.append(sprint_field_id)

    while True:
        body = {
            "jql": jql,
            "maxResults": 100,
            "fields": fields_list,
        }
        if next_page_token:
            body["nextPageToken"] = next_page_token

        resp = requests.post(
            f"{url}/rest/api/3/search/jql",
            auth=(email, token),
            json=body,
            timeout=30,
        )
        if not resp.ok:
            raise Exception(f"{resp.status_code} {resp.reason}: {resp.text}")
        data = resp.json()

        for raw in data["issues"]:
            fields = raw["fields"]
            assignee = fields.get("assignee")
            reporter = fields.get("reporter")
            sprints = _extract_sprint_names(
                fields.get(sprint_field_id) if sprint_field_id else None
            )
            description_text = _adf_to_text(fields.get("description"))
            issues.append(
                {
                    "key": raw["key"],
                    "url": f"{url}/browse/{raw['key']}",
                    "summary": fields["summary"],
                    "description": description_text,
                    "type": fields["issuetype"]["name"],
                    "priority": fields.get("priority", {}).get("name", "None"),
                    "assignee": assignee["displayName"] if assignee else "Unassigned",
                    "reporter": reporter["displayName"] if reporter else "Unknown",
                    "resolution_date": fields.get("resolutiondate", ""),
                    "labels": fields.get("labels", []),
                    "components": [c["name"] for c in fields.get("components", [])],
                    "sprints": sprints,
                }
            )

        next_page_token = data.get("nextPageToken")
        if not next_page_token:
            break

    return issues

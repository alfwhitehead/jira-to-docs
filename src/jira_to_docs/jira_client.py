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


def fetch_completed_issues(
    start_date: str,
    end_date: str,
    project: str | None = None,
    done_statuses: list[str] | None = None,
) -> list[dict]:
    """Fetch issues that moved to done status during the given date range."""
    url, email, token = get_credentials()

    if project is None:
        project = os.environ.get("JIRA_PROJECT", "")

    if done_statuses is None:
        done_statuses = ["Done"]

    status_list = ", ".join(f'"{s}"' for s in done_statuses)
    jql = f'status changed to ({status_list}) DURING ("{start_date}", "{end_date}")'
    if project:
        jql = f'project = "{project}" AND {jql}'

    issues: list[dict] = []
    next_page_token = None

    fields_list = ["summary", "issuetype", "priority", "assignee", "resolutiondate", "labels", "components"]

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
            issues.append(
                {
                    "key": raw["key"],
                    "url": f"{url}/browse/{raw['key']}",
                    "summary": fields["summary"],
                    "type": fields["issuetype"]["name"],
                    "priority": fields.get("priority", {}).get("name", "None"),
                    "assignee": assignee["displayName"] if assignee else "Unassigned",
                    "resolution_date": fields.get("resolutiondate", ""),
                    "labels": fields.get("labels", []),
                    "components": [c["name"] for c in fields.get("components", [])],
                }
            )

        next_page_token = data.get("nextPageToken")
        if not next_page_token:
            break

    return issues

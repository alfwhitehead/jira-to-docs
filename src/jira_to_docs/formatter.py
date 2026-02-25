import re

PRIORITY_ORDER = {"Highest": 0, "High": 1, "Medium": 2, "Low": 3, "Lowest": 4, "None": 5}

TYPE_ORDER = ["Bug", "Story", "New Feature", "Improvement", "Task", "Sub-task"]

CATEGORY_ORDER = ["Feature", "Bug", "Infra", "Task"]

# Heuristic mapping from Jira issue types to LLM categories
HEURISTIC_TYPE_MAP = {
    "Bug": "Bug",
    "Story": "Feature",
    "New Feature": "Feature",
    "Improvement": "Feature",
    "Epic": "Feature",
    "Task": "Task",
    "Sub-task": "Task",
}


def apply_llm_classifications(
    issues: list[dict], classifications: dict[str, dict]
) -> list[dict]:
    """Enrich issues with LLM category and description, with heuristic fallback."""
    for issue in issues:
        key = issue["key"]
        if key in classifications:
            cls = classifications[key]
            issue["llm_category"] = cls.get("category", _heuristic_category(issue))
            issue["llm_description"] = cls.get("description", issue["summary"])
            issue["llm_detail"] = cls.get("detail", "")
        else:
            issue["llm_category"] = _heuristic_category(issue)
            issue["llm_description"] = issue["summary"]
            issue["llm_detail"] = ""
    return issues


def apply_heuristic_classifications(issues: list[dict]) -> list[dict]:
    """Apply heuristic-only classifications (no LLM)."""
    for issue in issues:
        issue["llm_category"] = _heuristic_category(issue)
        issue["llm_description"] = issue["summary"]
        issue["llm_detail"] = ""
    return issues


def _heuristic_category(issue: dict) -> str:
    """Map a Jira issue type to a category using heuristics."""
    issue_type = issue.get("type", "Task")
    # Check labels/components for infra signals
    labels = [l.lower() for l in issue.get("labels", [])]
    components = [c.lower() for c in issue.get("components", [])]
    infra_signals = {"infra", "infrastructure", "devops", "ci/cd", "ci", "cd", "build", "deploy", "pipeline"}
    if infra_signals & (set(labels) | set(components)):
        return "Infra"
    return HEURISTIC_TYPE_MAP.get(issue_type, "Task")


def group_by_category(issues: list[dict]) -> dict[str, list[dict]]:
    """Group issues by LLM category, sorted by priority within each group."""
    groups: dict[str, list[dict]] = {}
    for issue in issues:
        category = issue.get("llm_category", "Task")
        groups.setdefault(category, []).append(issue)

    for group in groups.values():
        group.sort(key=lambda i: (PRIORITY_ORDER.get(i["priority"], 99), i["key"]))

    # Sort groups by defined category order
    return dict(
        sorted(
            groups.items(),
            key=lambda item: (
                CATEGORY_ORDER.index(item[0]) if item[0] in CATEGORY_ORDER else 99,
                item[0],
            ),
        )
    )


def _natural_sort_key(s: str):
    """Sort key that handles embedded numbers naturally (Sprint 2 before Sprint 10)."""
    return [
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", s)
    ]


def group_by_sprint(issues: list[dict]) -> dict[str, list[dict]]:
    """Group issues by sprint name (last sprint), with natural sort order."""
    groups: dict[str, list[dict]] = {}
    for issue in issues:
        sprints = issue.get("sprints", [])
        sprint_name = sprints[-1] if sprints else "No Sprint"
        groups.setdefault(sprint_name, []).append(issue)

    for group in groups.values():
        group.sort(key=lambda i: (PRIORITY_ORDER.get(i["priority"], 99), i["key"]))

    return dict(sorted(groups.items(), key=lambda item: _natural_sort_key(item[0])))


def compute_overview_metrics(categorized: dict[str, list[dict]]) -> list[dict]:
    """Compute counts per category for the metrics table."""
    metrics = []
    total = 0
    for category in CATEGORY_ORDER:
        count = len(categorized.get(category, []))
        if count > 0:
            metrics.append({"category": category, "count": count})
            total += count
    metrics.append({"category": "Total", "count": total})
    return metrics


def format_issues(
    issues: list[dict],
    start_date: str | None,
    end_date: str | None,
    sprint_names: list[str] | None = None,
) -> dict:
    """Group issues by type/category/sprint and compute metrics.

    Returns a dict with: start_date, end_date, sprint_names, total_count,
    groups (legacy), categorized, sprint_groups, metrics.
    """
    # Legacy groups by Jira type
    groups: dict[str, list[dict]] = {}
    for issue in issues:
        issue_type = issue["type"]
        groups.setdefault(issue_type, []).append(issue)

    for group in groups.values():
        group.sort(key=lambda i: (PRIORITY_ORDER.get(i["priority"], 99), i["key"]))

    sorted_groups = dict(
        sorted(
            groups.items(),
            key=lambda item: (
                TYPE_ORDER.index(item[0]) if item[0] in TYPE_ORDER else 99,
                item[0],
            ),
        )
    )

    # New groupings
    categorized = group_by_category(issues)
    sprint_groups = group_by_sprint(issues)
    metrics = compute_overview_metrics(categorized)

    return {
        "start_date": start_date,
        "end_date": end_date,
        "sprint_names": sprint_names,
        "total_count": len(issues),
        "groups": sorted_groups,
        "categorized": categorized,
        "sprint_groups": sprint_groups,
        "metrics": metrics,
    }

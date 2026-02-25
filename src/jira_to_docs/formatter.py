PRIORITY_ORDER = {"Highest": 0, "High": 1, "Medium": 2, "Low": 3, "Lowest": 4, "None": 5}

TYPE_ORDER = ["Bug", "Story", "New Feature", "Improvement", "Task", "Sub-task"]


def format_issues(
    issues: list[dict], start_date: str, end_date: str
) -> dict:
    """Group issues by type and sort within groups by priority then key."""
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

    return {
        "start_date": start_date,
        "end_date": end_date,
        "total_count": len(issues),
        "groups": sorted_groups,
    }

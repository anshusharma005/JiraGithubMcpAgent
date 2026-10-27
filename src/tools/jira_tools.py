import os
from dotenv import load_dotenv
from jira import JIRA, JIRAError
from langchain_core.tools import tool

load_dotenv(override=True)


def _get_jira_client() -> JIRA:
    base_url = os.getenv("JIRA_BASE_URL", "").rstrip("/")
    email = os.getenv("JIRA_EMAIL", "").strip()
    api_token = os.getenv("JIRA_API_TOKEN", "").strip()

    if not base_url or not email or not api_token:
        raise ValueError("JIRA_BASE_URL, JIRA_EMAIL and JIRA_API_TOKEN must be set in .env")

    return JIRA(server=base_url, basic_auth=(email, api_token))


@tool
def create_ticket(
    project_key: str,
    summary: str,
    description: str = "",
    issue_type: str = "Story",
    priority: str = "Medium",
    assignee_account_id: str = "",
    sprint_id: int = 0,
) -> dict:
    """
    Create a new Jira issue.
    Args:
        project_key: Jira project key (e.g. TTN, SCRUM)
        summary: Title of the ticket
        description: Detailed description (optional)
        issue_type: Issue type - Story, Bug, Task (defaults to Story)
        priority: Priority - Highest, High, Medium, Low, Lowest (defaults to Medium)
        assignee_account_id: Jira account ID of the assignee (optional)
        sprint_id: Numeric ID of the sprint to add the ticket to (optional)
    """
    try:
        client = _get_jira_client()

        fields = {
            "project": {"key": project_key.strip().upper()},
            "summary": summary,
            "description": description,
            "issuetype": {"name": issue_type},
            "priority": {"name": priority},
        }

        if assignee_account_id:
            fields["assignee"] = {"accountId": assignee_account_id}

        if sprint_id:
            fields["customfield_10020"] = sprint_id

        issue = client.create_issue(fields=fields)
    except JIRAError as e:
        return {"success": False, "error": f"Jira error {e.status_code}: {e.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {
        "success": True,
        "key": issue.key,
        "summary": summary,
        "url": issue.permalink(),
    }


@tool
def get_ticket(ticket_id: str) -> dict:
    """Fetch a Jira issue by key (e.g. SCRUM-1). Returns summary, status, assignee, description and URL."""
    ticket_id = ticket_id.strip().upper()
    if not ticket_id:
        return {"success": False, "error": "Ticket ID cannot be empty"}

    try:
        client = _get_jira_client()
        issue = client.issue(ticket_id)
    except JIRAError as e:
        if e.status_code == 404:
            return {"success": False, "error": f"Issue '{ticket_id}' not found"}
        return {"success": False, "error": f"Jira error {e.status_code}: {e.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

    assignee = issue.fields.assignee
    priority = issue.fields.priority

    return {
        "success": True,
        "data": {
            "key": issue.key,
            "status": issue.fields.status.name,
            "summary": issue.fields.summary,
            "issue_type": issue.fields.issuetype.name,
            "assignee": assignee.displayName if assignee else None,
            "priority": priority.name if priority else None,
            "description": issue.fields.description,
            "url": issue.permalink(),
        },
    }


@tool
def search_tickets(jql: str, max_results: int = 10) -> dict:
    """Search Jira issues using JQL (Jira Query Language). E.g. 'project = SCRUM AND status = Open'"""
    try:
        client = _get_jira_client()
        issues = client.search_issues(jql, maxResults=max_results)
    except JIRAError as e:
        return {"success": False, "error": f"Jira error {e.status_code}: {e.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {
        "success": True,
        "total": len(issues),
        "issues": [
            {
                "key": i.key,
                "summary": i.fields.summary,
                "status": i.fields.status.name,
                "assignee": i.fields.assignee.displayName if i.fields.assignee else None,
            }
            for i in issues
        ],
    }


@tool
def update_ticket(ticket_id: str, summary: str = None, description: str = None) -> dict:
    """Update the summary or description of a Jira issue by key."""
    ticket_id = ticket_id.strip().upper()
    fields = {}
    if summary:
        fields["summary"] = summary
    if description:
        fields["description"] = description
    if not fields:
        return {"success": False, "error": "Provide at least summary or description to update"}

    try:
        client = _get_jira_client()
        issue = client.issue(ticket_id)
        issue.update(fields=fields)
    except JIRAError as e:
        return {"success": False, "error": f"Jira error {e.status_code}: {e.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {"success": True, "message": f"Ticket {ticket_id} updated successfully"}


@tool
def add_comment(ticket_id: str, comment: str) -> dict:
    """Add a comment to a Jira issue by key."""
    ticket_id = ticket_id.strip().upper()
    if not ticket_id:
        return {"success": False, "error": "Ticket ID cannot be empty"}
    if not comment:
        return {"success": False, "error": "Comment cannot be empty"}

    try:
        client = _get_jira_client()
        client.add_comment(ticket_id, comment)
    except JIRAError as e:
        return {"success": False, "error": f"Jira error {e.status_code}: {e.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {"success": True, "message": f"Comment added to ticket {ticket_id}"}


def get_jira_tools() -> list:
    return [get_ticket, search_tickets, update_ticket, create_ticket, add_comment]

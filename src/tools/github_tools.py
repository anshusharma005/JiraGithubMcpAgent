import os
from dotenv import load_dotenv
from git import Repo, InvalidGitRepositoryError, GitCommandError
from github import Github, GithubException
from langchain_core.tools import tool

load_dotenv(override=True)


def _get_repo_info() -> tuple[Repo, str, str]:
    """Returns (local git repo, owner, repo_name) from the current working directory."""
    try:
        repo = Repo(search_parent_directories=True)
    except InvalidGitRepositoryError:
        raise ValueError("Not inside a git repository.")

    remote_url = repo.remotes.origin.url

    # Handle both SSH and HTTPS formats:
    # git@github.com:owner/repo.git
    # https://github.com/owner/repo.git
    if remote_url.startswith("git@"):
        path = remote_url.split(":")[1]
    else:
        path = remote_url.split("github.com/")[1]

    path = path.removesuffix(".git")
    owner, repo_name = path.split("/")

    return repo, owner, repo_name


def _get_github_client() -> Github:
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        raise ValueError("GITHUB_TOKEN must be set in .env")
    return Github(token)


@tool
def create_pull_request(
    title: str,
    body: str = "",
    base_branch: str = "",
) -> dict:
    """
    Create a GitHub pull request from the current local branch.
    Detects the current branch and repo automatically.
    Args:
        title: PR title
        body: PR description (optional)
        base_branch: branch to merge into (defaults to main or master)
    """
    try:
        repo, owner, repo_name = _get_repo_info()
    except Exception as e:
        return {"success": False, "error": str(e)}

    current_branch = repo.active_branch.name

    try:
        gh = _get_github_client()
        gh_repo = gh.get_repo(f"{owner}/{repo_name}")

        resolved_base = (
            base_branch.strip()
            or os.getenv("GITHUB_DEFAULT_BASE_BRANCH", "").strip()
            or gh_repo.default_branch
        )

        if current_branch == resolved_base:
            return {
                "success": False,
                "error": f"Current branch '{current_branch}' is the same as base branch '{resolved_base}'. Switch to a feature branch first.",
            }

        pr = gh_repo.create_pull(
            title=title,
            body=body,
            head=current_branch,
            base=resolved_base,
        )
    except GithubException as e:
        return {"success": False, "error": f"GitHub error {e.status}: {e.data}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {
        "success": True,
        "pr_number": pr.number,
        "title": pr.title,
        "url": pr.html_url,
        "head": current_branch,
        "base": resolved_base,
    }


@tool
def update_pull_request(pr_number: int, title: str = "", body: str = "") -> dict:
    """Update the title or body/description of an existing GitHub pull request."""
    try:
        _, owner, repo_name = _get_repo_info()
        gh = _get_github_client()
        pr = gh.get_repo(f"{owner}/{repo_name}").get_pull(pr_number)

        kwargs = {}
        if title:
            kwargs["title"] = title
        if body:
            kwargs["body"] = body
        if not kwargs:
            return {"success": False, "error": "Provide at least title or body to update"}

        pr.edit(**kwargs)
        return {"success": True, "pr_number": pr_number, "url": pr.html_url}
    except GithubException as e:
        return {"success": False, "error": f"GitHub error {e.status}: {e.data}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def get_current_branch() -> dict:
    """Returns the current git branch name and the GitHub repo it belongs to."""
    try:
        repo, owner, repo_name = _get_repo_info()
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {
        "success": True,
        "branch": repo.active_branch.name,
        "repo": f"{owner}/{repo_name}",
    }


@tool
def create_branch(repo_path: str, branch_name: str) -> dict:
    """Create and switch to a new git branch in the given repo path."""
    try:
        repo = Repo(repo_path)
        new_branch = repo.create_head(branch_name)
        new_branch.checkout()
        return {"success": True, "branch": branch_name, "repo": repo_path}
    except InvalidGitRepositoryError:
        return {"success": False, "error": f"Not a git repo: {repo_path}"}
    except GitCommandError as e:
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def commit_changes(repo_path: str, message: str) -> dict:
    """Stage all changed files and create a git commit in the given repo path."""
    try:
        repo = Repo(repo_path)
        repo.git.add(".")
        if not repo.index.diff("HEAD") and not repo.untracked_files:
            return {"success": False, "error": "No changes to commit."}
        repo.index.commit(message)
        return {
            "success": True,
            "message": message,
            "branch": repo.active_branch.name,
        }
    except InvalidGitRepositoryError:
        return {"success": False, "error": f"Not a git repo: {repo_path}"}
    except GitCommandError as e:
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def push_branch(repo_path: str) -> dict:
    """Push the current branch of the given repo to remote origin."""
    try:
        repo = Repo(repo_path)
        branch = repo.active_branch.name
        repo.remotes.origin.push(refspec=f"{branch}:{branch}")
        return {"success": True, "pushed_branch": branch}
    except InvalidGitRepositoryError:
        return {"success": False, "error": f"Not a git repo: {repo_path}"}
    except GitCommandError as e:
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": str(e)}

@tool
def get_pull_request(pr_number: int, repo_path: str = "") -> dict:
    """
    Read a GitHub pull request by number. Returns PR details, changed files, and the code diff.
    Args:
        pr_number: The PR number (e.g. 1 for PR #1)
        repo_path: Local repo path to detect owner/repo (optional, uses cwd if not provided)
    """
    try:
        if repo_path:
            repo_local = Repo(repo_path)
            remote_url = repo_local.remotes.origin.url
            if remote_url.startswith("git@"):
                path = remote_url.split(":")[1]
            else:
                path = remote_url.split("github.com/")[1]
            path = path.removesuffix(".git")
            owner, repo_name = path.split("/")
        else:
            _, owner, repo_name = _get_repo_info()

        gh = _get_github_client()
        gh_repo = gh.get_repo(f"{owner}/{repo_name}")
        pr = gh_repo.get_pull(pr_number)

        files = []
        for f in pr.get_files():
            files.append({
                "filename": f.filename,
                "status": f.status,        # added, removed, modified
                "additions": f.additions,
                "deletions": f.deletions,
                "patch": f.patch or "",    # actual code diff
            })

        return {
            "success": True,
            "pr_number": pr.number,
            "title": pr.title,
            "body": pr.body,
            "state": pr.state,
            "author": pr.user.login,
            "head_branch": pr.head.ref,
            "base_branch": pr.base.ref,
            "changed_files": files,
        }
    except GithubException as e:
        return {"success": False, "error": f"GitHub error {e.status}: {e.data}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_github_tools() -> list:
    return [create_pull_request, get_current_branch, create_branch, commit_changes, push_branch, get_pull_request, update_pull_request]

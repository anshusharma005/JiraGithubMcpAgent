from pathlib import Path
from langchain_core.tools import tool

_SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules", ".idea", ".vscode"}
_CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".jsx",
    ".java", ".kt", ".go", ".rs", ".cs",
    ".html", ".css", ".json", ".yaml", ".yml", ".md", ".txt",
}


@tool
def read_file(path: str) -> dict:
    """Read the contents of a file at the given absolute path."""
    try:
        content = Path(path).read_text(encoding="utf-8")
        return {"success": True, "path": path, "content": content}
    except FileNotFoundError:
        return {"success": False, "error": f"File not found: {path}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def write_file(path: str, content: str) -> dict:
    """Write content to a file at the given absolute path. Creates the file and parent directories if they don't exist."""
    try:
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {"success": True, "message": f"Written to {path}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def list_directory(path: str) -> dict:
    """List all files and folders at the given absolute path. Skips hidden/build directories."""
    try:
        entries = [
            {"name": e.name, "type": "dir" if e.is_dir() else "file"}
            for e in sorted(Path(path).iterdir())
            if e.name not in _SKIP_DIRS
        ]
        return {"success": True, "path": path, "entries": entries}
    except FileNotFoundError:
        return {"success": False, "error": f"Directory not found: {path}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def search_code(pattern: str, path: str) -> dict:
    """Search for a text pattern across all code files in a directory. Returns matching file paths and line numbers."""
    results = []
    try:
        for file_path in Path(path).rglob("*"):
            if any(part in _SKIP_DIRS for part in file_path.parts):
                continue
            if file_path.is_file() and file_path.suffix in _CODE_EXTENSIONS:
                try:
                    lines = file_path.read_text(encoding="utf-8").splitlines()
                    for i, line in enumerate(lines, 1):
                        if pattern.lower() in line.lower():
                            results.append({
                                "file": str(file_path),
                                "line": i,
                                "content": line.strip(),
                            })
                except Exception:
                    continue
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {"success": True, "pattern": pattern, "matches": results[:50]}


def get_code_tools() -> list:
    return [read_file, write_file, list_directory, search_code]

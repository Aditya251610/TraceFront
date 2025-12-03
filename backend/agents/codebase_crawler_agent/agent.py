import os
from typing import List, Optional
from pydantic import BaseModel
from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool


# ============================================================
#                     SCHEMAS (LOCAL USE ONLY)
# ============================================================

class CodebaseCrawlerInput(BaseModel):
    root_path: str


class CodebaseFile(BaseModel):
    path: str
    content: str
    language: Optional[str] = None
    file_type: Optional[str] = "unknown"


class CodebaseSnapshot(BaseModel):
    files: List[CodebaseFile]


# ============================================================
#              FILTERS (SKIP HEAVY FOLDERS)
# ============================================================

SKIP_FOLDERS = {
    "node_modules", "venv", ".venv", ".git",
    "__pycache__", ".idea", ".vscode",
    "dist", "build", "migrations",
}

SKIP_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif",
    ".svg", ".ico",
    ".pdf", ".zip", ".tar", ".gz",
    ".exe", ".dll",
    ".mp4", ".mp3",
}


# ============================================================
#                 TOOL IMPLEMENTATIONS
# ============================================================

def list_project_files(root_path: str) -> List[str]:
    """Recursively lists all code files while filtering out heavy folders."""
    paths = []

    for root, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_FOLDERS]

        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in SKIP_EXTENSIONS:
                continue

            full = os.path.join(root, f)
            paths.append(full)

    return paths


def read_file(path: str) -> str:
    """Safely return file content; skip unreadable files."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except:
        return ""


def infer_language(content: str) -> str:
    """Infer language ONLY from content."""
    c = content.strip()

    if "def " in c or "import " in c:
        return "Python"
    if "module.exports" in c or "require(" in c:
        return "JavaScript"
    if "interface " in c or "export type" in c:
        return "TypeScript"
    if "package " in c or "func " in c:
        return "Go"
    if "public class" in c or "void main" in c:
        return "Java"
    if c.startswith("{") and c.endswith("}"):
        return "JSON"
    if ":" in c and "{" not in c:
        return "YAML"

    return "Unknown"


def classify_file_type(path: str, content: str) -> str:
    """Simple heuristic classification."""
    name = os.path.basename(path).lower()

    if "controller" in name:
        return "controller"
    if "service" in name:
        return "service"
    if "middleware" in name:
        return "middleware"
    if "db" in name or "repo" in name:
        return "db"
    if "client" in name:
        return "client"

    return "unknown"


# ============================================================
#                     WRAPPED TOOLS
# ============================================================

list_project_files_tool = FunctionTool(list_project_files)
read_file_tool = FunctionTool(read_file)
infer_lang_tool = FunctionTool(infer_language)
classify_type_tool = FunctionTool(classify_file_type)


# ============================================================
#                      FINAL AGENT
# ============================================================

codebase_crawler_agent = Agent(
    model="gemini-2.5-flash",
    name="codebase_crawler_agent",
    description="Scans a directory recursively and returns file metadata.",
    tools=[
        list_project_files_tool,
        read_file_tool,
        infer_lang_tool,
        classify_type_tool,
    ],
    instruction="""
You are the Codebase Crawler Agent.

INPUT FORMAT:
{
  "root_path": "<absolute_path>"
}

Your steps:
1. Call list_project_files(root_path)
2. For each file path:
    - content = read_file(path)
    - language = infer_language(content)
    - file_type = classify_file_type(path, content)
3. Return JSON EXACTLY IN THIS FORMAT:

{
  "codebase_structure_output": {
    "files": [
       {
         "path": "...",
         "content": "...",
         "language": "...",
         "file_type": "..."
       }
    ]
  }
}

Do NOT speak. Do NOT explain. Only return pure JSON formatted output with the codebase_structure_output wrapper.
""",
)

root_agent = codebase_crawler_agent

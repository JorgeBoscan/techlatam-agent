"""AGENTS.md CI checks: SDKs and network code only where allowed; TechLatam names only in its adapter."""

import ast
from pathlib import Path

PKG = Path(__file__).parents[1] / "src" / "techlatam_agent"

# Top-level import -> the only package paths (relative to PKG) allowed to import it.
ALLOWED = {
    "anthropic": ("model/anthropic",),
    "openai": ("model/openai",),
    "httpx2": ("model/", "mcpclient.py"),
    "httpx": (),
    "mcp": ("mcpclient.py", "servers/techlatam"),
    "requests": (),
    "urllib3": (),
    "aiohttp": (),
    "socket": (),
}
FORBIDDEN_MODULES = ("urllib.request", "http.client")
TECHLATAM_NAMES = ("set_profile", "get_profile", "list_new_jobs", "get_job", "update_job_status")


def modules() -> list[tuple[str, ast.Module, str]]:
    return [
        (p.relative_to(PKG).as_posix(), ast.parse(p.read_text("utf-8")), p.read_text("utf-8"))
        for p in PKG.rglob("*.py")
    ]


def imports(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_sdks_and_network_libraries_stay_in_their_modules() -> None:
    problems = []
    for rel, tree, _ in modules():
        for name in imports(tree):
            top = name.split(".")[0]
            if name in FORBIDDEN_MODULES or name.startswith(FORBIDDEN_MODULES):
                problems.append(f"{rel} imports {name}")
            elif top in ALLOWED and not rel.startswith(ALLOWED[top]):
                problems.append(f"{rel} imports {top}")
    assert not problems


def test_techlatam_tool_names_only_in_the_adapter() -> None:
    problems = [
        f"{rel} names {n}"
        for rel, _, text in modules()
        if not rel.startswith("servers/techlatam")
        for n in TECHLATAM_NAMES
        if f'"{n}"' in text or f"'{n}'" in text
    ]
    assert not problems


def test_the_check_itself_catches_a_violation() -> None:
    tree = ast.parse("import anthropic\nfrom urllib.request import urlopen\n")
    assert imports(tree) == {"anthropic", "urllib.request"}

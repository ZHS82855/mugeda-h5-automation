"""Structural and portability checks for the public skill distribution."""

from __future__ import annotations

from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DIRECTORIES = ("assets", "examples", "references", "scripts", "tests")
PUBLIC_ROOT_FILES = ("SKILL.md", "README.md", "LICENSE", ".gitignore")
REQUIRED_FILES = (
    "SKILL.md",
    "README.md",
    "references/project-workflow.md",
    "references/project-manifest.md",
    "references/asset-pipeline.md",
    "references/editor-operations.md",
    "references/troubleshooting.md",
    "references/mugeda-api.md",
    "references/asset-recipes.md",
    "references/editor-selectors.md",
)
GENERIC_CORE_FILES = (
    "SKILL.md",
    "assets/stage-script-template.js",
    "assets/interaction-recipes.js",
)
FORBIDDEN_CASE_TERMS = ("粉车", "蓝车", "警示文字", "A_STOP", "B_STOP")
TEXT_SUFFIXES = {".cjs", ".js", ".json", ".md", ".py", ".svg", ".txt"}
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
CREDENTIAL_PATTERNS = {
    "quoted credential assignment": re.compile(
        r"(?i)[\"']?\b(?:access[_-]?token|auth[_-]?token|api[_-]?key|secret|password|cookie|token)"
        r"\b[\"']?\s*[:=]\s*(['\"])[^'\"\r\n]+\1"
    ),
    "environment credential assignment": re.compile(
        r"(?im)^\s*(?:export\s+)?[A-Z0-9_]*"
        r"(?:TOKEN|SECRET|PASSWORD|API_KEY|COOKIE)[A-Z0-9_]*\s*=\s*\S+"
    ),
}
PROFILE_PATH = re.compile(
    r"(?i)(?:[a-z]:[\\/]users[\\/][^\\/\r\n]+[\\/][^\r\n]*"
    r"(?:user data[\\/]profile|\.doubao|\.codex)|"
    r"(?:user data[\\/]profile\s*\d+|\.doubao[\\/]agent_mode))"
)


def public_files():
    """Yield distributable text files, excluding internal design records."""
    for name in PUBLIC_ROOT_FILES:
        path = ROOT / name
        if path.is_file():
            yield path
    for directory in PUBLIC_DIRECTORIES:
        base = ROOT / directory
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if path.suffix.lower() in TEXT_SUFFIXES:
                yield path


def markdown_files():
    """Yield repository Markdown except hidden state and generated output."""
    excluded = {".git", ".worktrees", ".superpowers", "__pycache__", "build", "node_modules"}
    for path in ROOT.rglob("*.md"):
        if path.is_file() and not excluded.intersection(path.relative_to(ROOT).parts):
            yield path


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", text, re.DOTALL)
    if match is None:
        raise AssertionError("SKILL.md must start with YAML frontmatter")
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if not line or line[0].isspace() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        fields[key.strip()] = value
    return fields


class SkillStructureTests(unittest.TestCase):
    def test_required_progressive_workflow_files_exist(self):
        """Missing mode references or README must break the distribution contract."""
        missing = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
        self.assertEqual([], missing, "missing required public files")

    def test_frontmatter_supports_skill_discovery(self):
        """Wrong identity or a non-Use-when description must break discovery metadata."""
        fields = parse_frontmatter(read_text(ROOT / "SKILL.md"))
        self.assertEqual("mugeda-h5-automation", fields.get("name"))
        self.assertTrue(
            fields.get("description", "").startswith("Use when"),
            "description must begin with 'Use when'",
        )

    def test_all_relative_markdown_links_resolve(self):
        """Renaming or omitting a linked local resource must break navigation."""
        broken = []
        for path in markdown_files():
            for match in MARKDOWN_LINK.finditer(read_text(path)):
                raw = match.group(1).strip()
                if raw.startswith("<") and ">" in raw:
                    destination = raw[1:raw.index(">")]
                else:
                    destination = raw.split(maxsplit=1)[0] if raw else ""
                parsed = urlsplit(destination)
                if (not destination or destination.startswith("#")
                        or parsed.scheme or destination.startswith("//")):
                    continue
                local_path = unquote(parsed.path)
                if not local_path:
                    continue
                target = (path.parent / local_path).resolve()
                if not target.exists():
                    broken.append(f"{path.relative_to(ROOT)} -> {destination}")
        self.assertEqual([], broken, "unresolved relative Markdown links")

    def test_generic_core_has_no_fixed_case_vocabulary(self):
        """Case-specific vocabulary in generic entrypoints must break reuse checks."""
        offenders = []
        for name in GENERIC_CORE_FILES:
            text = read_text(ROOT / name)
            found = [term for term in FORBIDDEN_CASE_TERMS if term in text]
            if found:
                offenders.append(f"{name}: {', '.join(found)}")
        self.assertEqual([], offenders, "generic files contain fixed-case terms")

    def test_public_text_has_no_profile_paths_or_token_assignments(self):
        """Local profile paths and credential-like assignments must break publication."""
        offenders = []
        home_variants = {
            str(Path.home()).casefold(),
            str(Path.home()).replace("\\", "/").casefold(),
        }
        for path in public_files():
            text = read_text(path)
            relative = path.relative_to(ROOT)
            reasons = []
            if any(home and home in text.casefold() for home in home_variants):
                reasons.append("current local home path")
            if PROFILE_PATH.search(text):
                reasons.append("local profile path")
            for label, pattern in CREDENTIAL_PATTERNS.items():
                if pattern.search(text):
                    reasons.append(label)
            if reasons:
                # Deliberately report only the file and rule, never matched content.
                offenders.append(f"{relative}: {', '.join(reasons)}")
        self.assertEqual([], offenders, "public text failed portability/secret checks")


if __name__ == "__main__":
    unittest.main()

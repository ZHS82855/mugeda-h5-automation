"""Structural and portability checks for the public skill distribution."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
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
    "scripts/make_h5.py",
)
FORBIDDEN_CASE_TERMS = ("粉车", "蓝车", "双车相遇", "警示文字", "请注意安全驾驶", "A_STOP", "B_STOP")
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
MARKDOWN_REFERENCE = re.compile(r"!?\[([^\]\r\n]+)\]\[([^\]\r\n]*)\]")
MARKDOWN_REFERENCE_DEFINITION = re.compile(
    r"(?im)^[ ]{0,3}\[([^\]\r\n]+)\]:[ \t]*(<[^>\r\n]+>|\S+)(?:[ \t]+.*)?$"
)
CREDENTIAL_NAME = (
    r"(?:\b(?:access[_-]?token|auth[_-]?token|api[_-]?key|secret|password|cookie|token)\b|"
    r"\b[A-Za-z_$][A-Za-z0-9_$]*(?:token|secret|password|api[_-]?key|cookie)\b)"
)
CREDENTIAL_PATTERNS = {
    "quoted credential assignment": re.compile(
        r"(?i)[\"']?" + CREDENTIAL_NAME
        + r"[\"']?\s*[:=]\s*(?P<quote>['\"])(?P<value>[^'\"\r\n]+)(?P=quote)"
    ),
    "environment credential assignment": re.compile(
        r"(?im)^\s*(?:export\s+)?[A-Z0-9_]*"
        r"(?:TOKEN|SECRET|PASSWORD|API_KEY|COOKIE)[A-Z0-9_]*\s*="
        r"(?P<value>[^\r\n]*)"
    ),
    "URL credential parameter": re.compile(
        r"(?i)[?&]" + CREDENTIAL_NAME + r"=(?P<value>[^&#\s]+)"
    ),
}
WINDOWS_USER_PATH = re.compile(
    r"(?i)\b[a-z]:[\\/]+users[\\/]+[^\\/\r\n]+[\\/]+"
)
PROFILE_PATH = re.compile(
    r"(?i)(?:user data[\\/]profile\s*\d+|\.doubao[\\/]agent_mode)"
)
PLACEHOLDER_VALUE = re.compile(
    r"(?i)(?:<[^<>\r\n]+>|\{\{[^{}\r\n]+\}\}|\$\{[^}\r\n]+\}|"
    r"your[_-][a-z0-9_-]+|your[a-z0-9_-]+|replace[_-]?me|redacted|"
    r"change[_-]?me|placeholder|\.\.\.)"
)


def public_files():
    """Yield every tracked UTF-8 text file, including docs and hidden CI config."""
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    for name in tracked.decode("utf-8").split("\0"):
        if not name:
            continue
        path = ROOT / name
        if not path.is_file():
            continue
        data = path.read_bytes()
        if b"\x00" in data:
            continue
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            continue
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


def normalize_reference_label(label: str) -> str:
    """Apply CommonMark's basic case folding and internal whitespace folding."""
    return " ".join(label.split()).casefold()


def markdown_destination(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("<") and ">" in raw:
        return raw[1:raw.index(">")]
    return raw.split(maxsplit=1)[0] if raw else ""


def markdown_destinations(text: str):
    """Yield inline destinations and resolved full/collapsed reference uses."""
    for match in MARKDOWN_LINK.finditer(text):
        yield match.group(1)
    definitions = {}
    for match in MARKDOWN_REFERENCE_DEFINITION.finditer(text):
        label = normalize_reference_label(match.group(1))
        definitions.setdefault(label, match.group(2))
    for match in MARKDOWN_REFERENCE.finditer(text):
        label = normalize_reference_label(match.group(2) or match.group(1))
        if label in definitions:
            yield definitions[label]


def obvious_placeholder(value: str) -> bool:
    """Recognize documentation placeholders without treating test values as safe."""
    value = value.strip().strip("`'\"")
    return PLACEHOLDER_VALUE.fullmatch(value) is not None


def credential_reasons(text: str) -> list[str]:
    """Return only rule names; matched credential values never leave this helper."""
    reasons = []
    for label, pattern in CREDENTIAL_PATTERNS.items():
        for match in pattern.finditer(text):
            value = match.group("value")
            if label == "environment credential assignment":
                # In shell-like assignments, # starts a comment only after whitespace.
                value = re.sub(r"[ \t]+#.*$", "", value, count=1).strip()
                if not value:
                    continue
            if not obvious_placeholder(value):
                reasons.append(label)
                break
    return reasons


class SkillStructureTests(unittest.TestCase):
    def check_public_text(self, text: str):
        """Run the publication check against one synthetic public file."""
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            path = Path(directory) / "synthetic.md"
            path.write_text(text, encoding="utf-8")
            with mock.patch(f"{__name__}.public_files", return_value=[path]):
                case = SkillStructureTests("test_public_text_has_no_profile_paths_or_token_assignments")
                case.test_public_text_has_no_profile_paths_or_token_assignments()

    def assert_public_text_rejected(self, text: str, sensitive_value: str):
        with self.assertRaises(AssertionError) as caught:
            self.check_public_text(text)
        if sensitive_value in str(caught.exception):
            self.fail("publication failure output exposed the matched value")

    def check_markdown_links(self, text: str, existing_names=()):
        """Run link validation in an isolated repository-local document tree."""
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            base = Path(directory)
            for name in existing_names:
                target = base / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("fixture", encoding="utf-8")
            path = base / "document.md"
            path.write_text(text, encoding="utf-8")
            with mock.patch(f"{__name__}.markdown_files", return_value=[path]):
                case = SkillStructureTests("test_all_relative_markdown_links_resolve")
                case.test_all_relative_markdown_links_resolve()

    @staticmethod
    def synthetic_value():
        # Keep synthetic assignments out of this public test file's own scan.
        return "TEST" + "_" + "VALUE"

    def test_compound_credential_assignment_is_rejected_without_exposure(self):
        value = self.synthetic_value()
        text = "".join(("const refresh", "Token", " = \"", value, "\";"))
        self.assert_public_text_rejected(text, value)

    def test_url_query_credential_is_rejected_without_exposure(self):
        value = self.synthetic_value()
        text = "".join(("https://example.invalid/file?access_", "token=", value))
        self.assert_public_text_rejected(text, value)

    def test_environment_hash_suffix_is_part_of_sensitive_value(self):
        """Truncating an environment assignment at # must fail closed."""
        value = self.synthetic_value()
        cases = (
            ("hash-prefixed value", ""),
            ("placeholder-prefixed value", "YOUR_API_KEY"),
        )
        for label, prefix in cases:
            with self.subTest(case=label):
                text = "".join(("API_KEY", "=", prefix, "#", value))
                self.assert_public_text_rejected(text, value)

    def test_ordinary_windows_user_path_is_rejected_without_exposure(self):
        value = chr(92).join(("C:", "Users", "example", "Documents", "project", "file.txt"))
        self.assert_public_text_rejected(value, value)

    def test_obvious_credential_placeholders_are_allowed(self):
        compound = "".join(("const api", "Key", " = \"<your-api-key>\";"))
        url = "https://example.invalid/file?access_token=<your-access-token>"
        environment = "API_KEY=YOUR_API_KEY"
        environment_comment = "API_KEY=YOUR_API_KEY # documentation comment"
        self.check_public_text("\n".join((compound, url, environment, environment_comment)))

    def test_non_credential_urls_and_paths_are_allowed(self):
        value = self.synthetic_value()
        text = "\n".join((
            "https://example.invalid/file?mode=preview&tokenize=true",
            "docs/example.txt",
            "".join(("const tokenizer = \"", value, "\";")),
        ))
        self.check_public_text(text)

    def test_missing_relative_reference_definition_target_is_rejected(self):
        text = "[设计文档][design]\n\n[design]: references/missing.md\n"
        with self.assertRaises(AssertionError):
            self.check_markdown_links(text)

    def test_relative_full_and_collapsed_references_resolve(self):
        text = (
            "[设计文档][ DESIGN \t  DOC ]\n[collapsed][]\n\n"
            "[design doc]: references/existing.md\n"
            "[COLLAPSED]: <references/existing.md>\n"
        )
        self.check_markdown_links(text, ("references/existing.md",))

    def test_normalized_and_collapsed_reference_labels_select_definitions(self):
        cases = (
            "[设计][ DESIGN \t  DOC ]\n\n[design doc]: references/missing.md\n",
            "[collapsed][]\n\n[COLLAPSED]: references/missing.md\n",
        )
        for text in cases:
            with self.subTest(text=text), self.assertRaises(AssertionError):
                self.check_markdown_links(text)

    def test_external_anchor_and_mailto_references_are_ignored(self):
        text = (
            "[web][external] [section][anchor] [mail][email]\n\n"
            "[external]: https://example.invalid/docs\n"
            "[anchor]: #section\n"
            "[email]: mailto:docs@example.invalid\n"
        )
        self.check_markdown_links(text)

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
            for raw in markdown_destinations(read_text(path)):
                destination = markdown_destination(raw)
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

    def test_public_scanner_covers_tracked_docs_and_workflow(self):
        """Omitting docs, hidden CI directories, or YAML must fail closed."""
        scanned = {path.relative_to(ROOT).as_posix() for path in public_files()}
        required = {
            ".github/workflows/test.yml",
            "docs/superpowers/plans/2026-12-10-mugeda-h5-automation.md",
            "docs/superpowers/specs/2026-12-10-mugeda-h5-automation-design.md",
        }
        self.assertEqual([], sorted(required - scanned))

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
            if WINDOWS_USER_PATH.search(text) or PROFILE_PATH.search(text):
                reasons.append("local user/profile path")
            reasons.extend(credential_reasons(text))
            if reasons:
                # Deliberately report only the file and rule, never matched content.
                offenders.append(f"{relative}: {', '.join(reasons)}")
        self.assertEqual([], offenders, "public text failed portability/secret checks")


if __name__ == "__main__":
    unittest.main()

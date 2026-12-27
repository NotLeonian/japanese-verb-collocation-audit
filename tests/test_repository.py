"""Check the Codex package and documentation without invoking an agent."""

import json
import subprocess
import unittest
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
NAME = "japanese-verb-collocation-audit"
PLUGIN_ROOT = ROOT / "plugin"
SKILL = PLUGIN_ROOT / "skills" / NAME
PLUGIN = PLUGIN_ROOT / ".codex-plugin/plugin.json"
MARKETPLACE = ROOT / ".agents/plugins/marketplace.json"
READMES = (ROOT / "README.md", ROOT / "README.ja.md")
MARKDOWN = MarkdownIt("commonmark").enable("table")


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def documents() -> Iterator[Path]:
    files = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
    )
    for name in files.decode("utf-8").split("\0"):
        path = ROOT / name
        if path.suffix.lower() in {".md", ".markdown"} and path.is_file():
            yield path


def local_targets(document: Path) -> Iterator[Path]:
    for token in MARKDOWN.parse(document.read_text(encoding="utf-8")):
        for child in token.children or []:
            if child.type not in {"link_open", "image"}:
                continue
            url = urlsplit(
                str(child.attrGet("href" if child.type == "link_open" else "src"))
            )
            if not url.scheme and not url.netloc and url.path:
                path = unquote(url.path)
                base = ROOT if path.startswith("/") else document.parent
                yield (base / path.lstrip("/")).resolve()


class PluginTests(unittest.TestCase):
    def test_marketplace_resolves_plugin(self) -> None:
        catalog = load_json(MARKETPLACE)
        plugin = load_json(PLUGIN)
        self.assertEqual(catalog["name"], NAME)
        self.assertEqual(
            catalog["interface"]["displayName"], plugin["interface"]["displayName"]
        )
        (entry,) = catalog["plugins"]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["category"], plugin["interface"]["category"])
        self.assertEqual(entry["source"]["source"], "local")
        self.assertTrue(entry["source"]["path"].startswith("./"))
        self.assertEqual((ROOT / entry["source"]["path"]).resolve(), PLUGIN_ROOT)
        self.assertEqual(entry["policy"]["installation"], "AVAILABLE")
        self.assertEqual(entry["policy"]["authentication"], "ON_INSTALL")

    def test_plugin_contains_only_distributable_files(self) -> None:
        # Codex copies the entire local source, including files ignored by Git.
        files = set()
        for path in PLUGIN_ROOT.rglob("*"):
            self.assertFalse(path.is_symlink(), path)
            if not path.is_dir():
                files.add(path)
        self.assertEqual(
            files, {PLUGIN, SKILL / "SKILL.md", SKILL / "agents/openai.yaml"}
        )

    def test_plugin_identity_and_prompt(self) -> None:
        plugin = load_json(PLUGIN)
        self.assertEqual(plugin["name"], NAME)
        self.assertEqual(plugin["repository"], f"https://github.com/NotLeonian/{NAME}")
        self.assertEqual(plugin["license"], "Apache-2.0")
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+$")
        prompts = plugin["interface"]["defaultPrompt"]
        self.assertIsInstance(prompts, list)
        self.assertTrue(prompts)
        for prompt in prompts:
            self.assertIn(f"${NAME}:{NAME}", prompt.split())

    def test_single_skill_discoverable_from_manifest(self) -> None:
        directory = (PLUGIN_ROOT / load_json(PLUGIN)["skills"]).resolve()
        self.assertEqual(directory, PLUGIN_ROOT / "skills")
        self.assertEqual(list(directory.glob("*/SKILL.md")), [SKILL / "SKILL.md"])
        definition = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        prefix, header, body = definition.split("---\n", 2)
        self.assertEqual(prefix, "")
        fields = yaml.safe_load(header)
        self.assertEqual(fields["name"], SKILL.name)
        description = fields["description"]
        self.assertIn(f"${NAME}", description)
        self.assertLessEqual(len(description), 1024)
        self.assertRegex(fields["metadata"]["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(body.strip())
        self.assertNotIn("[TODO:", definition)

    def test_explicit_invocation_and_independent_installation(self) -> None:
        config = yaml.safe_load(
            (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        )
        self.assertIs(config["policy"]["allow_implicit_invocation"], False)
        self.assertFalse(config.get("dependencies"))
        plugin = load_json(PLUGIN)
        self.assertEqual(
            config["interface"]["display_name"], plugin["interface"]["displayName"]
        )
        self.assertEqual(
            config["interface"]["short_description"],
            plugin["interface"]["shortDescription"],
        )


class DocumentationTests(unittest.TestCase):
    def test_documented_installation_and_invocations(self) -> None:
        for readme in READMES:
            with self.subTest(readme=readme.name):
                tokens = MARKDOWN.parse(readme.read_text(encoding="utf-8"))
                commands = {
                    line
                    for token in tokens
                    if token.type == "fence" and token.info == "console"
                    for line in token.content.splitlines()
                }
                prompts = {
                    token.content.splitlines()[0]
                    for token in tokens
                    if token.type == "fence" and token.info == "text"
                }
                self.assertIn(f"codex plugin add {NAME}@{NAME}", commands)
                self.assertIn(
                    f'cp -R {SKILL.relative_to(ROOT).as_posix()} "$HOME/.agents/skills/"',
                    commands,
                )
                self.assertIn(f"${NAME}:{NAME}", prompts)
                self.assertIn(f"${NAME}", prompts)
                self.assertIn(f"$japanese-nominalization-audit ${NAME}", prompts)

    def test_readmes_link_to_each_other_and_skill(self) -> None:
        for readme, other in (READMES, READMES[::-1]):
            targets = set(local_targets(readme))
            self.assertIn(other, targets)
            self.assertIn(SKILL / "SKILL.md", targets)

    def test_local_links_resolve_inside_repository(self) -> None:
        pages = set(documents())
        self.assertTrue(pages.issuperset((*READMES, SKILL / "SKILL.md")))
        for page in pages:
            for target in local_targets(page):
                with self.subTest(document=page.relative_to(ROOT), target=target):
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.exists())

    def test_ci_commands_are_documented(self) -> None:
        workflow = yaml.safe_load(
            (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        )
        steps = workflow["jobs"]["test"]["steps"]
        commands = [
            step["run"] for step in steps if "run" in step and "\n" not in step["run"]
        ]
        guide = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for command in commands:
            self.assertIn(command, guide.splitlines())
            if command.startswith("python "):
                for readme in READMES:
                    self.assertIn(
                        command, readme.read_text(encoding="utf-8").splitlines()
                    )


if __name__ == "__main__":
    unittest.main()

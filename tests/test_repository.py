"""Check the Codex package and documentation without invoking an agent."""

import json
import os
import subprocess
import unittest
from collections import deque
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, ClassVar
from unittest.mock import patch
from urllib.parse import unquote_to_bytes, urlsplit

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


def links_are_listed(
    path: Path, root: Path, listed: set[Path], directories: set[Path]
) -> bool:
    """Check each symlink and directory traversed during strict resolution."""
    pending = deque(path.relative_to(root).parts)
    current = root
    while pending:
        part = pending.popleft()
        if part == "..":
            if current == root:
                return False
            current = current.parent
            continue

        child = current / part
        if not child.is_symlink():
            # Even a directory immediately followed by ".." must exist in Git.
            if pending and child not in directories:
                return False
            current = child
            continue
        if child not in listed:
            return False
        target = child.readlink()
        if target.is_absolute():
            if not target.is_relative_to(root):
                return False
            current = root
            target = target.relative_to(root)
        # Expand the link before processing the rest of the path, including "..".
        pending.extendleft(reversed(target.parts))
    return True


def repository_paths(root: Path) -> set[Path]:
    """Collect existing files Git can publish and the directories they populate."""
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
    )
    files: set[Path] = set()
    links: dict[Path, Path] = {}
    for raw_name in names.split(b"\0"):
        try:
            name = os.fsdecode(raw_name)
        except UnicodeDecodeError:
            # One unrepresentable index entry must not hide the remaining files.
            continue
        if not name or ".git" in Path(name).parts:
            continue
        path = root / name
        try:
            # Non-strict resolution can collapse a missing directory followed by "..".
            source = path.resolve(strict=True)
            if source != path:
                links[path] = source
            elif path.is_file():
                files.add(path)
        except OSError:
            # Git may list deleted files, broken links, or unusable filenames.
            continue

    # Removing an invalid link can leave its parent empty and invalidate other links.
    while True:
        listed = files | links.keys()
        directories = {
            root / parent
            for path in listed
            for parent in path.relative_to(root).parents
        }
        rejected: set[Path] = set()
        for path, source in links.items():
            try:
                if (
                    source not in files and source not in directories
                ) or not links_are_listed(path, root, listed, directories):
                    rejected.add(path)
            except OSError:
                rejected.add(path)
        if not rejected:
            return listed | directories
        for path in rejected:
            del links[path]


def read_markdown(document: Path, paths: set[Path]) -> str:
    if document not in paths:
        raise ValueError(f"Markdown file outside the Git inventory: {document}")
    source = document.resolve(strict=True)
    if source not in paths:
        raise ValueError(f"Markdown destination outside the Git inventory: {source}")
    return source.read_text(encoding="utf-8")


def local_targets(document: Path, paths: set[Path]) -> Iterator[Path]:
    for token in MARKDOWN.parse(read_markdown(document, paths)):
        for child in token.children or []:
            if child.type not in {"link_open", "image"}:
                continue
            url = urlsplit(
                str(child.attrGet("href" if child.type == "link_open" else "src"))
            )
            if not url.scheme and not url.netloc and url.path:
                try:
                    path = os.fsdecode(unquote_to_bytes(url.path))
                except UnicodeDecodeError as exc:
                    raise AssertionError(
                        f"Cannot decode local link {url.path!r} in {document}"
                    ) from exc
                base = ROOT if path.startswith("/") else document.parent
                # Keep the linked name so ignored symlinks cannot pass as tracked files.
                target = Path(os.path.normpath(base / path.lstrip("/")))
                if path.endswith("/") and (target not in paths or not target.is_dir()):
                    raise AssertionError(
                        f"Local link {url.path!r} in {document} requires a directory"
                    )
                yield target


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
        # Submission limits are stricter than those in some local Codex versions.
        self.assertLessEqual(len(prompts), 3)
        for prompt in prompts:
            self.assertIsInstance(prompt, str)
            self.assertLessEqual(len(prompt), 128)
            self.assertIn(f"${NAME}:{NAME}", prompt.split())

    def test_single_skill_discoverable_from_manifest(self) -> None:
        directory = (PLUGIN_ROOT / load_json(PLUGIN)["skills"]).resolve()
        self.assertEqual(directory, PLUGIN_ROOT / "skills")
        self.assertEqual(list(directory.glob("*/SKILL.md")), [SKILL / "SKILL.md"])
        definition = read_markdown(SKILL / "SKILL.md", repository_paths(ROOT))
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
    paths: ClassVar[set[Path]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.paths = repository_paths(ROOT)

    def test_documented_installation_and_invocations(self) -> None:
        for readme in READMES:
            with self.subTest(readme=readme.name):
                tokens = MARKDOWN.parse(read_markdown(readme, self.paths))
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
                    f"rsync -a --checksum --delete {SKILL.relative_to(ROOT).as_posix()}/ "
                    f'"$HOME/.agents/skills/{NAME}/"',
                    commands,
                )
                self.assertIn(f"${NAME}:{NAME}", prompts)
                self.assertIn(f"${NAME}", prompts)
                self.assertIn(f"$japanese-nominalization-audit ${NAME}", prompts)

    def test_readmes_link_to_each_other_and_skill(self) -> None:
        for readme, other in (READMES, READMES[::-1]):
            targets = set(local_targets(readme, self.paths))
            self.assertIn(other, targets)
            self.assertIn(SKILL / "SKILL.md", targets)

    def test_repository_paths_exclude_local_files_and_empty_directories(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / ".gitignore").write_text(".venv/\n", encoding="utf-8")
            (root / ".venv").mkdir()
            (root / ".venv/pyvenv.cfg").touch()
            (root / "empty").mkdir()
            (root / "docs/guide").mkdir(parents=True)
            (root / "docs/guide/page.md").touch()

            paths = repository_paths(root)
            for name in (".git", ".git/config", ".venv", ".venv/pyvenv.cfg", "empty"):
                self.assertNotIn(root / name, paths)
            for name in (".", "docs", "docs/guide", "docs/guide/page.md"):
                self.assertIn(root / name, paths)

    def test_non_utf8_git_entry_does_not_abort_inventory(self) -> None:
        files = b"README.md\0" + "日本語.txt".encode("cp932") + b"\0LICENSE\0"

        def windows_decode(value: bytes | str) -> str:
            if isinstance(value, bytes):
                return value.decode("utf-8", errors="surrogatepass")
            return value

        with (
            patch.object(subprocess, "check_output", return_value=files),
            patch.object(os, "fsdecode", windows_decode),
        ):
            paths = repository_paths(ROOT)
        self.assertIn(ROOT / "README.md", paths)
        self.assertIn(ROOT / "LICENSE", paths)

    @unittest.skipUnless(os.name == "posix", "Requires POSIX filename semantics")
    def test_percent_encoded_links_preserve_filename_bytes(self) -> None:
        with TemporaryDirectory() as tmp:
            page = Path(tmp).resolve() / "links.md"
            page.write_text(
                "[one](%93%FA%96%7B.txt) ![two](%94%FA%96%7B.txt)",
                encoding="utf-8",
            )
            targets = list(local_targets(page, {page}))
            self.assertEqual(
                [os.fsencode(target.name) for target in targets],
                [b"\x93\xfa\x96\x7b.txt", b"\x94\xfa\x96\x7b.txt"],
            )

    def test_trailing_slash_requires_a_directory(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            page = root / "links.md"
            (root / "docs").mkdir()
            (root / "docs/guide.md").touch()
            (root / "pic.png").touch()
            paths = {page, root / "docs", root / "docs/guide.md", root / "pic.png"}
            for link in (
                "[guide](docs/guide.md/)",
                "![image](pic.png/)",
                "[x](pic.png%2F)",
            ):
                with self.subTest(link=link):
                    page.write_text(link, encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "directory"):
                        list(local_targets(page, paths))
            page.write_text("[docs](docs/?view=tree#top)", encoding="utf-8")
            self.assertEqual(list(local_targets(page, paths)), [root / "docs"])

    @unittest.skipUnless(os.name == "posix", "Requires POSIX symlink resolution")
    def test_symlink_requires_a_populated_intermediate_directory(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            guide = root / "guide.md"
            guide.touch()
            alias = root / "alias.md"
            alias.symlink_to("docs/../guide.md")
            self.assertNotIn(alias, repository_paths(root))

            (root / "docs").mkdir()
            (root / ".gitignore").write_text("docs/local.txt\n", encoding="utf-8")
            (root / "docs/local.txt").touch()
            self.assertTrue(alias.is_file())
            self.assertNotIn(alias, repository_paths(root))

            (root / "docs/page.md").touch()
            self.assertIn(alias, repository_paths(root))

    def test_markdown_symlinks_stay_within_git_inventory(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
            (root / ".gitignore").write_text(".local/\nhidden-dir\n", encoding="utf-8")
            (root / ".local").mkdir()
            (root / "docs").mkdir()
            (root / "docs/guide.md").touch()
            (root / "excluded").mkdir()
            external = root.parent / "external.md"
            (root / ".local/notes.md").touch()
            external.touch()
            (root / "guide.md").write_text("[link](next.md)", encoding="utf-8")
            try:
                (root / "notes.md").symlink_to(".local/notes.md")
                (root / "outside.md").symlink_to(external)
                (root / "alias.md").symlink_to("guide.md")
                (root / "chain.md").symlink_to("alias.md")
                (root / ".local/hidden").symlink_to("../guide.md")
                (root / "via-ignored.md").symlink_to(".local/hidden")
                (root / "hidden-dir").symlink_to(".", target_is_directory=True)
                (root / "via-dir.md").symlink_to("hidden-dir/guide.md")
                (root / "manual").symlink_to("docs", target_is_directory=True)
                (root / "excluded/only.md").symlink_to(external)
                (root / "unpopulated").symlink_to("excluded", target_is_directory=True)
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Creating symlinks requires Windows privileges")
                raise

            paths = repository_paths(root)
            self.assertIn(root / "manual", paths)
            self.assertNotIn(root / "excluded", paths)
            self.assertNotIn(root / "unpopulated", paths)
            with patch.object(Path, "read_text") as read:
                for name in ("notes.md", "outside.md", "via-ignored.md", "via-dir.md"):
                    self.assertNotIn(root / name, paths)
                    with self.assertRaises(ValueError):
                        list(local_targets(root / name, paths))
                read.assert_not_called()
            for name in ("alias.md", "chain.md"):
                self.assertEqual(
                    list(local_targets(root / name, paths)), [root / "next.md"]
                )

    def test_local_links_resolve_inside_repository(self) -> None:
        pages = {
            path
            for path in self.paths
            if path.suffix.lower() in {".md", ".markdown"} and path.is_file()
        }
        self.assertTrue(pages.issuperset((*READMES, SKILL / "SKILL.md")))
        for page in pages:
            with self.subTest(document=page.relative_to(ROOT)):
                for target in local_targets(page, self.paths):
                    with self.subTest(target=target):
                        self.assertIn(target, self.paths)

    def test_ci_commands_are_documented(self) -> None:
        workflow = yaml.safe_load(
            (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        )
        steps = workflow["jobs"]["test"]["steps"]
        commands = [
            step["run"] for step in steps if "run" in step and "\n" not in step["run"]
        ]
        guide = read_markdown(ROOT / "CONTRIBUTING.md", self.paths)
        for command in commands:
            self.assertIn(command, guide.splitlines())
            if command.startswith("python "):
                for readme in READMES:
                    self.assertIn(
                        command, read_markdown(readme, self.paths).splitlines()
                    )


if __name__ == "__main__":
    unittest.main()

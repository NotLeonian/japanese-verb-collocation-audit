"""Check the Codex package and documentation without invoking an agent."""

import errno
import json
import os
import re
import subprocess
import unittest
from collections import deque
from collections.abc import Iterator
from pathlib import Path, PurePath, PureWindowsPath
from stat import S_ISREG
from tempfile import TemporaryDirectory
from typing import Any, ClassVar
from unittest.mock import patch
from urllib.parse import unquote_to_bytes, urlsplit

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.footnote import footnote_plugin

ROOT = Path(__file__).resolve().parents[1]
NAME = "japanese-verb-collocation-audit"
PLUGIN_ROOT = ROOT / "plugin"
SKILL = PLUGIN_ROOT / "skills" / NAME
PLUGIN = PLUGIN_ROOT / ".codex-plugin/plugin.json"
MARKETPLACE = ROOT / ".agents/plugins/marketplace.json"
READMES = (ROOT / "README.md", ROOT / "README.ja.md")
MARKDOWN = (
    MarkdownIt("commonmark")
    .enable("table")
    .use(footnote_plugin, inline=False, move_to_end=False)
)


def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def fixture_git_env() -> dict[str, str]:
    """Keep global and system config, but prevent hooks from redirecting Git."""
    config = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM"}
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith("GIT_") or name in config
    }


def init_fixture_repository(root: Path) -> None:
    """Keep Git templates and global ignore patterns out of test fixtures."""
    env = fixture_git_env()
    subprocess.run(
        ["git", "init", "--quiet", "--template="], cwd=root, env=env, check=True
    )
    excludes = root / ".git" / "empty-excludes"
    excludes.touch()
    subprocess.run(
        ["git", "config", "--local", "core.excludesFile", excludes.as_posix()],
        cwd=root,
        env=env,
        check=True,
    )


def link_comparison_path(path: PurePath) -> PurePath:
    """Match Windows drive and UNC prefixes without collapsing symlinks or '..'."""
    if isinstance(path, PureWindowsPath) and path.drive.startswith("\\\\?\\"):
        name = str(path).removeprefix("\\\\?\\")
        drive, _, rest = name.partition("\\")
        if drive.upper() == "UNC":
            return PureWindowsPath("\\\\" + rest)
        if re.fullmatch("[A-Za-z]:", drive):
            return PureWindowsPath(name)
    return path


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
        target = link_comparison_path(child.readlink())
        if target.is_absolute():
            base = link_comparison_path(root)
            if not target.is_relative_to(base):
                return False
            current = root
            target = target.relative_to(base)
        # Expand the link before processing the rest of the path, including "..".
        pending.extendleft(reversed(target.parts))
    return True


def repository_paths(root: Path) -> set[Path]:
    """Collect existing files Git can publish and the directories they populate."""
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        env=None if root == ROOT else fixture_git_env(),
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
            # resolve() can expand more links than the OS can follow in one lookup.
            mode = path.stat().st_mode
            # Non-strict resolution can collapse a missing directory followed by "..".
            source = path.resolve(strict=True)
            if source != path:
                links[path] = source
            elif S_ISREG(mode):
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


def parse_markdown(document: Path, paths: set[Path]) -> list[Token]:
    text = read_markdown(document, paths).removeprefix("\ufeff")
    return MARKDOWN.parse(text)


def local_link_target(document: Path, path: str, paths: set[Path]) -> Path:
    """Follow directory links in order, retaining the final name for inventory checks."""
    path = path.replace(os.sep, "/")
    base = ROOT if path.startswith("/") else document.parent
    # Resolve only the parent so a symlinked file keeps its own link base.
    current = base.resolve(strict=True)
    if current != base and current not in paths:
        raise AssertionError(f"Directory outside the Git inventory: {current}")
    parts = path.split("/")
    for index, part in enumerate(parts):
        if part in ("", "."):
            continue
        if part == "..":
            if current.parent not in paths:
                raise AssertionError(
                    f"Local link {path!r} in {document} leaves the repository"
                )
            current = current.parent
            continue

        current /= part
        if index == len(parts) - 1:
            break
        # A following slash requires a directory in the inventory, even before "..".
        if current not in paths or not current.is_dir():
            raise AssertionError(
                f"Local link {path!r} in {document} requires a directory at {current}"
            )
        if current.is_symlink():
            current = current.resolve(strict=True)
            if current not in paths:
                raise AssertionError(f"Directory outside the Git inventory: {current}")

    # Individually valid directory links can exceed the OS limit in combination.
    # Windows normalizes ".." before lookup, unlike the ordered walk above.
    original = base / path.lstrip("/")
    if (
        original != current
        and current in paths
        and (os.name != "nt" or ".." not in parts)
    ):
        try:
            original.stat()
        except OSError as exc:
            raise AssertionError(
                f"Cannot traverse local link {path!r} in {document}: {exc.strerror}"
            ) from exc
    return current


def local_targets(document: Path, paths: set[Path]) -> Iterator[Path]:
    for token in parse_markdown(document, paths):
        for child in token.children or []:
            if child.type not in {"link_open", "image"}:
                continue
            destination = str(
                child.attrGet("href" if child.type == "link_open" else "src")
            )
            # urlsplit validates bracketed hosts, including remote placeholders.
            if re.match(r"(?:[A-Za-z][A-Za-z0-9+.-]*:)?//[^/]", destination):
                continue
            url = urlsplit(destination)
            if not url.scheme and not url.netloc and url.path:
                try:
                    path = os.fsdecode(unquote_to_bytes(url.path))
                except UnicodeDecodeError as exc:
                    raise AssertionError(
                        f"Cannot decode local link {url.path!r} in {document}"
                    ) from exc
                yield local_link_target(document, path, paths)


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
                tokens = parse_markdown(readme, self.paths)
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

    def test_first_line_reference_after_utf8_bom(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            page = root / "links.md"
            page.write_text("[guide]: missing.md\n\n[guide]\n", encoding="utf-8-sig")
            self.assertEqual(list(local_targets(page, {page})), [root / "missing.md"])

    def test_local_targets_in_japanese_footnotes(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            page = root / "links.md"
            page.write_text(
                "本文[^1]。詳細[^2]。\n\n"
                "[^1]: 補足です。\n"
                "[^2]: [手順](guide.md)と![図](diagram.png)を参照してください。\n",
                encoding="utf-8",
            )
            self.assertEqual(
                list(local_targets(page, {page})),
                [root / "guide.md", root / "diagram.png"],
            )

    def test_remote_placeholders_do_not_interrupt_local_link_checks(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            page = root / "links.md"
            remote = "[admin](https://[host:port]/admin) ![icon](//[host:port]/icon)"
            page.write_text(f"{remote} [local](guide.md)", encoding="utf-8")
            self.assertEqual(list(local_targets(page, {page})), [root / "guide.md"])
            page.write_text(f"{remote} [bad](missing/../guide.md)", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "missing"):
                list(local_targets(page, {page}))

    def test_fixture_git_commands_are_isolated_from_the_caller(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            caller = base / "caller"
            caller.mkdir()
            init_fixture_repository(caller)
            config = caller / ".git/config"
            original = config.read_bytes()

            root = base / "fixture"
            root.mkdir()
            (root / "guide.md").touch()
            with patch.dict(
                os.environ,
                GIT_DIR=str(caller / ".git"),
                GIT_WORK_TREE=str(caller),
                GIT_COMMON_DIR=str(caller / ".git"),
                GIT_INDEX_FILE=str(caller / ".git/index"),
            ):
                init_fixture_repository(root)
                paths = repository_paths(root)

            self.assertEqual(config.read_bytes(), original)
            self.assertIn(root / "guide.md", paths)

    def test_fixture_ignores_global_excludes_but_honors_gitignore(self) -> None:
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            root = base / "repo"
            root.mkdir()
            template = base / "template"
            excludes = template / "info/exclude"
            excludes.parent.mkdir(parents=True)
            excludes.write_text("docs/\n", encoding="utf-8")
            config = base / "gitconfig"
            config.write_text(
                f'[core]\n    excludesFile = "{excludes.as_posix()}"\n'
                f'[init]\n    templateDir = "{template.as_posix()}"\n',
                encoding="utf-8",
            )
            with patch.dict(os.environ, GIT_CONFIG_GLOBAL=str(config)):
                init_fixture_repository(root)
                (root / ".gitignore").write_text("docs/local.md\n", encoding="utf-8")
                (root / "docs").mkdir()
                (root / "docs/guide.md").touch()
                (root / "docs/local.md").touch()
                paths = repository_paths(root)
            self.assertIn(root / "docs/guide.md", paths)
            self.assertNotIn(root / "docs/local.md", paths)

    def test_repository_paths_exclude_local_files_and_empty_directories(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            init_fixture_repository(root)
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

    def test_markdown_links_check_directories_before_parent_traversal(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "repo"
            root.mkdir()
            init_fixture_repository(root)
            (root / ".gitignore").write_text(".venv/\n", encoding="utf-8")
            (root / ".venv").mkdir()
            (root / "docs").mkdir()
            (root / "docs/guide.md").touch()
            page = root / "README.md"
            page.touch()
            paths = repository_paths(root)
            for link in (
                "missing/../README.md",
                ".venv/%2E%2E/README.md",
                "README.md/../README.md",
                "../repo/README.md",
            ):
                with self.subTest(link=link):
                    page.write_text(f"[guide]({link})", encoding="utf-8")
                    with self.assertRaises(AssertionError):
                        list(local_targets(page, paths))

            page.write_text("[guide](docs/../README.md)", encoding="utf-8")
            self.assertEqual(list(local_targets(page, paths)), [page])

    @unittest.skipUnless(os.name == "posix", "Requires POSIX symlink resolution")
    def test_inventory_respects_os_symlink_limit(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            init_fixture_repository(root)
            previous = root / "guide.md"
            previous.touch()
            (root / "here").symlink_to(".", target_is_directory=True)
            for index in range(64):
                link = root / f"alias-{index}.md"
                link.symlink_to(previous.name)
                try:
                    link.stat()
                except OSError as exc:
                    self.assertEqual(exc.errno, errno.ELOOP)
                    paths = repository_paths(root)
                    self.assertIn(previous, paths)
                    self.assertNotIn(link, paths)
                    repeated = "here/" * (index + 1) + "guide.md"
                    with self.assertRaisesRegex(AssertionError, "Cannot traverse"):
                        local_link_target(root / "guide.md", repeated, paths)
                    return
                previous = link
            self.skipTest("The host can traverse all 64 links")

    @unittest.skipUnless(os.name == "posix", "Requires POSIX symlink resolution")
    def test_symlink_requires_a_populated_intermediate_directory(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            init_fixture_repository(root)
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

    def test_windows_link_prefixes_preserve_intermediate_directories(self) -> None:
        for extended, ordinary in (
            (r"\\?\C:\repo", r"C:\repo"),
            (r"\\?\UNC\server\share\repo", r"\\server\share\repo"),
        ):
            with self.subTest(extended=extended):
                target = PureWindowsPath(extended) / "ignored/../guide.md"
                self.assertEqual(
                    link_comparison_path(target),
                    PureWindowsPath(ordinary) / "ignored/../guide.md",
                )

    def test_relative_links_under_a_symlinked_document_parent(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            guide = root / "content/guide"
            guide.mkdir(parents=True)
            (guide / "index.md").write_text(
                "[guide](guide.md) [home](../home.md)", encoding="utf-8"
            )
            (guide / "guide.md").touch()
            (root / "content/home.md").touch()
            try:
                (root / "docs").symlink_to(
                    guide.relative_to(root), target_is_directory=True
                )
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Creating symlinks requires Windows privileges")
                raise

            # Git still lists the old index.md until the directory move is staged.
            names = (
                b"docs\0docs/index.md\0content/guide/index.md\0"
                b"content/guide/guide.md\0content/home.md\0"
            )
            with patch.object(subprocess, "check_output", return_value=names):
                paths = repository_paths(root)
            self.assertEqual(
                list(local_targets(root / "docs/index.md", paths)),
                [guide / "guide.md", root / "content/home.md"],
            )

    def test_markdown_symlinks_stay_within_git_inventory(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "repo"
            root.mkdir()
            init_fixture_repository(root)
            (root / ".gitignore").write_text(".local/\nhidden-dir\n", encoding="utf-8")
            (root / ".local").mkdir()
            (root / "docs/pages").mkdir(parents=True)
            (root / "docs/pages/guide.md").touch()
            (root / "docs/index.md").touch()
            page = root / "links.md"
            page.write_text(
                "[guide](manual/guide.md) [index](manual/../index.md)",
                encoding="utf-8",
            )
            (root / "excluded").mkdir()
            external = root.parent / "external.md"
            (root / ".local/notes.md").touch()
            external.touch()
            (root / "guide.md").write_text("[link](next.md)", encoding="utf-8")
            try:
                # Use native separators in relative symlink targets on Windows.
                (root / "notes.md").symlink_to(Path(".local") / "notes.md")
                (root / "outside.md").symlink_to(external)
                (root / "absolute.md").symlink_to(root / "guide.md")
                (root / "alias.md").symlink_to("guide.md")
                (root / "chain.md").symlink_to("alias.md")
                (root / ".local/hidden").symlink_to(Path("..") / "guide.md")
                (root / "via-ignored.md").symlink_to(Path(".local") / "hidden")
                (root / "hidden-dir").symlink_to(".", target_is_directory=True)
                (root / "via-dir.md").symlink_to(Path("hidden-dir") / "guide.md")
                (root / "manual").symlink_to(
                    Path("docs") / "pages", target_is_directory=True
                )
                (root / "excluded/only.md").symlink_to(external)
                (root / "unpopulated").symlink_to("excluded", target_is_directory=True)
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Creating symlinks requires Windows privileges")
                raise

            self.assertTrue(
                (root / "manual/guide.md").samefile(root / "docs/pages/guide.md")
            )
            paths = repository_paths(root)
            self.assertIn(root / "manual", paths)
            self.assertEqual(
                list(local_targets(page, paths)),
                [root / "docs/pages/guide.md", root / "docs/index.md"],
            )
            self.assertNotIn(root / "excluded", paths)
            self.assertNotIn(root / "unpopulated", paths)
            with patch.object(Path, "read_text") as read:
                for name in ("notes.md", "outside.md", "via-ignored.md", "via-dir.md"):
                    self.assertNotIn(root / name, paths)
                    with self.assertRaises(ValueError):
                        list(local_targets(root / name, paths))
                read.assert_not_called()
            for name in ("absolute.md", "alias.md", "chain.md"):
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

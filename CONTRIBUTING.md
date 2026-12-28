# Contributing

Contributions to `japanese-verb-collocation-audit` are welcome.

## Scope

Keep changes focused on how Japanese verbs combine with subjects, objects,
particles, and other complements in technical documentation. Explain the
operation a reader would infer from the original wording and how the proposed
change affects that reading.

[SKILL.md](plugin/skills/japanese-verb-collocation-audit/SKILL.md) defines the audit.
Keep the skill usable on its own and preserve explicit invocation. Changes
to the treatment of noun phrases belong in
[`japanese-nominalization-audit`](https://github.com/NotLeonian/japanese-nominalization-audit).

## Documentation and examples

Update [README.md](README.md) and [README.ja.md](README.ja.md) together when
behavior changes. Write the other files in English, retaining Japanese where
needed for examples and technical discussion.

Give each example enough context to justify the decision. Distinguish
evidence of an operation from evidence of accepted wording. Include a case
where a superficially similar expression should stay as written. Use original
examples or material with a license that allows reuse. Remove private data.

## Packaging

Keep only distributable files in `plugin/`. Codex copies the whole source
directory to its cache, including Git-ignored files. Keep local settings,
virtual environments, and test artifacts outside it. If you add a file to
the package, update the expected file set in [the tests](tests/test_repository.py).

The plugin version in `plugin/.codex-plugin/plugin.json` tracks packaging changes.
The version in the skill's front matter tracks changes to the instructions.
Update the applicable version or versions independently.

## Testing

Create a virtual environment in the repository root with Python 3.13.

```console
python -m venv .venv
```

Activate it with `source .venv/bin/activate` in Bash or Zsh on macOS or
Linux, or `.venv\Scripts\Activate.ps1` in PowerShell on Windows. Pyright
looks for the environment at `.venv`.

```console
python -m pip install --disable-pip-version-check -r tests/requirements.txt
python -B -m unittest discover -s tests -p 'test_*.py' -v
```

Run the same Python checks as CI.

```console
ruff format --check --config tests/pyproject.toml tests/test_repository.py
ruff check --config tests/pyproject.toml tests/test_repository.py
mypy --config-file tests/pyproject.toml tests/test_repository.py
pyright --project tests/pyproject.toml tests/test_repository.py
```

The link checks use `markdown-it-py` with the footnote plugin from
`mdit-py-plugins`. They check links and images inside footnotes and
ignore the footnote markers themselves.
The same Git inventory applies to documents and local link targets. It
includes tracked files and non-ignored untracked files present in the
working tree, plus their parent directories within the repository.
Every symlink, intermediate directory, and final destination in a chain
must belong to that inventory, even when a directory precedes `..`.
A link ending in `/` must point to a directory.
The checker decodes Git filenames and percent-encoded local
links using the filesystem encoding. It skips individual Git entries the
host cannot decode and reports any undecodable local link in a document.
The checks exclude Git metadata and do not validate fragments, raw HTML,
or remote URLs.

## Behavioral checks

Test the [plugin](README.md#plugin) and [standalone skill](README.md#standalone-skill)
in separate environments. For the standalone skill, check that the link
points to the skill directory in the checkout and that Codex can read both
`SKILL.md` and `agents/openai.yaml` through it.

Start a fresh Codex thread for each installation. Select the name shown in
the skill picker, including the plugin prefix if present. For each audit,
specify the passage, timing, and whether edits are allowed. Compare the
resulting claims with the supplied facts.

- **Direction.** Given that a sensor sends a reading to a recorder, review
  `記録装置はセンサーに測定値を受け取ります。` The recorder receives the value
  `センサーから`. Neither participant should change roles.
- **Context.** Give two functions the same description, `例外を返します。`
  One raises an exception, the other returns an exception object. Check
  that the agent distinguishes them. Omit the contracts and check that
  the agent reports uncertainty.
- **Established usage.** In a project that uses `ロックを取る`, review
  `ロックを取ってからファイルを開きます。` Keep both combinations.
- **Protected text.** Supply `変更を拾う` as a fixed button label. Check
  that a rewrite of the surrounding explanation leaves the label intact.
- **Scope.** Request a review of a single changed line. Include another
  questionable phrase in unchanged context. The report should cover the
  selected line only, and the working tree should be unchanged.
- **Composition.** Try the example in the README with the verb skill alone,
  then with both skills. Only the combined request should also expand the
  noun chain. Check that the condition survives the final revision.
- **Invocation.** In a separate thread, mention the skill while asking for
  installation instructions. That mention should not start an audit.

## Pull requests

Describe the change, the evidence for any usage decision, and the checks
you ran. Include the scope of any review, relevant limitations, and any
unresolved cases. Keep unrelated edits and generated files out of the pull
request.

## License

Contributions are distributed under the [Apache License 2.0](LICENSE).

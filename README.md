# japanese-verb-collocation-audit

[Japanese](README.ja.md)

`japanese-verb-collocation-audit` is a Codex plugin containing an Agent Skill
for reviewing verb collocations in Japanese technical documentation. It
checks whether each combination is natural in the field and accurately
describes the operation.

For example, the wording `この関数は例外を返します。` depends on the function's
contract. If the function raises an exception, use `この関数は例外を送出します。`
If it returns an exception object as a value, keep `返します`. If the contract
is unclear, report the distinction before changing the text.

## Behavior

A collocation is a conventional combination of words. This skill examines
how a verb relates to its subject, objects, and other complements, taking
particles and the surrounding text into account. It works with Japanese
originals as well as translations.

- If a server waits for incoming connections, change `サーバーは接続を聞きます。`
  to `サーバーは接続を待ち受けます。`
- In `アプリはメッセージと警告音を表示します。`, the verb fits only the first
  object. If the alert is audible, use
  `アプリはメッセージを表示し、警告音を鳴らします。`
- In `設定の変更を拾います。`, the service might detect changes, reload the
  settings, or apply them. If the context and specification do not resolve
  this, leave the text unchanged and report the ambiguity.

Keep everyday expressions such as `ファイルを開く`, `引数を渡す`, and
`値を返す` in their usual senses. Figurative wording such as `例外を投げる`
also works when it is established in the field and describes the action
accurately. For example, the Japanese editions of the
[MDN JavaScript Guide](https://developer.mozilla.org/ja/docs/Web/JavaScript/Guide/Control_flow_and_error_handling)
and the [Python tutorial](https://docs.python.org/ja/3/tutorial/errors.html)
use `例外を投げる` and `例外を送出する`, respectively.

The skill prioritizes project terminology and consistent first-party usage.
When necessary, the agent consults standards, product manuals, dictionaries,
and other references for examples with the same meaning.

## Installation

Clone the repository, register it as a local marketplace, and install the
plugin. These examples use Bash or Zsh.

```console
git clone https://github.com/NotLeonian/japanese-verb-collocation-audit.git
cd japanese-verb-collocation-audit
codex plugin marketplace add "$PWD"
codex plugin add japanese-verb-collocation-audit@japanese-verb-collocation-audit
```

The marketplace points to `plugin/`. Codex copies that directory into its
cache, including any files that Git ignores there. Keep local files such as
`.env` and `.venv/` at the repository root.

To install or update the standalone skill, run the following from the
repository root with `rsync` installed. This also copies the explicit
invocation policy in `agents/openai.yaml`.

The command replaces local edits and deletes files that are no longer part
of this skill. Back up any changes you want to keep. If the destination is
a symbolic link, update its source directly instead.

```console
mkdir -p "$HOME/.agents/skills"
rsync -a --checksum --delete plugin/skills/japanese-verb-collocation-audit/ "$HOME/.agents/skills/japanese-verb-collocation-audit/"
```

Start a new Codex thread after installation.

## Usage

Type `$` in Codex and select the skill. Specify when to audit, which text
to examine, and whether to edit. For the plugin installation, try the
following prompt.

```text
$japanese-verb-collocation-audit:japanese-verb-collocation-audit

Review only the current changes to README.ja.md now.
Identify unnatural verb collocations and suggest corrections without editing the file.
```

For the standalone skill, use the shorter name.

```text
$japanese-verb-collocation-audit

Write installation instructions for this plugin in Japanese.
After drafting, check only those instructions and correct unnatural verb collocations.
```

Drafting or editing Japanese text, mentioning the skill, or asking for an
audit in ordinary prose does not select it. Explicit selection alone does
not authorize a review of existing documents. The agent asks before starting
if the timing or target is unclear. Files consulted as evidence remain
outside the audit unless the user includes them.

### Using both skills

[`japanese-nominalization-audit`](https://github.com/NotLeonian/japanese-nominalization-audit)
examines excessive nominalization and noun sequences that obscure how words
relate to one another. Each skill works independently. Invoking one leaves
the other inactive.

If you installed both skills as standalone directories, you can use them
together as follows.

```text
$japanese-nominalization-audit $japanese-verb-collocation-audit

Review and correct the following sentence now.
The function raises an exception if it cannot read the configuration file.

設定ファイル読込失敗時に例外を返します。
```

Unless you specify an order, the first pass expands `設定ファイル読込失敗時`
to `設定ファイルを読み込めなかった場合は`. The second pass checks both the
original verbs and any verbs introduced by the expansion. Here the function
contract supports changing `返します` to `送出します`.

> 設定ファイルを読み込めなかった場合は、例外を送出します。

## Limitations

[SKILL.md](plugin/skills/japanese-verb-collocation-audit/SKILL.md) provides
instructions for an agent. General proofreading, translation, and verifying
an implementation against its specification are outside the audit.

Search results alone cannot establish field usage. Even identical phrases
in the same document can describe different operations.

The audit excludes generated output, vendored documentation, archived
snapshots, and quotations. It preserves source code, identifiers, commands,
fixed interface text, and other protected material.

The report records the scope and any files changed, gives representative
corrections or suggestions with reasons, and notes expressions deliberately
retained, unresolved questions, and issues outside the requested scope.

## Verification

```console
python3 -m json.tool plugin/.codex-plugin/plugin.json
python3 -m json.tool .agents/plugins/marketplace.json
git diff --check
```

## Testing

Create and activate a Python 3.13 virtual environment at `.venv` in the
repository root, then run the following commands.

```console
python -m pip install --disable-pip-version-check -r tests/requirements.txt
python -B -m unittest discover -s tests -p 'test_*.py' -v
```

The tests check that the marketplace points to `plugin/` and that it contains
only the plugin manifest, skill definition, and invocation settings.
They verify skill discovery and the explicit invocation policy. The link
checks cover tracked files and untracked files that Git does not ignore.
Local Markdown links must point to a file in that set or to a directory
containing at least one such file.

GitHub Actions runs the checks on Windows, macOS, and Ubuntu for pull
requests, pushes to `main`, and manual runs. These checks cannot evaluate
an agent's decisions about individual Japanese expressions. See
[CONTRIBUTING.md](CONTRIBUTING.md) for behavioral examples and commands
for Ruff, mypy, and Pyright.

## Repository layout

```text
japanese-verb-collocation-audit/
├── .agents/
│   └── plugins/
│       └── marketplace.json
├── .github/
│   ├── workflows/
│   │   └── ci.yml
│   ├── dependabot.yml
│   └── FUNDING.yml
├── plugin/
│   ├── .codex-plugin/
│   │   └── plugin.json
│   └── skills/
│       └── japanese-verb-collocation-audit/
│           ├── agents/
│           │   └── openai.yaml
│           └── SKILL.md
├── tests/
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── test_repository.py
├── .editorconfig
├── .gitattributes
├── .gitignore
├── CONTRIBUTING.md
├── LICENSE
├── README.ja.md
├── README.md
└── SECURITY.md
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

See [SECURITY.md](SECURITY.md) for vulnerability reporting instructions.

## License

Licensed under the [Apache License 2.0](LICENSE).

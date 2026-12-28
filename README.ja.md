# japanese-verb-collocation-audit

[English](README.md)

`japanese-verb-collocation-audit` は、日本語の技術文書で動詞とほかの語との組み合わせを調べるための Agent Skill を収録した Codex プラグインです。
その分野で自然な表現かどうか、また、処理の内容を正確に表しているかどうかを確認します。

例えば、「この関数は例外を返します。」という記述が適切かどうかは、関数の仕様によって異なります。
例外を送出するのであれば「この関数は例外を送出します。」と書きます。
一方、例外を表すオブジェクトを戻り値として返すのであれば、「返します」を残します。
仕様が分からなければ、どちらの処理を指すのかを確認する必要があります。

## このスキルが行うこと

語と語との慣用的な組み合わせをコロケーションと呼びます。
このスキルでは、動詞とその主語、目的語、補語などとの関係を、助詞や前後の文脈も含めて確認します。
日本語で書き起こした文章にも使用できます。

- 「サーバーは接続を聞きます。」と書かれていて、クライアントからの接続を待つ処理を指すのであれば、「サーバーは接続を待ち受けます。」とします。
- 「アプリはメッセージと警告音を表示します。」の「表示します」は、「警告音」には使えません。
  実際に音が鳴るのであれば、「アプリはメッセージを表示し、警告音を鳴らします。」とします。
- 「設定の変更を拾います。」だけでは、変更を検出するのか、設定を読み直すのか、変更を反映するのかが分かりません。
  前後の記述や仕様から判断できない場合は、書き換えずに報告します。

「ファイルを開く」「引数を渡す」「値を返す」のように、日常的に使う動詞が技術文書でも適切な場合があります。
「例外を投げる」のような比喩的な表現も、その分野で定着しており、動作を正しく表していれば残します。
例えば、[MDN の JavaScript ガイド](https://developer.mozilla.org/ja/docs/Web/JavaScript/Guide/Control_flow_and_error_handling) では「例外を投げる」、[Python のチュートリアル](https://docs.python.org/ja/3/tutorial/errors.html) では「例外を送出する」という表現が使われています。

用例を調べる際は、プロジェクトが定めた用語や、プロジェクトの文書で一貫して使われている表現を優先します。
必要に応じて規格、製品のマニュアル、辞書などに当たり、同じ意味で使われているかを確認します。

## インストール

リポジトリは `~/.agents/skills/` の外にクローンしてください。
Windows で Codex を実行する場合は、PowerShell で[プラグイン](#プラグインをインストールする)をインストールしてください。
macOS や Linux では、プラグインをインストールするか、スキルだけをインストールするかを選べます。
以下は Bash や Zsh で実行する例です。

```console
git clone https://github.com/NotLeonian/japanese-verb-collocation-audit.git
cd japanese-verb-collocation-audit
```

### プラグインをインストールする

リポジトリのルートをローカルのマーケットプレイスとして登録し、プラグインをインストールします。

```console
codex plugin marketplace add "$PWD"
codex plugin add japanese-verb-collocation-audit@japanese-verb-collocation-audit
```

マーケットプレイスでは、プラグインの配布元に `plugin/` を指定しています。
Codex は、Git が無視しているファイルも含め、このディレクトリの中身をすべてキャッシュにコピーします。
`.env` や `.venv/` はリポジトリのルートに置いてください。

### スキルだけをインストールする

この手順は、シェルと Codex が同じホームディレクトリを使う POSIX 環境向けです。
WSL を使う場合は、シェルと Codex を同じディストリビューションで実行してください。

`HOME` にホームディレクトリの絶対パスが設定されていることを確認してください。
`HOME` を設定していない場合や、値が空または相対パスの場合は、エラーを表示して終了します。
その場合、ディレクトリやリンクは作成しません。

Windows で Codex を実行する場合や、シンボリックリンクを作成できない場合は、[プラグイン](#プラグインをインストールする)を使ってください。
Git Bash では、既定の設定で `ln -s` を実行すると[ディレクトリがコピーされます](https://gitforwindows.org/symbolic-links.html#creating-symbolic-links)。
そのため、リポジトリを更新しても、コピーしたスキルには変更が反映されません。

スキルのディレクトリを指すシンボリックリンクを作成すると、Codex はリポジトリ内の `SKILL.md` と `agents/openai.yaml` を直接読み込みます。
`agents/openai.yaml` には、スキルが自動で選択されないようにする設定があります。

`~/.agents/skills/japanese-verb-collocation-audit/` にスキルをコピーしたり、リポジトリをクローンしたりしている場合は、先にそのディレクトリを `~/.agents/skills/` の外に移してください。
手元で編集したファイルや `.git/` も残せるように、まだ使っていないパスを指定してディレクトリごと移します。
リポジトリを移した場合は、移動先で最新版に更新してからリンクを作成してください。

リポジトリのルートで次のコマンドを一度だけ実行します。
`SKILL.md` と `agents/openai.yaml` のどちらかが欠けている場合は、リンクを作成せずに終了します。
同じ名前のファイルやディレクトリ、リンクがすでにある場合、`ln` は上書きせずに終了します。
すでに目的のスキルにリンクしている場合は、この手順を省略してください。

```console
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*|*_NT-*)
    echo "Use the Codex plugin on Windows." >&2
    false
    ;;
  *) true ;;
esac &&
case "${HOME-}" in
  /*)
    skill="$PWD/plugin/skills/japanese-verb-collocation-audit"
    test -f "$skill/SKILL.md" &&
      test -f "$skill/agents/openai.yaml" &&
      mkdir -p "$HOME/.agents/skills" &&
      ln -s "$skill" "$HOME/.agents/skills/"
    ;;
  *)
    echo "HOME must be an absolute path." >&2
    false
    ;;
esac
```

リポジトリを同じ場所で更新すると、新しい Codex スレッドで更新後のスキルを使えます。
コミットしていない変更もスキルに反映されます。
リポジトリを移動または削除すると、リンクが切れます。

## 使い方

インストールした後は、新しい Codex スレッドで `$` を入力し、一覧からスキルを選んでください。
いつ、どの文章を確認するか、修正も行うかを伝えます。

プラグインをインストールすると、スキル名の前にプラグイン名が表示されます。
スキルへのリンクを作成した場合も、同じ形式で表示されることがあります。
その場合は、次のように呼び出します。

```text
$japanese-verb-collocation-audit:japanese-verb-collocation-audit

今、README.ja.md の今回の差分だけを確認し、動詞とほかの語との組み合わせが不自然な箇所と修正案を教えてください。
ファイルは変更しないでください。
```

一覧に短い名前が表示される場合は、その名前で呼び出します。

```text
$japanese-verb-collocation-audit

このプラグインをインストールする手順を日本語で書いてください。
書き終えたら、今回書いた手順だけを確認し、動詞とほかの語との組み合わせが不自然な箇所を修正してください。
```

日本語の文章を作成、編集するだけでは、このスキルは有効になりません。
通常の文章でスキル名に言及したり、監査を依頼したりするだけでも有効になりません。

スキルを呼び出しただけで、既存の文書を監査することはありません。
監査を行うタイミングや対象が分からない場合は、監査を始める前に確認します。
仕様や用例を調べるために参照したファイルは、ユーザーの指示なしに監査の対象に加えません。

### japanese-nominalization-audit と併用する

[`japanese-nominalization-audit`](https://github.com/NotLeonian/japanese-nominalization-audit) は、過度な名詞化や、語と語の関係が分かりにくい名詞の連なりを調べます。
どちらのスキルも単独で使用できます。
片方を呼び出しても、もう片方は自動で呼び出されません。

併用する場合は、一覧から両方のスキルを選んでください。
次の例では、どちらのスキルにもプラグイン名が付いています。

```text
$japanese-nominalization-audit:japanese-nominalization-audit $japanese-verb-collocation-audit:japanese-verb-collocation-audit

今、次の文を確認して修正してください。
この関数は、設定ファイルを読み込めなかった場合に例外を送出する仕様です。

設定ファイル読込失敗時に例外を返します。
```

順序を指定しなかった場合は、まず「設定ファイル読込失敗時」を「設定ファイルを読み込めなかった場合は」と書き換えます。
次に、もとの文にあった動詞と、書き換えたときに使った動詞の両方を確認します。
この例では、仕様に従って「返します」を「送出します」に直します。

> 設定ファイルを読み込めなかった場合は、例外を送出します。

## このスキルが保証しないこと

このスキルは、エージェントが監査の際に何を確認するかを [SKILL.md](plugin/skills/japanese-verb-collocation-audit/SKILL.md) に記述したものです。
日本語全般の校正や翻訳、実装が仕様に従っているかどうかの検証は行いません。

検索結果だけで、表現がその分野で定着しているかどうかを判断することはできません。
同じ表現が複数の箇所にあっても、それぞれが同じ処理を指すとは限りません。

生成物、第三者が提供する文書、保管用のスナップショット、引用は監査の対象から除きます。
ソースコード、識別子、コマンド、画面に表示される固定の文言などは変更しません。

最後に、確認した範囲と、監査によって変更したファイルを報告します。
修正した箇所や修正を提案した箇所から代表的な例を挙げ、理由を説明します。
意図して残した表現、判断できなかった点、対象外の問題についても報告します。

## 構成を確認する

```console
python3 -m json.tool plugin/.codex-plugin/plugin.json
python3 -m json.tool .agents/plugins/marketplace.json
git diff --check
```

## テスト

Python 3.13 でリポジトリのルートに仮想環境 `.venv` を作成して有効にし、次のコマンドを実行してください。

```console
python -m pip install --disable-pip-version-check -r tests/requirements.txt
python -B -m unittest discover -s tests -p 'test_*.py' -v
```

テストでは、マーケットプレイスが `plugin/` を参照していることと、そこにプラグインのマニフェスト、スキルの定義、呼び出し方を指定する設定ファイルだけが含まれていることを確認します。
スキルが自動で選択されないように設定されていることも確認します。
スキルだけをインストールするテストでは、一時ディレクトリをホームディレクトリとして使います。
リンク先の変更が反映されることと、既存のファイルやディレクトリ、リンクを上書きしないことを確認します。

Markdown 文書のリンクを検査するときは、Git が追跡しているファイルと、未追跡でも Git が無視していないファイルを対象とします。
Markdown 文書内の相対リンクが、これらのファイルのいずれかを指していることを確認します。
ディレクトリへのリンクは、その配下に該当するファイルが一つでもあれば有効とします。

GitHub Actions では、pull request を作成、更新したときと、`main` に push したときに、Windows、macOS、Ubuntu でテストを実行します。
手動でも実行できます。
エージェントが個々の表現をどう判断するかは、これらのテストでは確認できません。
動作を確認するための例と、Ruff、mypy、Pyright を実行する手順は [CONTRIBUTING.md](CONTRIBUTING.md) に記載しています。

## リポジトリの構成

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

## 変更を提案する

[CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。

## セキュリティ

脆弱性を報告する方法については、[SECURITY.md](SECURITY.md) を参照してください。

## ライセンス

このプロジェクトは [Apache License 2.0](LICENSE) のもとで公開されています。

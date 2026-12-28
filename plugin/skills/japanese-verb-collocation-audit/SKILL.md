---
name: japanese-verb-collocation-audit
description: Audit how verbs combine with subjects, objects, particles, and other complements in Japanese technical documentation. Identify unnatural combinations and wording that describes the wrong operation. Preserve established usage. Use only when the user explicitly selects this skill through the host. In Codex, use the name shown by the skill picker (`$japanese-verb-collocation-audit` or `$japanese-verb-collocation-audit:japanese-verb-collocation-audit`). Follow the user's instructions on timing, scope, and whether to edit. Drafting Japanese, mentioning the skill, or selecting a nominalization audit alone does not invoke it.
metadata:
  version: "1.0.1"
---

# Japanese Verb Collocation Audit

## Invocation and scope

Apply this skill only when explicitly selected. A plain-language request,
discussion of a skill, or work on its installation or definition does not
select it. In Codex, use the name shown by the skill picker
(`$japanese-verb-collocation-audit` or
`$japanese-verb-collocation-audit:japanese-verb-collocation-audit`).

Determine when to review, which text to examine, and whether to edit from
the user's instructions. Ask before auditing if the target or timing is
unclear. Selection alone gives no permission to audit existing documents.

- For a drafting request, apply the criteria to the requested new prose.
  For a changes-only request, examine the requested diff. Use unchanged
  context only to understand the changes.
- Keep searches for problems and any repairs within the requested boundary.
  Other documents, code, or specifications may supply evidence without
  becoming audit targets. Do not expand the review to related files.
- For review only, report findings and suggested wording without editing.
  When authorized to edit, correct clear findings in scope and leave
  unresolved cases unchanged.

## What to examine

Read each Japanese clause as a description of an operation or event. Check
whether the verb fits its subject, objects, and other complements in the
intended technical sense. Japanese originals and translations are both in
scope. No source-language text is required.

1. Recover the participants. Who acts, what changes, what moves, and from
   where to where? Read particles in context. A topic marked by `は` need
   not be the actor. Account for omitted arguments, passives, causatives,
   relative clauses, and nouns that share a predicate.
2. Identify the operation from the surrounding text and available evidence.
   Distinguish an action from its result, an attempt from success, and a
   request from its execution. If an original is available, check the sense
   of the whole phrase. Do not translate the verb in isolation.
3. Check whether Japanese writers in this field use this combination for
   that operation in this kind of document. A familiar verb can describe
   the wrong action. An ordinary word, metaphor, or apparent calque can be
   exactly right.

Look beyond adjacent noun–verb pairs. For example, in
`サーバーから最初に受け取った応答`, the received object follows the verb.
For large targets, search within the selected text for relevant nouns,
inflected verbs, and particle variants. A search for `ロックを取る` alone
misses `ロックをすでに取っている` and `取得したロック`. Read the clauses
in context. Never use a match as a replacement rule.

## Evidence and decisions

Separate two questions. A specification, implementation, or worked example
can establish **what happens**. To establish **how to say it**, prefer
explicit project terminology, then consistent first-party documentation,
then Japanese standards, vendor manuals, dictionaries, and specialist
references. When needed, compare independent uses of the phrase with the
same participants and technical sense.

Do not infer a convention from one occurrence, copied pages, search counts,
or snippets without context. If checking public sources, use public terms
only. Never submit private passages or identifiers as search queries.

- **Retain** a natural, accurate combination, including accepted variants
  and deliberate project usage. A more formal synonym alone is no reason
  to change it.
- **Correct or suggest** the smallest change supported by the evidence
  when the combination is unnatural for the intended sense or expresses
  a different operation. Adjust the particle, voice, or shared predicate
  as needed. Explain any discrepancy with the documented behavior.
- **Report uncertainty** if plausible readings imply different operations,
  sources conflict, or usage cannot be established well enough to justify
  a change. State what information would distinguish the readings. Do not
  choose the most specific interpretation just because it sounds technical.

## Examples in context

Each decision below depends on the stated facts.

| Context | Wording under review | Decision |
| --- | --- | --- |
| A server listens for incoming connections. | `サーバーは接続を聞きます。` | Use `サーバーは接続を待ち受けます。` Accepting a connection would be a different step. |
| The client receives a response sent by the server. | `クライアントはサーバーに応答を受け取ります。` | Use `クライアントはサーバーから応答を受け取ります。` The verb fits, but the source takes `から`. |
| A message appears and an audible alert sounds. | `アプリはメッセージと警告音を表示します。` | Split the predicate into `アプリはメッセージを表示し、警告音を鳴らします。` |
| A procedure specifies a voltage across two terminals. | `端子間に一定の電圧を流します。` | Use `端子間に一定の電圧をかけます。` Changing `電圧` to `電流` would change the quantity. |
| The feature can reduce the time a user spends waiting. | `待ち時間を節約できます。` | Prefer `待ち時間を短縮できます。` Preserve the possibility expressed by `できます`. |
| The project calls the operation `テストを実行する` in its user guide. | `テストを走らせます。` | Follow the documented convention in that guide. Keep `テストを走らせる` where it is customary and accurate. |
| A file watcher detects changes. | `ファイルの変更を拾います。` | If the shorthand is unclear to readers, use `ファイルの変更を検出します。` |
| The only information is that a service “picks up” changes. | `設定の変更を拾います。` | Ask whether it detects the change, reloads the settings, or applies them. These actions need not coincide. |

Check subject and voice together. If the connection closes, `接続が切れます`
can describe the event without naming an actor. Rewriting it as
`サーバーが接続を切ります` attributes the action to the server. Do not add
that claim without evidence. Likewise, if a command only requests termination,
do not promise `プロセスを強制終了します`. Describe the request and leave
the outcome open.

Keep `ファイルを開く`, `関数を呼び出す`, `引数を渡す`, `値を返す`, and
`式を評価する` in their usual senses. Keep `例外を投げる` where that usage
is established. Do not standardize it to `例外を送出する` merely because
another language community prefers the latter.

## Working with japanese-nominalization-audit

This skill works independently. Leave noun chains and excessive
nominalization to `japanese-nominalization-audit`. Neither skill selects
the other. Do not expand a noun phrase just to create a verb to inspect.

Combine the reviews only when the user explicitly selects both skills for
the same text. Unless the user specifies an order, first recover the clauses
hidden in noun phrases, then check both existing verbs and those introduced
by the expansion. Respect each audit's editing boundary. For review only,
reason through the proposed wording and give one coherent suggestion.

For example, suppose a function raises an exception if it cannot read the
configuration file.

1. Original — `設定ファイル読込失敗時に例外を返します。`
2. Expose the condition — `設定ファイルを読み込めなかった場合は、例外を返します。`
3. Check the verb — `設定ファイルを読み込めなかった場合は、例外を送出します。`

If the function actually returns an exception object as a value, retain
`返します`. If the contract is unknown, report the distinction. A change
to the noun phrase does not settle the choice of verb.

## Protection and completion

Exclude generated output, vendored text, archived snapshots, and quotations.
Only edit a source template if it is in scope. Preserve code, identifiers,
paths, commands, API and product names, configuration keys, fixed messages,
UI labels, legal text, and defined terminology. Correct only the surrounding
prose where appropriate. Avoid unrelated changes to tone, politeness,
punctuation, layout, vocabulary, or translation.

Recheck each occurrence in context before repeating a fix. After editing,
read the affected paragraphs and inspect the diff. Preserve participants,
direction, conditions, timing, negation, possibility, and causality. Verify
that no action, result, or guarantee has been added or lost.

Report the actual scope, files changed by this audit, representative changes
or suggestions with reasons, expressions deliberately retained, and any
uncertainties or limits. Give locations for findings when available. Do not
claim coverage of text you did not examine.

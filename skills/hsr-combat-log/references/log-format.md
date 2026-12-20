# Format and review rules

Use UTF-8 TSV with exactly these ten columns. Preserve empty fields with tabs. Times are video positions. Keep simultaneous events in observed order, allowing overlapping animation windows.

```tsv
time	phase	av	tag	actor	action	target	damage	detail	status
0:01	1		TECH	Opener	Technique	Enemy			seen
0:09	1	2000.0	PHASE		Phase 1 start			Two enemies enter.	seen
0:10–0:11	1	2000.0	TURN	Ally	Basic ATK	Boss	1234	SP 3 → 4.	seen
0:11	1	2000.0	QUEUE	Ally	Ultimate requested			Portrait appears while Basic is resolving.	queued
0:12	1	2000.0	ULT	Ally	Ultimate	Enemy field	12345	Right counter at end of animation.	seen
```

- `time` is m:ss, m:ss.sss, or a range. Use the clip timestamp. Keep phase identifiers consistent. AV is the **remaining** displayed value when known. Copy its precision exactly. The renderer preserves both `2000` and `2000.0`. Leave it blank when unknown. A blank AV on a technique means pre-battle.
- Use uppercase tags `PHASE TECH TURN ULT AHA PROC BOSS ADD POMMY BREAK DOWN VICTORY` and case-sensitive `FuA` for follow-up attacks. Add tags when a stage needs them. A selectable Basic or Skill on an extra turn is one `TURN`. Identify the grant in its detail. Use `PROC` for a visible extra-turn grant or expiry, including any temporary resource change. A pending portrait alone cannot identify the grant.
- Log the Instant opening and each automatic Elation Skill in it as `AHA`. Use `PROC` for the Instant ending and for each separately triggered Elation Skill outside it. When the center shows the Instant total, record it once on the ending row and keep any overlapping right-hand subtotals in detail. A counter can still show the previous attack when the next title appears.
- Use `BOSS` for enemy boss actions, `ADD` for summoned enemies, their field collapses and their defeats, and `POMMY` for allied Alloy Pommy attacks. Reserve `BREAK` for Weakness Break from Toughness depletion. When a field collapses, check the enemy's overhead number, RES message and survival. Distinct enemies can show identical numbers while the right-hand counter holds an older value.
- Put pending actions in `QUEUE` with status `queued`. Log execution separately. A top-left portrait can represent several actions by the same unit. When the icon is ambiguous, name only the visible actor. Include the unplayed queue at a kill if relevant. An input flash is evidence of a request. The action animation and resulting HUD change are stronger evidence of execution. If coverage ends at an Ultimate cut-in, label the `ULT` as starting, leave damage blank and say its resolution is outside the interval.
- Use `seen` for an observed event, `uncertain` for a contested reading, `inferred` for an inference. Explain any latter two in detail. If a cause or individual order is unknown but the outcome is visible, record the outcome once and state the limit. A visible group disappearance does not prove who dealt each lethal hit.
- Keep damage as unsigned integer digits or blank. Use a final display once. A cumulative right counter can span multiple skills. An Instant center total can include amounts already shown at the right. Repeated static numbers and individual ticks are not separate attacks. Two separated attacks may have identical damage. Inspect context before merging or splitting. Never sum this column as boss damage.
- Include the target, relevant buff and counter changes in detail. Identify resources by name. Separate temporary from permanent changes, shields from HP, and field removal from defeat. A capped badge like 999+ is a lower bound. Keep any reconstructed ledger in a separate artifact.
- Check that every finisher actually resolves, every phase has its own enemies and boss state, and the log ends at the last requested event. Compare the queue before and after attacks. If a skill occurs between two enemy actions, record both enemy actions.
- The renderer emits a line such as `[AV 2000.0] [TURN] Ally Basic ATK -> Boss (1,234 DMG)  SP 3 → 4.  [0:10–0:11]`. Its JSON is an array of strings compatible with the solver's steps. Escape text before inserting into a webpage.

## Chinese HUD examples

Match the party and enemy positions in the current fight before using this glossary. Slot order, targets and the order of queued actions can vary. If an actor remains unknown, record the visible portrait or slot and the original caption.

| Visible name or cue | Website label and interpretation |
| --- | --- |
| 绯英 | Evanescia. Pink hair and sword. 青春·韶华无限 is Master Fox (`FuA`). 绯色·不乐即斩 is an Elation Skill. 剑歌·神鬼无赦 is her Ultimate. |
| 爻光 | Yao Guang. Silver hair and folding fan. Check whether a fixed-value Instant follows her Ultimate. |
| 星神★阿哈 | Aeon ★ Aha. White hair, red cards and Wishpower gauge. 满月，是神在的时间 is her Elation Skill. |
| 真珠 | Pearl. Blonde portrait and planetary animation. 渲染理性，解构欢愉 appears on allies. Check for a selected ally's extra turn and temporary Punchline (PL). |
| 阿哈时刻 | Aha Instant. Read its displayed value separately from the party's live PL and distinguish the event from the playable Aeon ★ Aha. |
| 含辛茹苦的列车长 / 合金保姆 | King Pom-Pom, the enemy conductor / Alloy Pommy, the allied helper. 泼脏水 identifies Pommy's water attack. |
| 破晓力场 / 属性抗性降低 | Ranger force field / reduced elemental RES. A field collapse is an `ADD` event. Check each Ranger individually. |
| 灰烬 / 曙光 / 苍翼 / 赤焰 | Physical (gray) / Imaginary (yellow) / Quantum (blue) / Fire (red). Use the reticle to identify the primary target. |

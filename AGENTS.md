# Group Loot Forever

WoW Forever addon: counts on the game's roll frame for the picks of each group loot roll (pending, Need,
Greed, Disenchant, Transmog, Pass) and lists the names on hover. The README says what it
does for players; this file is the workflow.

Public repo github.com/RafaelHGOliveira/GroupLootForever (private until 2026-11-22). Commits use
rafaelh9six@hotmail.com (set in the repo config), never the Gmail. Commit and push after
each change, without asking. CurseForge project 1824599, slug `grouplootforever`
(https://www.curseforge.com/wow/addons/grouplootforever); the
project description is pasted by hand from `docs/curseforge.md` (Markdown editor); it
links the GitHub repo, and the README links the CurseForge page. `release.ps1` says when it
changed since the last tag, and `tests/test_description.py` (hook, release and CI) fails on
`<name>` inside code, which the page shows as `&lt;name&gt;`: write `YOUR_NAME`.

## Release

Pass `-DryRun` to preview the CurseForge metadata and the exact GitHub arguments.
Run `pwsh -NoProfile -File tests/test_release.ps1` after changing the release script.

`pwsh -NoProfile -File release.ps1 <version> <changelog.md>`, beta unless `-ReleaseType release`.
It runs the test, bumps the `.toc`, commits "Release X", tags, pushes, uploads the
`git archive` zip to CurseForge, creates the GitHub release with the zip attached (pre-release when beta; the WowUp Hub installs that zip; Wago
project `b6mzpnKP` pulls it) and copies the files into the game. Release only when
Rafael asks.

## After each change

1. `uv run tests/test_rolls.py` must print `ALL OK` (`-v` prints each case). A new chat
   line, history field or end condition gets its case. The pre-commit hook in `.githooks/`
   runs it too (enable per clone: `git config core.hooksPath .githooks`), and so does
   `.github/workflows/test.yml` on every push and pull request.
2. Commit and push.
3. Copy `GroupLootForever.lua` and `GroupLootForever.toc` to
   `C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns\GroupLootForever\`
   (and `Media\icon.tga` to its `Media\` when the icon changes).

`Media/logo.png` is the 1024 px original (Gemini, 2026-11-22); `logo-256.png` is the
README and CurseForge logo, `icon.tga` the 64 px addon list icon (Pillow resize).

The test runs the real `GroupLootForever.lua` against a stubbed API with Forever's own
chat strings. The stub follows the client: no GroupLootFrameTemplate, a missing data field
is nil, and `drawn(f)` is false for a frame anchored to one with no points. When the game
shows something the stub allowed, fix the stub too. The C_LootHistory shape in the test is the retail one, which debug logs from Forever showed too
(December 2026).

Players have surnames on Forever: the history and other players' chat lines carry the full name,
`UnitName` returns the surname apart. Compare names only through `unitName(unit)` and `short(name)`,
and give a test group its surnames (`SURNAMES`) when a case mixes chat, history and units.

`/glf test` copies the roll frame's parts, not its clipping, parent, scale or strata, so it
proves nothing about what is drawn outside the frame's rect: "Pending N" beside the frame
showed on the copy and not on a real roll (2026-11-23). Only a real roll confirms that.

## Other clients

The `.toc` lists Forever, Classic Era, Anniversary, Mists Classic and Retail, and `release.ps1`
uploads to the CurseForge game version of each (`$GameVersions`). Neither is played here: only
Forever is installed on this machine. What each client's roll frame and chat strings look like
came from Blizzard's UI code (github.com/Gethe/wow-ui-source, one branch per client, `forever`
included) and the GlobalStrings DB2 of each build on wago.tools; the comment at the top of
`GroupLootForever.lua` has it, and `tests/test_rolls.py` has a Classic frame (`CLASSIC`).
When a client patches, its interface number goes in the `.toc` and its CurseForge id
(`https://wow.curseforge.com/api/game/versions`) in `release.ps1`.

## Debug log

After a roll and `/reload`, read
`C:\Program Files (x86)\World of Warcraft\_forever_\WTF\Account\*\SavedVariables\GroupLootForever.lua`.
The last 1,000 log entries survive reloads and include the addon version, client build,
roll starts, picks, cancellations and end reasons. Ask Rafael to enable `/glf debug`
before rolling when you need player names and individual history states. With detailed
logging enabled, `/glf dump` adds the frame structure.

## Client rules

What is and is not confirmed on Forever (chat strings, C_LootHistory, CANCEL_LOOT_ROLL,
secret values, blank font strings) is in the comment at the top of
`GroupLootForever.lua`. Forever's global strings are in the GlobalStrings DB2:
`https://wago.tools/db2/GlobalStrings/csv?build=<build>`.

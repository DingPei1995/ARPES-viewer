# Notes for coding agents

- **Changelog.** `CHANGELOG.md` keeps one entry per release only within the
  current minor version. When a change starts a new minor version (for
  example 1.2.5 → 1.3.0), merge all entries of the previous minor version
  into one simplified summary headed `## 1.2 — 1.2.0 to 1.2.5, <first
  date> to <last date>`, placed after the new entry and before the older
  summaries. See *Versions and the changelog* in `docs/DEVELOPER.md`.
- **Version and user guide: only on request.** Do not change the version
  number or the user guides (`docs/guide/`, `docs/USER_GUIDE_*.md`,
  `docs/pdf/`) unless the user asks for it. Changes made meanwhile go into
  the current version's changelog entry. When a version change *is* asked
  for, bump `arpes_viewer/version.py` and the places
  `test/test_version_consistency.py` checks together.
- **Tests (partitioned by subsystem).** Run the test partition(s) that match
  what you changed from the repository root before pushing — do not run the
  full GUI suite on localized changes whose output satisfies the shared
  `NxsScan` / main-list contract. `test/conftest.py` auto-tags every test
  with `loaders`, `tools`, `agent`, `ui`, or `contract` (top-level
  `test/test_*.py`):
  - `arpes_viewer/loader/` — affected `test/loaders/test_*.py` +
    `test/loaders/test_structure_guards.py` (or `python -m pytest -m "loaders or contract"`
    when changing a shared format/registry module).
  - `arpes_viewer/tools/` — affected `test/tools/test_*.py` +
    `test/agent/test_catalog.py` when public signatures change (or
    `python -m pytest -m "tools or contract"`).
  - `arpes_viewer/agent/` — `python -m pytest -m "agent or contract"`.
  - `arpes_viewer/ui/` — affected `test/ui/test_*.py` (or `python -m pytest -m ui`).
  - Fast non-UI check: `python -m pytest -m "not ui"`.
  - Full suite (`python -m pytest`): reserve for core shared-contract edits
    (`NxsScan`, `app_state`, `data_model`, `windows`) or pre-release checks.
- **The agent's reference (maintenance after every UI or tool change).**
  `arpes_viewer/agent/API.md` (package data, read in place by agents) is
  generated from the program: the live operations
  (`arpes_viewer/ui/common/live.py`, `L.<name>`), the tool-panel buttons
  (`ui/launcher/main_window.py` `TOOLS`), the MCP tools and the public
  functions under `arpes_viewer/tools/`. After changing any of them:
  1. if a dialog gained or changed something an agent should be able to do,
     add or update the matching operation in `ui/common/live.py` (with a
     description: it is what agents read), and a test in
     `test/agent/test_live.py`;
  2. run `python -m arpes_viewer.agent.catalog --write`;
  3. say in your reply to the user that the reference was updated (or that
     an operation is still missing for a new UI feature).
  `test/agent/test_catalog.py` fails while the file is out of date.
- **Paths.** A path shown to a person or an agent, or passed on, is written
  the system's way: `ui.common.paths.native(path)` in the GUI (file dialogs
  already return native paths), `os.path.normpath` in Qt-free code. Never
  build one with `"/"` by hand.

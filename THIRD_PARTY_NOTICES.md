# Third-party notices

The installed tool (`skill-rentgen/`) uses the Python standard library only, and no file in it is copied from another project. Three things in it follow the source of one other project closely enough to be listed here:

| In this repository | What it is | From | Licence |
| --- | --- | --- | --- |
| `skill-rentgen/skills/skill-rentgen/rules/agents.json` | The id, the display name, the project folder and the user folder of each agent, transcribed to JSON by `tests/make_agents.py`. The detection code, the prompt settings and the Windows-only branches are left out | [vercel-labs/skills](https://github.com/vercel-labs/skills), `src/agents.ts` at commit `281623211e5a315d8c60dc08bf5cd911c1d8fd46` | MIT, Copyright (c) 2026 Vercel, Inc. |
| `skill-rentgen/skills/skill-rentgen/scripts/catalog.py` | The rules by which an entry of a catalog index is accepted (`valid_name`, `safe_file`, `_entry_v2`, `_entry_v1`, `read_index`), rewritten in Python so that this tool and that command line accept the same index | the same repository and commit, `src/providers/wellknown.ts` | the same |
| `skill-rentgen/skills/skill-rentgen/scripts/inventory.py` | `folder_name`: the rule that turns the name of a skill into the name of its folder, rewritten in Python so that a line of a lock file can be matched with a folder | the same repository and commit, `src/sanitize.ts` | the same |

The full text of that licence is in `skill-rentgen/skills/skill-rentgen/licenses/vercel-labs-skills.txt`, which is installed with the tool.

The two README files follow the page of one other project:

| In this repository | What it is | From | Licence |
| --- | --- | --- | --- |
| `README.md`, `README.he.md` | The page structure: a header image and a badge row, one block per mode under the same four labels, getting started, what to expect on a first run, contact. The text and the image are this project's. Marker: `THIRD-PARTY: founder-skills` | [lool-ventures/founder-skills](https://github.com/lool-ventures/founder-skills), `README.md` at commit `9861bb5fcd7349805d787d298435053375e0288b` (v0.28.0) | Apache-2.0, Copyright 2026 lool ventures. Text in `licenses/Apache-2.0-lool-ventures.txt` |

The tests contain three data files from another project:

| Files | From | Licence |
| --- | --- | --- |
| `tests/vendor/cowork-harness/scenario.schema.json`, `session.schema.json`, `run-result.json` | [yaniv-golan/cowork-harness](https://github.com/yaniv-golan/cowork-harness), commit `ec3317fd1c83d86fab227dcb66af2133886ad24e`. The `description` text of each field was removed; the structure is unchanged | MIT, Copyright (c) 2026 Yaniv Golan. Full text in `tests/vendor/cowork-harness/LICENSE` |

They are used to check that the scenario and session this tool writes, and the result it reads, fit the formats the harness publishes. They are not part of the plugin and are not installed with it.

Each file listed here names its source inside it or next to it, and a test fails when a file that names such a source is missing from this list.

If code or data from another project is ever added, it will be listed here with its licence.

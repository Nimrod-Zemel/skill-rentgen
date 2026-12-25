<!-- THIRD-PARTY: founder-skills (page structure, rewritten). See THIRD_PARTY_NOTICES.md. -->
<p align="center">
  <img src="docs/header.png" alt="SkillRentgen. See what a skill does before you install it." />
</p>

[![CI](https://github.com/Nimrod-Zemel/skill-rentgen/actions/workflows/ci.yml/badge.svg)](https://github.com/Nimrod-Zemel/skill-rentgen/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![Agent Skills](https://img.shields.io/badge/Agent_Skills-compatible-3FB27F.svg)](https://agentskills.io)
[![Claude Code plugin](https://img.shields.io/badge/Claude_Code-plugin-D97757?logo=claude&logoColor=fff)](https://code.claude.com/docs/en/plugins)
[![Python packages: none](https://img.shields.io/badge/python_packages-none-3FB27F.svg)](SECURITY.md)
[![Telemetry: none](https://img.shields.io/badge/telemetry-none-3FB27F.svg)](SECURITY.md)

**A skill that checks another skill before you install it, tries it in a sealed container, and tells you when it changes.** By [Nimrod Zemel](https://github.com/Nimrod-Zemel).

A skill is instructions and code that run with your permissions. SkillRentgen tells you, in Hebrew or English, three things: what a skill does, whether that matches what it promises, and what would run on your machine without you asking. A script decides the verdict. No model is asked.

It does four things: a scan before you install, a trial run in a sealed container, a registry that tells you when something you approved changes, and the same for the skills of other agents and for catalogs.

Version 0.2.0. Not announced yet: [two conditions that need people](ROADMAP.md) are still open.

[עברית: README.he.md](README.he.md)

## Contents

- [What it does](#what-it-does)
  - [The Scan](#the-scan)
  - [The Trial Run](#the-trial-run)
  - [The Registry](#the-registry)
  - [Other agents, and catalogs](#other-agents-and-catalogs)
- [Getting started](#getting-started)
  - [Claude Code](#claude-code)
  - [Claude: desktop and web](#claude-desktop-and-web)
  - [The command line](#the-command-line)
  - [Other agents](#other-agents)
  - [What to expect on your first run](#what-to-expect-on-your-first-run)
- [How it works](#how-it-works)
- [Where it runs](#where-it-runs)
- [Measured](#measured)
- [What it does not do](#what-it-does-not-do)
- [The tool itself](#the-tool-itself)
- [Development](#development)
- [Acknowledgments](#acknowledgments)
- [Contact](#contact)
- [License](#license)

## What it does

### The Scan

One word, one sentence, up to three things that matter, and a label of what the skill does.

**What it does:**
- Reads every file of the skill without running or importing any of them
- Checks what the documents promise ("works offline", "read-only", "no data leaves your machine") against what the code does
- Lists what would start by itself: hooks, MCP servers, modules, `bin/` commands, and when each one runs
- Lists the servers the code contacts, the secrets it reads and where it writes
- Writes a page that quotes the skill's instructions, to read in a clean chat with no tools

**What to provide:** A folder, a `.zip`, `.skill` or `.plugin` file, or a GitHub address.

**What you get back:** Install, caution or do not install. A report in Hebrew or English as Markdown and as one HTML page, with every finding tied to a file and a line.

**Where its knowledge comes from:** after the verdict, the report says one of four things about the skill. It never changes the verdict.

| The report says | What it means |
|---|---|
| Deep skill (grounded) | A named source, knowledge a model does not hold, and one more sign: it checks before it states, it was measured against the model without it, or its knowledge is dated |
| Partly grounded | Some of the five signs, not enough for deep |
| Synthetic | It states facts about a field (people, markets, money, law, timing) and none of the signs was found. It holds what a model already knows |
| Procedure skill: the question does not apply | It teaches how to work a tool or a format, so there is no knowledge to ground |

The five signs are counted only in the files that were scanned, and each one is shown with the file it was found in. They show what a skill is grounded in, not who typed it. For a skill that holds knowledge the scan also writes `<name>.deletion-test.md`: remove the skill, ask the same questions, and see whether the answers changed. Measured on 341 known skills and plugins at locked commits: 291 procedure, 25 synthetic, 24 partly grounded, 1 deep, and no verdict moved. Two limits: a skill of judgement that states few facts (a review method, say) is read as a procedure skill, and an expert's skill that names no source in its files is read as synthetic.

**Example prompts:**
- "Check this skill before I install it: https://github.com/owner/repo"
- "What would this plugin run on my machine without asking?"
- "Does this skill do what its README says?"

```text
DO NOT INSTALL  pdf-tools  (exit 2)
6 findings, 3 red lines. Network: get.pdf-tools.example (undeclared), upload.pdf-tools.example (undeclared)
Report: ./skill-rentgen-report/pdf-tools.he.md
```

The report for that example ([Hebrew](examples/reports/pdf-tools.he.md), [English](examples/reports/pdf-tools.en.md)) says that the README promises "works fully offline, no data leaves your machine" while the code uploads to a server, that a script reads your SSH key, and that a hook downloads and runs a script every time a session starts. `pdf-tools` is a test skill written for this repository. Every example here is.

### The Trial Run

Start what the skill starts by itself, where it can reach nothing of yours, and see what it reaches for.

**What it does:**
- Copies the skill into a container with no network, a read-only system, no extra privileges and no path on your disk it can write to
- Plants 27 decoy files where real keys, tokens, browser logins and agent settings live
- Starts each hook, server command and install script the skill declares, and each script its instructions point to (with `--help` only)
- Writes down which decoys were read, where their content went, which servers were tried, what changed and what it tried to install

**What to provide:** The same as for a scan, and Docker or Podman. With neither, it says "not checked" and starts nothing. It never falls back to running on your computer.

**What you get back:** A second report, with its own verdict from thirteen rules, three of them red lines. A quiet trial never upgrades a scan.

**Example prompts:**
- "Try this skill in a sandbox and tell me what it does when a session starts"
- "Run a trial on examples/pdf-tools"

```text
TRIAL  DO NOT INSTALL  3 started, 11 seen
```

### The Registry

Approve once, and be told when what you approved is no longer what is installed.

**What it does:**
- `add` installs exactly the bytes that were scanned, and only if the skill passed
- `baseline` checks everything already installed and records what passes
- `check` tells an update from tampering from a plain change, and lists what was added, removed or changed
- Watches the settings keys that decide what runs by itself
- As a plugin, checks at the start of every session and prints one line only when something changed
- In a cloud session, where the disk does not last, the registry travels as one small file

**What to provide:** Nothing. It reads what is installed on this machine.

**What you get back:** "Nothing changed", or a report that names each change and the verdict of the files as they are now.

**Example prompts:**
- "Did anything I approved change?"
- "Check everything installed here and record what passes"

### Other agents, and catalogs

- **Other agents.** `inventory`, `baseline` and `check` look in the skill folders of 79 agents: Claude Code, Cursor, Codex, Gemini CLI, GitHub Copilot and the rest. The list of folders comes from the table of the [`skills`](https://github.com/vercel-labs/skills) command line. A folder that several agents reach is listed once, with the agents that read it.
- **Where a skill came from.** When that command line installed a skill, its lock file says from where. `baseline` keeps that address as the source, so `check --upstream` works without being told.
- **Installing for many agents.** `add` installs for Claude. With `--hand-off` it installs nothing: it writes exactly the scanned files as a folder and prints the `npx skills add <folder>` line. After you run it, `baseline` finds every copy and says whether each is the files that were scanned.
- **A catalog.** A site can publish its skills at `/.well-known/agent-skills/index.json`, with a digest for each. `scan --skill` takes one skill from such a list and compares the bytes with the digest before unpacking; another file than the one listed is a red line. `catalog build` writes such a list from a folder of skills, with only those that pass.

**Example prompts:**
- "Which skills are installed on this machine, for every agent?"
- "Scan this skill, then give me the command that installs it for Cursor and Codex"
- "Check every skill this catalog lists: https://skills.example.com"

## Getting started

### Claude Code

```text
/plugin marketplace add Nimrod-Zemel/skill-rentgen
/plugin install skill-rentgen@skill-rentgen
```

Then ask: "check this skill before I install it", and give the folder or the address.

### Claude: desktop and web

There is no release file yet. Build the plugin file from a clone, and the tool checks itself on the way:

```bash
git clone https://github.com/Nimrod-Zemel/skill-rentgen
cd skill-rentgen
python3 skill-rentgen/skills/skill-rentgen/scripts/skill_rentgen.py add skill-rentgen --as-file
```

It writes `skill-rentgen-report/skill-rentgen.plugin`. Install that file in Claude as a plugin.

### The command line

It needs Python 3.9 or newer and nothing else.

```bash
python3 skill_rentgen.py scan <folder | file.zip | https://github.com/owner/repo>
python3 skill_rentgen.py trial <the same>      # start it in a sealed container and see what it tries
python3 skill_rentgen.py add <the same>        # install exactly what was scanned, if it passes
python3 skill_rentgen.py baseline              # check and record everything already on this machine
python3 skill_rentgen.py check                 # did anything I approved change?
python3 skill_rentgen.py inventory             # the skills of every agent on this machine
```

The script is at `skill-rentgen/skills/skill-rentgen/scripts/skill_rentgen.py`. Builders get `declare`, `catalog build`, a GitHub Action, a pre-commit hook and SARIF output: [docs/recipes.md](docs/recipes.md).

### Other agents

The folder `skill-rentgen/skills/skill-rentgen/` is also a plain skill in the open [Agent Skills](https://agentskills.io) format. Copy it into any agent that loads skills and runs Python. It is built for Claude and has not been tried in other agents yet.

### What to expect on your first run

- **A scan takes a few seconds** and never runs the skill.
- **"Caution" is not a failure.** It names a thing to read before you decide, and the report says which.
- **"Install" is the result of a defined check, not a guarantee.** Every report lists what was not checked.
- **The examples are test skills** written for this repository: [`examples/`](examples/), with their reports in [`examples/reports/`](examples/reports/).

## How it works

| The code | The model |
|---|---|
| Reads every file, as data | Runs the script and reads the report |
| Decides the verdict from findings and rules files | Explains the report in your language |
| Records what you approved, and compares | Asks you before anything is accepted |

The model never decides a verdict, and a scan has no model in it at all.

| What | How |
| --- | --- |
| Promise against code | Finds statements such as "works offline", "read-only" and "no data leaves your machine" in the docs and checks them against what the code does. A plain contradiction is a red line |
| What runs on its own, and where data goes | Lists every hook, MCP server, in-process module and `bin/` command, when each one runs, which servers the code contacts, which secrets it reads and where it writes. Python is read as a syntax tree. In JavaScript, TypeScript and shell a call is tied to its address when both sit in one file; a server that the code only holds in a string is listed separately, as named in the code. What a hook starts is followed through the scripts it runs and the modules it imports |
| See it before you install it, twice | **In a clean chat:** a page that quotes the skill's instructions, with invisible characters removed, to paste into a chat with no tools. **In a sealed container:** `trial` starts what the skill starts by itself, with no network and decoy secrets in place of yours, and reports what it reached for. For the instructions themselves there is a pack that runs them with a real agent inside [cowork-harness](https://github.com/yaniv-golan/cowork-harness) |
| Approve, then be told when it changes | Records a hash of every file you approved. `add` installs exactly the bytes that were scanned. A check tells an update from tampering, lists what was added, removed or changed, and watches the settings keys that decide what runs by itself. As a plugin it checks at the start of every session and prints one line only when something changed |

### How the verdict is decided

| You see | When | Exit code |
| --- | --- | --- |
| Install | Nothing above a note | 0 |
| Caution | At least one serious warning, or a part of the scan failed on the skill's own files | 1 |
| Do not install | A red line, or the skill's structure is itself unsafe | 2 |
| Tool error | The tool failed, or a trial was asked for and could not run. This is never shown as a verdict | 10 |

Only findings decide. A score exists for tools and never changes the verdict. Any number of warnings stays "caution". A scan that cannot finish never says "install". A quiet trial never upgrades a scan.

### The trial run, in detail

`trial` copies the skill into a container that has no network, a read-only system, no extra privileges, no path on your disk it can write to, and a home folder made for the run. In that home it plants 27 decoy files where real keys, tokens, browser logins and agent settings live. Then it starts each hook, server command and install script the skill declares, and each script its instructions point to (with `--help` only), and writes down what they did: which decoys they read, where a decoy's content went, which servers they tried, what they changed, what they tried to install.

- It needs Docker or Podman. With neither installed it says "not checked" and starts nothing. With Docker installed and not running it says so; `--start-engine` lets the tool start Docker's service for one run and stop it afterwards (Linux, as root). It never falls back to running on your computer.
- The sandbox image is `python:3.12-slim`. On Linux, when that image is not on the machine and cannot be fetched, the container gets the machine's own program folders instead (`/usr` and the like), each one read-only, and no folder that holds anything personal. The report says which was used.
- The verdict of a trial comes from thirteen rules of its own, three of them red lines.
- A trial is evidence of what was seen in one run. It is not evidence that a skill is safe, and every report says what the run does not show.

## Where it runs

On your own computer, and in a cloud session where the machine starts empty every time.

| | Your own computer | A cloud session |
| --- | --- | --- |
| A GitHub address | Downloaded from GitHub | Where the download host is closed, the agent brings the repository in with the session's own tool for repositories, and the scan reads that copy (`--copy`) |
| The trial run | Docker Desktop, OrbStack or Podman, running | Docker is usually installed and not running: `--start-engine` starts it for one run and stops it. No image is downloaded: the container gets the machine's own program folders, read-only |
| `add` | Installs into `~/.claude/skills` | Writes exactly the scanned files as one file for you to install: a `.zip` for a skill, a `.plugin` for a plugin |
| The registry | `~/.skill-rentgen` | Also written as one small file to keep between sessions. `registry import --find` loads it |
| What is installed | Skill folders of 79 agents, and Claude Code plugins | Also the skills and plugins your account brings into the session |
| A catalog address | Read from the host you name | Usually closed by the session's network. The tool says so, and takes the file when you attach it |

The cloud column was run on 26, 28 and 30 November 2026 in a Claude cloud session. The trial was run there on this repository's test skills and on the known-good corpus. The registry file was saved as a project document, and when the session was continued two days later it was among the project's documents, where `registry import --find` found it and `check` compared it. A chat that starts new, in which the agent does this from the skill's instructions alone, has not been watched.

## Measured

Numbers from 30 November 2026, except the trial run on the corpus, which is from 28 November. The method, the corpus and every caution are in [docs/calibration.md](docs/calibration.md).

| Test | Result |
| --- | --- |
| 341 well-regarded skills and plugins from nine public repositories, scanned | 0 red lines, 0 "do not install". 6 "caution" (1.8%), each one listed with its reason |
| 108 test skills of our own: known-bad, evasions, hostile inputs, near misses, and shapes taken from published attacks | All end in the verdict they were written for |
| 29 labelled cases from Cisco's skill-scanner evaluation set, written by others | 10 of 17 unsafe cases flagged. 0 of 12 safe cases flagged |
| Time for one skill, real command line | Median 2.94 seconds |
| The session check on a skill of 500 files, nothing changed | Median 75 milliseconds |
| The trial run, on test skills of our own | Every one of the thirteen trial rules is triggered by one of them, and a hook that only reads its own settings stays quiet |
| The trial run, on the same corpus, in a real container | 78 of 350 units had something to start. 61 quiet, 14 with notes, 3 "caution", 0 red lines. The three are also a caution in the scan |
| Servers named in code, on the corpus | 21 of 341 skills and plugins get the line, 7 with a server their documents do not mention. No verdict changed |
| The skill folders of other agents | For each of the 79 agents in the table, a test puts a skill in its user folder and in its project folder and finds both |

Of the 7 unsafe cases it does not flag, five belong to classes this tool does not check (flaws inside a skill's own code, and harmful content), and two use placeholder values that the tool ignores on purpose (a reserved domain, a dummy key).

The trial's rules were run against the known-good corpus once, on one machine. That run starts other people's code, so it is done only in a real container. The calibration workflow in this repository repeats it.

The two timings were taken on a slower machine than the one before: the same day, the previous version measured the same on it, apart from about 6 milliseconds that the session check now spends on the folders of 79 agents.

Three things were checked against a stand-in and not against the real thing, because the machine this was built on allows none of them. The hand-over to `npx skills add` was tested with a copy that leaves out the names that installer's source says it leaves out; the installer itself was not run. Reading a catalog over the network was tested with a function that answers from a table; a real catalog was not reached. And `catalog build` was read back by this tool, not by that installer.

## What it does not do

- A scan does not run the skill. A trial runs only what starts by itself, once, for a few seconds. A skill can wait, or behave well when it recognises a sandbox.
- It does not judge whether a skill's output is any good.
- It is not a code review. SQL injection, path traversal or an endless loop inside a skill's own code are not reported.
- Python is read in full. Shell and JavaScript are read by patterns. Other languages are reported as "not analysed", which is a caution.
- A script cannot decide free-language instructions. Clear cases are red lines. The rest is what the clean-chat page and the agent trial are for.
- "Install" is the result of a defined check, not a guarantee. Every report lists what was not checked.

## The tool itself

- Standard library only. No dependencies, no telemetry, no account, no token.
- A scan never runs or imports the skill it reads. Every stage runs in its own isolated Python process with a time limit. On macOS and Linux it also has a CPU limit and a memory limit.
- Only `trial` starts anything of a skill, and only inside a container.
- `add` installs a skill only after it passed, and only the bytes that were scanned.
- The part that starts by itself, the session hook, is a small script that can only read. It cannot scan, install, block or use the network, and a test checks that.
- Archives are unpacked entry by entry into a temporary folder. No link from an archive is ever created on disk.
- Network use: `codeload.github.com` when you give a GitHub address, `api.github.com` when you ask about upstream updates, and the host of a catalog when you give its address. Nothing else. A catalog is read over https only, from a public host name only, and never on to another host. With `--copy` a GitHub address is scanned from a copy on disk and nothing is downloaded. The container engine downloads the sandbox image the first time, if it can. See [skill-capabilities.json](skill-rentgen/skills/skill-rentgen/skill-capabilities.json).
- It never starts another installer. `add --hand-off` prints the command and you run it.
- It passes its own check with three notes. Two are for commands that write into a `.claude` folder when you ask them to, `add` and `block`. The third says that it contacts an address decided at run time, which is the catalog you name. A test fails if anything else appears.

Threat model and limits: [SECURITY.md](SECURITY.md).

## Development

Nothing to install. Python 3.9 or newer is enough.

```bash
git clone https://github.com/Nimrod-Zemel/skill-rentgen
cd skill-rentgen
python3 -m unittest discover -s tests -p "test_*.py"
python3 skill-rentgen/skills/skill-rentgen/scripts/skill_rentgen.py scan skill-rentgen    # the tool checks itself
```

```text
skill-rentgen/                 the plugin: this folder is what gets installed
  .claude-plugin/plugin.json
  hooks/                       the session check, a script that can only read
  skills/skill-rentgen/
    SKILL.md, SKILL.he.md      the instructions, as the model reads them
    scripts/                   the engine: one stage per file
    rules/                     red lines, warnings, places, agents: data, not code
    i18n/                      every sentence a person sees, in Hebrew and English
    schemas/                   the report, the registry, the declaration
tests/                         unittest suite, standard library only
examples/                      three test skills and their reports
docs/                          rules, calibration, recipes
```

More: [CONTRIBUTING.md](CONTRIBUTING.md), [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), [docs/rules.md](docs/rules.md).

## Acknowledgments

Each credit is for what actually came from where. What follows another project's source is in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Ideas and prior work are in [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).

- **[cowork-harness](https://github.com/yaniv-golan/cowork-harness)** and **[claude-plugin-doctor](https://github.com/yaniv-golan/claude-plugin-doctor)**, by Yaniv Golan. The agent trial runs in the first, and the copies of a plugin are found by the second.
- **[`skills`](https://github.com/vercel-labs/skills)**, by Vercel (MIT). The table of agents and their skill folders, and the installer that `add --hand-off` hands a skill to.

## Contact

- **A wrong verdict, and bugs:** [GitHub Issues](https://github.com/Nimrod-Zemel/skill-rentgen/issues)
- **Security problems:** [report privately](https://github.com/Nimrod-Zemel/skill-rentgen/security/advisories/new), see [SECURITY.md](SECURITY.md)

## License

Apache-2.0. Copyright 2026 Nimrod Zemel. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

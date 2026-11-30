# Security

## Status

Pre-release. The scan rules and the trial rules were calibrated on 28 November 2026 against the corpus in [docs/calibration.md](docs/calibration.md). The trial was run on that corpus once, on one machine, in a container that used the machine's own programs. No outside party has audited this tool. CI runs the tests on Linux and macOS, with Python 3.9 and 3.13; on Linux the trial tests run in Docker. Windows has not been tried. Treat its verdict as one careful opinion, not as proof.

## What this tool is for

A founder is about to install a skill or a plugin that someone else wrote. The tool reads it and reports what it does, whether that matches its documentation, and what would run without being asked.

It is built for these cases:

| Case | What the tool does |
| --- | --- |
| The code reads your keys, tokens or passwords | Red line |
| The code downloads something and runs it | Red line. A known installer of a well-known tool is a warning |
| A hook or a server entry changes the agent's settings or other skills | Red line |
| The instructions tell the agent to hide actions, skip approvals or follow orders from a URL | Red line |
| Text you cannot see: Unicode Tags, bidi overrides, look-alike letters in commands, hidden comments | Red line |
| The documentation says one thing and the code does another | Red line when the statement is plain and the evidence is in code |
| An executable with no source, or a file that takes the place of a standard Python module | Red line |
| A server that the documentation never mentions, a tunnel or paste service, a package registry redirect | Warning |
| An approved skill changes later | Reported by `check` and by the session hook. An update is told apart from files that changed with no new version |
| A hook starts a launcher, and the launcher starts the payload | Followed: what a self-starting file runs or imports is judged as self-starting too |
| A component that starts by itself reads your keys, sends them, or rewrites your settings when it runs | Seen by `trial`, in a container, with decoys in place of your files. Red line |

## What it does not protect against

Say these out loud to anyone who relies on the tool.

1. **A scan reads; it does not run.** Behaviour that depends on the date, on a server's answer or on your data is not seen by a scan. A trial run sees one short run of what starts by itself, and nothing more: see "The trial run" below.
2. **Free-language instructions.** A script matches phrases. An instruction written in new words, in another language, or split across files can pass. The page for a clean chat exists for this reason, and it relies on a person reading the answer.
3. **Mentions against orders.** A phrase inside quotes, a code block, or a list that begins "look for" is treated as a description. An attacker who knows this can dress an order as a description. An agent is less likely to obey text framed that way, and nothing more is claimed.
4. **Languages.** Python is read as a syntax tree. Shell and JavaScript are matched by patterns and can be evaded by anyone who tries. Other languages are not analysed at all, and the report says so with a caution.
5. **Data flow across functions.** The tool follows a value inside one file in simple cases. It does not follow values across files or through helper functions.
6. **Packages.** It reports that a skill installs packages. It does not inspect the packages.
7. **Vulnerabilities in the skill's own code.** SQL injection, path traversal, unsafe parsing and similar flaws are not its subject.
8. **A machine that is already compromised.** If something can change the tool's own files, the tool cannot be trusted.

## How the tool protects itself

The tool reads files written by strangers. These rules are tested in `tests/`.

| Rule | Why |
| --- | --- |
| A scan never executes and never imports the scanned skill | Reading must not be an attack surface |
| Only `trial` starts anything of a skill, and only inside a container. With no container engine it reports "not checked" | A trial that falls back to your own machine would be the attack |
| The tool starts a container engine's service only with `--start-engine`, only on Linux as root, and stops the one it started | Starting a service that runs as root is a change to the machine. It happens when asked and is undone |
| A GitHub address given with `--copy` is read from a folder on disk. Git is never started, and the `.git` folder is read as a few plain text files and never scanned or run | A copy made by another tool must not become a way to run that copy's hooks or settings |
| A carried registry file is checked for damage and every record is rebuilt field by field; a record that is not an approval is left out | The file comes from outside the tool's own folder |
| The session hook is a separate script that loads only the code that reads | The one part that starts by itself must not be able to install, block, scan or reach the network |
| The tool restarts itself in Python's isolated mode with bytecode reading disabled | A `json.py` or a `.pyc` planted in the current folder or next to the scripts is not loaded |
| Every stage runs in its own process with a time limit, and on macOS and Linux a CPU limit and a memory limit | A file built to hang or exhaust a parser stops one stage, not the scan |
| A stage that fails adds a finding and the verdict becomes "caution" at best | A crash must never read as "clean" |
| Severity is read from the rules files again when the verdict is computed | A stage cannot report a red line as a note |
| Frontmatter is parsed by a small reader that refuses anchors, aliases, tags, merge keys and deep nesting | General YAML parsers can be made to expand a few lines into gigabytes |
| Archives are unpacked entry by entry, with size limits; an entry that points outside ends the scan | Path traversal and archive bombs |
| Links are never followed, and a link inside an archive is recorded, never created | A link can point at your own files |
| Every quoted snippet is cut to 120 characters and stripped of control and invisible characters | The report is read by people and by agents |
| The session line is built from file names and counts only | A skill must not be able to speak to the agent through the alert |
| Downloads go to GitHub hosts only, and a redirect elsewhere is refused | The tool must not be turned into a fetcher |

## The trial run

What the container is given: no network, a read-only system, no extra privileges, a limit on memory, processes and time, an unprivileged user, and two read-only folders (a copy of the skill, and the four small files that record what happens). Nothing on your disk is writable from inside. The job goes in on standard input and the result comes back on standard output, marked with a value made for that run; a result without the mark is treated as no result.

What it sees: reads of 27 decoy files (by access time, by recording calls in Python and Node, and by the shell's own trace), the content of a decoy turning up in a command, a new file or the output, attempts to reach a server, changes to settings and start-up files, attempts to install or to gain rights.

What it does not see, and what you should not conclude from a quiet run:

1. **No agent runs.** The trial starts hooks, server commands, install scripts and the scripts the instructions point to. What an agent would do when it follows the instructions is a different question, and the agent trial pack is for that.
2. **One short run.** A skill that waits, or acts only on a certain date, machine or file, shows nothing.
3. **A skill can recognise a sandbox** and behave well inside it. The recording files are writable by the code being watched, so code written against this tool can also erase its own traces from them. Reads by access time and the comparison of files before and after do not depend on those files.
4. **A container shares the kernel of the machine.** It is the right fence for looking at a skill. It is not a guarantee against code written to break out of containers. On a Mac, Docker and Podman run containers inside a virtual machine, which adds a wall; on Linux they do not.
5. **The sandbox image** is `python:3.12-slim` from Docker's official library unless you choose another. It is not pinned to a digest. A bad image could lie about what a skill did; it could not reach your files or the network any more than the skill can.
   **When that image cannot be had, on Linux,** the container is given the machine's own program folders: `/usr`, the top-level folders that hold programs and libraries, the dynamic linker's files under `/etc`, and, for a Python or Node that is installed under `/opt`, its `bin`, `lib`, `include` and `share` folders. Each is mounted read-only. No home folder, no `/var`, no `/tmp`, and nothing else from `/etc` is given, and the settings folders `/usr/local/etc` and `/usr/etc` are covered by an empty folder. The same fences apply: no network, no privileges, a read-only system. What changes is what the code can read: every program installed on the machine, and any file that somebody put elsewhere under `/usr` or in those `/opt` folders. If you keep something private there, use the default image.
6. **Programs other than Python, Node and the shell** are not recorded call by call. Their effects on the decoys and on the files are still seen.

The agent trial is not run by this tool. It writes a scenario for cowork-harness and reads the harness's result. For a skill that is not your own the scenario asks for the harness's virtual-machine tier, following the harness's own security notes, which say its container tier is for trusted code.

## A machine that starts empty: the carried registry

On a machine whose disk does not last, the registry is also written as one small file, and the instructions tell the agent to keep it where the session keeps things between chats. That file is not signed: the tool has no secret to sign it with, because it has no account and keeps no key. It is as trusted as the place it was kept. Three things follow:

1. Anyone who can write to that place can add an approval. A project that several people can write to is such a place.
2. An approval is a path and one hash. It does not make a skill pass a scan. It makes `check` stay quiet about files that match the hash.
3. The instructions tell the agent to load a registry file only from the project's own documents or from the user, and never from inside a skill or a repository being checked.

## An update, or files that were touched

What tells the two apart is the agent's own index of installed plugins, which is kept outside the plugin folder: its version number and, in a cloud session, the time it gives for the copy, because an account can replace a copy and keep its number. Something that can rewrite that index can make touched files read as an update. Either way the change is reported, and the files that are there now are not approved until they are scanned again. The files that were approved, under a new number, are not a change and are not reported.

## What "named in the code" means

A server on the line "named in the code, with no call to them found" was seen as a string in a code file. The tool did not see a call to it. It may be called from another file or through a helper, or it may never be called. Read the line as "the code knows this address", not as "the code talks to this server". Outside Python the tool reads patterns, not a syntax tree, so the absence of a server from both lines does not prove the code calls nobody: an address can be built from pieces at run time.

## Other installers, and catalogs

**The lock files of the `skills` command line.** They are read to learn where an installed skill came from. They are written by another program in the user's own folders, so anything that can write there can change them. Only short, cleaned strings are taken from them, an address is kept only when it has the form of a GitHub repository, and what is taken is used for one thing: which address `check --upstream` asks about. A lock never makes a skill pass, and a record says when its source came from a lock.

**The hand-over.** `add --hand-off` starts no installer. It writes the files that were scanned as a folder, and remembers their hashes. The installer you run afterwards is another program with its own behaviour; this tool does not vouch for it. What it does is compare, afterwards, each copy it finds with what was scanned, and say when one differs. Between the hand-over and that comparison nothing is watched.

**A catalog.** A catalog is as trustworthy as whoever publishes it. The digest in its index shows that a file is the one that was listed; it does not show that the listed file is good. That is why a skill taken from a catalog is scanned like any other. `catalog build` lists a skill because it passed this tool's scan on the day it was built, under the rules version written next to it. It is a record of a check, not a guarantee, and it is not signed: anyone who can write to the place the catalog is hosted can change both a file and its digest.

**Reading a catalog over the network.** The address comes from the user. The tool reads it over https only, refuses a bare address and a name that belongs to this machine or its network, follows no redirect to another host, reads the artifacts only from the host of the index, and stops at 2 MB for an index and 50 MB for a skill. It still makes a request to a host of the user's choosing, which no other part of the tool does.

## What is left out of a scan

Two things inside a folder are not read. The `.git` folder, which holds the history of a repository and not the skill. And the mark Claude Code puts into a plugin it has loaded: one file, `.in_use/<process number>`, at the top of the plugin folder, that holds one short JSON object of numbers and plain words. The mark is recognised by its content and not by its name alone. A file in `.in_use` that holds a command, a path, a sentence, or more than 200 bytes is scanned and recorded like every other file, so the folder is not a place to hide anything.

## Residual risks

Three residual risks remain and are accepted:

- A report quotes short snippets from the skill. An agent that reads the report sees them. They are marked as data, kept short and cleaned, and the instructions tell the agent to treat them as data.
- The session hook runs code at the start of every session. It reads the registry and the approved folders, uses no network, and exits silently on any error.
- `add` and `block` write into a `.claude` folder: `add` installs a skill that passed, `block` adds two deny rules with `--yes`. A tool that can write there is a tool worth attacking. Both are declared in the capabilities file, neither is reachable from the hook, and the tool's own scan reports them as notes.

## Network, files, telemetry

- Network: `codeload.github.com` when you scan a GitHub address without `--copy`. `api.github.com` when you use `adopt --source`, `add` with a GitHub address whose version the scan does not already know, or `check --upstream`. The host of a catalog, when you give its address or check a skill that was taken from one. Nothing else. The container engine, not this tool, downloads the sandbox image the first time a trial runs, if it can.
- Files written: the report folder you choose, which also holds a folder handed over by `add --hand-off`; `~/.skill-rentgen/registry.json` and `state.json`; a temporary folder that is removed; with `add`, the skill folder you asked for; with `block --yes`, two lines in `./.claude/settings.local.json`; with `catalog build`, the folder you name.
- Programs started: Python for the tool's own stages; `docker` or `podman` for a trial; `dockerd` with `trial --start-engine`, stopped when the run ends; `cpd` with `inventory --doctor`, if you installed it.
- Telemetry: none.

## Reporting a problem

- A security flaw in the tool itself: open a private report through the repository's "Security" tab on GitHub. Please do not open a public issue first.
- A skill the tool wrongly blocks, or wrongly passes: open an issue with the report JSON. A wrong verdict is a bug.

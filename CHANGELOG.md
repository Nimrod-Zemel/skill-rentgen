# Changelog

## 0.2.0, 25 December 2026

Where a skill's knowledge comes from:

- Every scan report now says one of four things after the verdict: deep skill (grounded), partly grounded, synthetic, or procedure skill.
- Synthetic: the skill states facts about a field and none of the five signs of grounding was found. Deep: a named source, knowledge a model does not hold, and one more sign.
- A skill that teaches how to work a tool or a format is a procedure skill, and the question does not apply to it.
- The class never changes a verdict or the score. If this part does not finish, the verdict stands and the class is "unknown".
- `<name>.deletion-test.md` for a skill that holds knowledge: remove the skill, ask the same questions, compare.
- The signs and thresholds are data in `rules/grounding.json`. The rules version is unchanged, so approved skills are not asked to be scanned again.
- Measured on 341 known skills and plugins at locked commits: 291 procedure, 25 synthetic, 24 partly grounded, 1 deep. No verdict moved.

## 0.1.0, 30 November 2026

First build.

Scan:

- `scan` for folders, `.zip` and `.skill` archives, `.tar.gz`, and GitHub addresses.
- Reports in Hebrew and English as Markdown and as a single HTML page, a JSON report, SARIF output, and a page for a clean chat.
- 83 scan rules, 17 of them red lines, and 13 trial rules, 3 of them red lines.
- What a hook starts is followed through the scripts it runs and the modules it imports, so a payload one file away from the hook is judged as something that starts by itself.
- Rules for the shapes seen in published attacks on skill registries: an encoded command in a prerequisite, a raw IP address, a password-protected archive, a required tool on a free-hosting site, download-then-run in two steps, browser and wallet files, a fake password dialog.
- Calibrated on known-good skills and plugins and checked against an outside evaluation set. See docs/calibration.md.

Trial:

- `trial`: starts what a skill starts by itself inside a container with no network, with decoy secrets, and reports what it reached for. Starts nothing when no container engine answers.
- `trial --agent-pack` and `trial --agent-result`: a pack for an agent trial in cowork-harness, and a reader for its result.

Install, approve, monitor:

- `add`, `baseline`, `adopt`, `check`, `list`, `notify`, `block`, `unblock`.
- A check tells an update from tampering, and watches the settings keys that decide what runs by itself.
- The session hook is a separate small script that can only read.
- `inventory`, with `--doctor` to include the plugin copies that claude-plugin-doctor finds.

A machine that starts empty every time (a cloud session):

- `scan`, `add` and `trial` take `--copy FOLDER` with a GitHub address: the repository is read from a copy already on disk and nothing is downloaded. The copy's origin and version are checked from its `.git` text files; git is never started.
- `trial --start-engine`: when Docker is installed and its service is not running, start it for one run and stop it afterwards. Linux, as root.
- A trial needs no image download on Linux: when the default image cannot be had, the container gets the machine's own program folders, each one read-only.
- `add` writes exactly the scanned files as one file instead of installing, and `add --as-file` does that anywhere.
- `registry export`, `registry import` and `registry where`: the registry as one small file to keep between sessions. `SKILL_RENTGEN_HOME` moves the registry folder.
- `inventory`, `baseline` and `check` also see the skills and plugins that an account brings into a cloud session.
- `check <name>` with a name that matches nothing is an error, not a quiet "nothing changed".

After the first runs on real skills (28 November):

- The label has a new line: servers that the code names in a string and that no call was tied to. In JavaScript and TypeScript a constant that holds an address is tied to the call that uses it in the same file, also through a template string.
- A throwaway collection service or a raw IP address that is only named in the code is caught by the same rules as one that is called.
- The trial was run on the known-good corpus in a real container. Three rules came out of it: SR-TR-011 (an installer where you can see it coming), SR-TR-012 (reading sensitive files that the documents say are read) and SR-TR-013 (opening a web page). A tool used to run local code is no longer counted as an installer.
- A capabilities file in another form no longer stops the scan. It is read as far as it can be and the report names the fields that are not lists.
- The output of a child process is no longer treated as the environment it was given.
- `docker run -e KEY=value image:tag` is read correctly when checking that an image is pinned.
- `add` on a machine that does not keep its disk writes a skill as a `.zip`, the form Claude's own upload takes.
- `registry import --find` looks for the kept file among the project's documents and the user's attachments, and nowhere else.
- Rules version 2026.11.2.

Other agents, and catalogs (30 November):

- `inventory`, `baseline` and `check` look in the skill folders of 79 agents. The folders are data, in `rules/agents.json`, transcribed from the table of the `skills` command line (vercel-labs/skills, MIT) and listed in THIRD_PARTY_NOTICES.md. A folder that several agents reach is listed once, with its readers, and "the same name twice" is said only when one agent reads both.
- The two lock files of the `skills` command line are read. `baseline` and `adopt` keep the address they give as the source of a skill, so `check --upstream` works with no `--source`. Where the project lock holds a content hash, a copy that no longer matches it is said.
- `add --hand-off`: nothing is installed. The scanned files are written as a folder for another installer, and the command for it is printed. `baseline` then compares every copy it finds with what was scanned.
- A catalog in the published discovery format. `scan`, `add` and `trial` take one skill from a catalog with `--skill`, from its https address, its folder or its `index.json`. The bytes are compared with the digest in the index before anything is unpacked; another file is a new red line, SR-IN-012. `catalog check` does this for every skill a catalog lists. `catalog build` writes a catalog from a folder of skills, with only those that pass and exactly the files that were scanned. `check --upstream` notices when a catalog lists another digest.
- A catalog address is read over https only, from a public host name only, and never on to another host.
- `skill-capabilities.json` has one form, the schema in this repository. A file in another form is still read as far as it can be; the report now also names a missing `schema_version` or `name`, and a bare `false` where a list belongs. `declare --check` says whether a file has the form.
- Claude Code marks every plugin it has loaded with a small file, `.in_use/<process number>`, whose name changes with each session. It was scanned and recorded as a file of the plugin, so `check` called every loaded plugin tampered with at the next session. The mark is now left out of the scan and of the record, and only when its content has exactly that shape; anything else in that folder is a file like any other. A record made by an earlier build still compares clean on a personal computer. A registry that was carried from a cloud session by an earlier build will report an installed plugin as changed once: approve it again with `adopt`.
- `scan`, `add` and `trial` read a `.plugin` file, the file a plugin travels as.
- An account can replace the copy of a plugin it brings into a cloud session and keep its version number. Its index also says when the copy was last updated; a record now keeps that time, so a replaced copy is reported as a new version and not as files somebody touched. The files that were approved, under a new number, are no longer reported at all, and the record follows the number. A record that has no time yet gets it at the next check that finds its files unchanged.
- The plugin has an icon and a display name.
- The tool's own check now gives three notes. The third says that it contacts an address decided at run time: the catalog you name.
- `version` also prints the rules version.
- Rules version 2026.11.3.

For builders:

- `declare`, `catalog build`, a GitHub Action, a pre-commit hook.

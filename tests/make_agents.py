#!/usr/bin/env python3
"""Write rules/agents.json from the agents table of the `skills` command line.

WHY: which agent keeps its skills in which folder is knowledge that the
`skills` project (vercel-labs/skills, MIT) maintains and this tool does not.
Its table is TypeScript. This script transcribes the four facts the
inventory needs (id, display name, project folder, user folder) into JSON,
and records the commit it read. It is run by hand when the table is to be
refreshed; the result is committed, and the tool itself never runs this.

Usage: python3 tests/make_agents.py <checkout of vercel-labs/skills> [--check]
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, os.pardir, "skill-rentgen", "skills", "skill-rentgen", "rules", "agents.json")
SOURCE_FILE = "src/agents.ts"

HOME_VAR = re.compile(
    r"^const (\w+) =\s*process\.env\.(\w+)\?\.trim\(\)\s*\|\|\s*(?:\(platform\(\) === 'win32'"
    r".*?:\s*)?join\(home, ((?:'[^']*'(?:, )?)+)\)\)?;", re.M | re.S)
ENTRY = re.compile(r"^  (?:'([a-z0-9-]+)'|([a-z0-9]+)): \{\n(.*?)^  \},$", re.M | re.S)
FIELD = r"^    %s:\s*(.*?),\n    (?=\w|//)"
JOIN = re.compile(r"^join\((\w+), ((?:'[^']*'(?:,\s*)?)+)\)$")


def _parts(text):
    return "/".join(re.findall(r"'([^']*)'", text))


def _commit(checkout):
    """The commit of a checkout, read from its .git text files (git is not run)."""
    git = os.path.join(checkout, ".git")
    with open(os.path.join(git, "HEAD"), encoding="utf-8") as handle:
        head = handle.read().strip()
    if not head.startswith("ref: "):
        return head
    ref = head[5:]
    loose = os.path.join(git, ref)
    if os.path.isfile(loose):
        with open(loose, encoding="utf-8") as handle:
            return handle.read().strip()
    with open(os.path.join(git, "packed-refs"), encoding="utf-8") as handle:
        for line in handle:
            if line.strip().endswith(" " + ref):
                return line.split()[0]
    raise SystemExit("cannot tell the commit of " + checkout)


def read_table(checkout):
    with open(os.path.join(checkout, SOURCE_FILE), encoding="utf-8") as handle:
        text = handle.read()
    homes = {"configHome": ("XDG_CONFIG_HOME", ".config")}
    for name, env, parts in HOME_VAR.findall(text):
        homes[name] = (env, _parts(parts))
    body = text[text.index("export const agents"):]
    agents, problems = [], []
    for quoted, bare, block in ENTRY.findall(body):
        agent_id = quoted or bare

        def field(name, block=block):
            found = re.search(FIELD % name, block, re.M | re.S)
            return re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", found.group(1))).strip() if found else None

        name, project, user = field("displayName"), field("skillsDir"), field("globalSkillsDir")
        if not (name and project and user):
            problems.append("%s: a field is missing" % agent_id)
            continue
        entry = {"id": agent_id, "name": name.strip("'"), "project": project.strip("'"), "user": []}
        joined = JOIN.match(user)
        if user == "undefined":
            pass
        elif user == "getOpenClawGlobalSkillsDir()":
            # The first of three homes that exists; an inventory reads all three.
            entry["user"] = ["~/.openclaw/skills", "~/.clawdbot/skills", "~/.moltbot/skills"]
        elif joined and joined.group(1) == "home":
            entry["user"] = ["~/" + _parts(joined.group(2))]
        elif joined and joined.group(1) in homes:
            env, default = homes[joined.group(1)]
            rest = _parts(joined.group(2))
            entry["user"] = [{"env": env, "path": rest, "else": "~/%s/%s" % (default, rest)}]
        else:
            problems.append("%s: cannot read %s" % (agent_id, user))
            continue
        agents.append(entry)
    count = len(re.findall(r"^    displayName:", body, re.M))
    if count != len(agents):
        problems.append("the file has %d agents, %d were read" % (count, len(agents)))
    if problems:
        raise SystemExit("make_agents: " + "; ".join(problems))
    return sorted(agents, key=lambda item: item["id"])


def build(checkout):
    return {
        "schema_version": "1.0",
        "note": "Where each agent keeps its skills. Data only: the inventory reads this list "
                "and nothing here is run.",
        "source": {
            "project": "vercel-labs/skills",
            "url": "https://github.com/vercel-labs/skills",
            "commit": _commit(checkout),
            "file": SOURCE_FILE,
            "licence": "MIT",
            "copyright": "Copyright (c) 2026 Vercel, Inc.",
            "licence_text": "licenses/vercel-labs-skills.txt",
            "changes": "Transcribed to JSON by tests/make_agents.py: the id, the display name, "
                       "the project folder and the user folder of each agent. The detection "
                       "code, the prompt settings and the Windows-only branches are left out.",
        },
        "agents": read_table(checkout),
    }


def main(argv):
    if not argv or argv[0].startswith("-"):
        raise SystemExit(__doc__.strip().splitlines()[-1])
    data = build(argv[0])
    text = json.dumps(data, ensure_ascii=True, indent=1, sort_keys=False) + "\n"
    if "--check" in argv:
        with open(OUT, encoding="utf-8") as handle:
            same = handle.read() == text
        print("agents.json is %s (%d agents, commit %s)"
              % ("up to date" if same else "DIFFERENT", len(data["agents"]),
                 data["source"]["commit"][:7]))
        return 0 if same else 1
    with open(OUT, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print("wrote %s: %d agents from commit %s" % (os.path.relpath(OUT), len(data["agents"]),
                                                  data["source"]["commit"][:7]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

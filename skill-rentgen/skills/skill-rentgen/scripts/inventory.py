"""What is installed on this machine. Reads only.

WHY: you cannot watch what you cannot list. This module finds the skill
folders and the installed plugins of the agents this tool knows, and
nothing else. It opens index files and lists folders. It never opens a
file of a skill and never writes.

The places come from two rules files. rules/places.json holds the places
of Claude and of a cloud session, where the skills and plugins of the
account are copied in when the session starts. rules/agents.json holds the
skill folders of every other agent; it is transcribed from the table of
the `skills` command line (see the `source` key in that file).

The lock files that the `skills` command line keeps are index files too:
they say where an installed skill came from. They are read as data, and a
line that does not look right is skipped.

Follows the source of vercel-labs/skills (MIT, Copyright (c) 2026 Vercel,
Inc.), src/sanitize.ts at commit 2816232: folder_name() is the rule by
which that command line turns the name of a skill into the name of its
folder, rewritten in Python so that a line of its lock file can be matched
with a folder. See THIRD_PARTY_NOTICES.md.
"""
from __future__ import annotations

import os
import re

from common import STAMP, clean_snippet, load_json, rule_file

LOCK_CAP = 4 * 1024 * 1024
_REPO = re.compile(r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
_GITHUB_URL = re.compile(r"^(?:https://github\.com/|git@github\.com:)"
                         r"([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100}?)(?:\.git)?/?$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_HASH = re.compile(r"^[0-9a-f]{64}$")


def _resolve(spec, cwd=None, environ=None):
    """One folder from a rules file as a path. A string starts with `~/`
    (the home folder) or `./` (the folder the tool runs in). An object
    {"env", "path", "else"} is $env/path when that variable is set, and the
    `else` path when it is not."""
    environ = os.environ if environ is None else environ
    if isinstance(spec, dict):
        base = (environ.get(str(spec.get("env") or "")) or "").strip()
        if base and os.path.isabs(base):
            return os.path.join(base, str(spec.get("path") or ""))
        spec = spec.get("else")
    if not isinstance(spec, str) or not spec:
        return None
    if spec.startswith("~/"):
        return os.path.join(os.path.expanduser("~"), spec[2:])
    if spec.startswith("./"):
        return os.path.join(cwd or os.getcwd(), spec[2:])
    return spec


def _expand(pattern, cwd=None, environ=None):
    """A path from the places file as real folders. One trailing `/*` means
    every folder directly inside."""
    each = isinstance(pattern, str) and pattern.endswith("/*")
    path = _resolve(pattern[:-2] if each else pattern, cwd, environ)
    if path is None:
        return []
    if not each:
        return [path]
    try:
        names = sorted(os.listdir(path))
    except OSError:
        return []
    return [os.path.join(path, name) for name in names
            if not name.startswith(".") and os.path.isdir(os.path.join(path, name))]


def skill_places(cwd=None, environ=None):
    """Every folder in which a known agent keeps skills, each once:
    [{"path", "where", "agents", "strict"}]. `strict` means a folder inside
    counts as a skill only when it holds a SKILL.md: a project folder that
    is simply called `skills` may hold anything."""
    places, order = {}, []

    def note(path, where, agent, strict):
        if not path:
            return
        key = os.path.realpath(path)
        if key not in places:
            places[key] = {"path": path, "where": where, "agents": set(), "strict": strict}
            order.append(key)
        place = places[key]
        place["strict"] = place["strict"] and strict
        if agent:
            place["agents"].add(agent)

    for place in rule_file("places.json").get("skill_folders", []):
        for folder in _expand(place["path"], cwd, environ):
            note(folder, place["where"], place.get("agent", ""), False)
    for agent in rule_file("agents.json").get("agents", []):
        for spec in agent.get("user", []):
            note(_resolve(spec, cwd, environ), "user", agent["id"], True)
        note(_resolve("./" + agent["project"], cwd, environ), "project", agent["id"], True)
    return [dict(places[key], agents=sorted(places[key]["agents"])) for key in order]


# ------------------------------------------- the lock files of `skills`

def folder_name(name):
    """The folder under which the `skills` command line installs a skill of
    this name: lower case, every other run of characters a hyphen."""
    plain = re.sub(r"[^a-z0-9._]+", "-", str(name).lower())
    return re.sub(r"^[.-]+|[.-]+$", "", plain)[:255] or "unnamed-skill"


def _text(value, limit=200):
    return clean_snippet(value, limit) if isinstance(value, str) else ""


def _lock_entry(entry, hash_key, lock_file):
    """One line of a lock file, as far as it can be trusted to be shown:
    short clean strings, a GitHub address only when it has that form."""
    if not isinstance(entry, dict):
        return None
    kind, source = _text(entry.get("sourceType"), 40), _text(entry.get("source"))
    url = ""
    if kind == "github" and _REPO.match(source):
        url = "https://github.com/" + source
    match = _GITHUB_URL.match(entry.get("sourceUrl")) if isinstance(entry.get("sourceUrl"), str) else None
    if match and (not url or kind != "github"):
        url = "https://github.com/%s/%s" % match.groups()
    commit = entry.get("commit")
    digest = entry.get(hash_key) if hash_key else None
    return {"type": kind, "source": source, "url": url,
            "ref": _text(entry.get("ref"), 100),
            "commit": commit if isinstance(commit, str) and _COMMIT.match(commit) else "",
            "path": _text(entry.get("skillPath")),
            "hash": digest if isinstance(digest, str) and _HASH.match(digest) else "",
            "file": lock_file}


def skill_locks(cwd=None, environ=None):
    """What the lock files of the `skills` command line say about installed
    skills: {(where, folder name): entry}. A missing, damaged, oversized or
    older file gives nothing."""
    found = {}
    for place in rule_file("places.json").get("skill_locks", []):
        path = _resolve(place.get("path"), cwd, environ)
        try:
            if not path or os.path.getsize(path) > LOCK_CAP:
                continue
            data = load_json(path)
        except (OSError, ValueError, RecursionError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("skills"), dict):
            continue
        version = data.get("version")
        if not isinstance(version, int) or isinstance(version, bool) \
                or version < place.get("min_version", 1):
            continue
        hash_key = place.get("hash") if version >= place.get("hash_from", 1) else None
        for name, entry in sorted(data["skills"].items())[:5000]:
            cleaned = _lock_entry(entry, hash_key, os.path.realpath(path))
            if cleaned:
                found[(place["where"], folder_name(name))] = cleaned
    return found


# ----------------------------------------------------------- plugins

def account_plugins():
    """Plugins that a cloud session copied in for this account:
    {"name@marketplace": {"path", "version", "name", "stamp"}}. The folder of
    a plugin is named <name>~g<generation>; its index says the version and
    when that copy was last updated. A copy the account replaced can keep
    its version number, so the time is kept next to it."""
    found = {}
    for place in rule_file("places.json").get("plugin_folders", []):
        for folder in _expand(place["path"]):
            listed = {}
            try:
                index = load_json(os.path.join(folder, place.get("index", "manifest.json")))
                for entry in index.get("plugins", []) if isinstance(index, dict) else []:
                    if isinstance(entry, dict) and isinstance(entry.get("name"), str):
                        listed[entry["name"]] = entry
            except (OSError, ValueError, RecursionError):
                pass
            try:
                names = sorted(os.listdir(folder))
            except OSError:
                continue
            for name in names:
                path = os.path.join(folder, name)
                if name.startswith(".") or not os.path.isdir(path):
                    continue
                plain = name.split("~", 1)[0]
                entry = listed.get(plain, {})
                market = entry.get("marketplaceName")
                key = "%s@%s" % (plain, market if isinstance(market, str) and market else "account")
                version = "%s/%s" % (entry.get("version") or "", entry.get("generation") or "")
                stamp = entry.get("updatedAt")
                found[key] = {"path": os.path.realpath(path), "name": plain, "where": place["where"],
                              "version": version.strip("/") or name.partition("~")[2],
                              "stamp": stamp if isinstance(stamp, str) and STAMP.match(stamp) else ""}
    return found


def plugin_installs(root=None):
    """Installed plugins: {"name@marketplace": {"path", "version"}}, and
    "stamp" where the index says when the copy was last updated. Those
    Claude Code lists in its own index and, when `root` is not given, those
    a cloud session copied in."""
    listed_root = root or os.path.join(os.path.expanduser("~"), ".claude", "plugins")
    try:
        listed = load_json(os.path.join(listed_root, "installed_plugins.json")).get("plugins", {})
    except (OSError, ValueError, AttributeError, RecursionError):
        listed = {}
    found = {} if root else {key: {"path": info["path"], "version": info["version"],
                                   "stamp": info["stamp"]}
                             for key, info in account_plugins().items()}
    for key, entries in sorted(listed.items() if isinstance(listed, dict) else []):
        for entry in entries if isinstance(entries, list) else []:
            path = entry.get("installPath") if isinstance(entry, dict) else None
            if isinstance(path, str) and isinstance(key, str):
                found[key] = {"path": os.path.realpath(path),
                              "version": str(entry.get("version") or "")}
    return found


# -------------------------------------------------------- the inventory

def installed(cwd=None, environ=None):
    """List skills and plugins already on this machine. A folder that
    several agents reach, directly or through a link, is listed once, with
    the agents that read it."""
    containers = set(rule_file("places.json").get("containers", []))
    locks = skill_locks(cwd, environ)
    found, by_path = [], {}

    def add_item(kind, where, path, name=None, agents=(), **extra):
        real = os.path.realpath(path)
        if not os.path.isdir(real):
            return
        known = by_path.get(real)
        if known is not None:
            known["agents"] = sorted(set(known["agents"]) | set(agents))
            return
        item = {"kind": kind, "where": where, "path": real, "agents": sorted(agents),
                "name": name or os.path.basename(path.rstrip(os.sep))}
        item.update(extra)
        by_path[real] = item
        found.append(item)

    for place in skill_places(cwd, environ):
        try:
            names = sorted(os.listdir(place["path"]))
        except OSError:
            continue
        for name in names:
            path = os.path.join(place["path"], name)
            if name.startswith("."):
                continue
            has_skill = os.path.isfile(os.path.join(path, "SKILL.md"))
            if (name in containers or place["strict"]) and not has_skill:
                continue        # a folder that holds skill folders, or no skill at all
            add_item("skill", place["where"], path, agents=place["agents"])
            lock = locks.get((place["where"], name))
            item = by_path.get(os.path.realpath(path))
            if lock and item is not None and "lock" not in item:
                item["lock"] = lock
    account = account_plugins()
    for key, info in plugin_installs().items():
        add_item("plugin", account.get(key, {}).get("where", "user"), info["path"],
                 account.get(key, {}).get("name") or key.split("@")[0], plugin_key=key,
                 version=info["version"])
    names = {}
    for item in found:
        names.setdefault((item["kind"], item["name"]), []).append(item)
    for group in names.values():
        for item in group:
            # The same name twice matters when one agent reads both folders.
            if any(other is not item and (not item["agents"] or not other["agents"]
                                          or set(item["agents"]) & set(other["agents"]))
                   for other in group):
                item["shadowed"] = True
    return found


def lock_of(path, cwd=None, environ=None):
    """The lock entry of one installed skill folder, or None."""
    real = os.path.realpath(path)
    for item in installed(cwd, environ):
        if item["path"] == real:
            return item.get("lock")
    return None

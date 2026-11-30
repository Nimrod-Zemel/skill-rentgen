"""A catalog of skills in the published discovery format. Reads and writes
the index; it does not fetch and it does not scan.

WHY: a list of checked skills needs a format, and one exists. The Agent
Skills discovery index sits at /.well-known/agent-skills/index.json, and
the `skills` command line reads it. Each entry names one artifact and its
SHA-256 digest, so the bytes a person installs can be compared with the
bytes that were checked. Inventing another format would give a list that
no installer reads.

Two forms are read: the current one (a `$schema` line, one artifact and a
digest for each skill) and the older one at /.well-known/skills/index.json
(a list of files for each skill, no digest). The current one is written.

Follows the source of vercel-labs/skills (MIT, Copyright (c) 2026 Vercel,
Inc.), src/providers/wellknown.ts at commit 2816232: the rules by which an
entry of an index is accepted (valid_name, safe_file, _entry_v2, _entry_v1,
read_index) were rewritten in Python from that file, so that the two agree.
Nothing else here comes from it. See THIRD_PARTY_NOTICES.md.

Rules that tests check:
1. An entry is accepted only by the rules the `skills` command line uses
   for the same index, so a catalog that is accepted here is accepted there.
2. A file name from an index never leaves the folder it belongs to.
3. The artifact that is written holds exactly the files that were scanned.
"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile

SCHEMA_V2 = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
WELL_KNOWN = (".well-known/agent-skills", ".well-known/skills")
INDEX = "index.json"
SIDECAR = "skill-rentgen.json"
SIDECAR_KIND = "skill-rentgen-catalog"
MAX_ENTRIES = 2000
MAX_FILES = 1000
_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def valid_name(name):
    """A skill name as the discovery format allows it: lower-case letters,
    digits and single hyphens, 1 to 64 characters."""
    return isinstance(name, str) and len(name) <= 64 and bool(_NAME.match(name))


def safe_file(path):
    """A file path from an index that stays inside its skill folder."""
    if not isinstance(path, str) or not path or "\x00" in path or "\\" in path:
        return False
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def digest_of(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _entry_v2(entry):
    if not isinstance(entry, dict):
        return None, "not an object"
    if not valid_name(entry.get("name")):
        return None, "the name is not a valid skill name"
    text = entry.get("description")
    if not isinstance(text, str) or not text or len(text) > 1024:
        return None, "the description is missing or longer than 1024 characters"
    if entry.get("type") not in ("skill-md", "archive"):
        return None, "the type is neither skill-md nor archive"
    if not isinstance(entry.get("url"), str) or not entry["url"].strip():
        return None, "the url is missing"
    if not isinstance(entry.get("digest"), str) or not _DIGEST.match(entry["digest"]):
        return None, "the digest is not sha256:<64 hex characters>"
    return {"name": entry["name"], "description": text, "type": entry["type"],
            "url": entry["url"].strip(), "digest": entry["digest"]}, ""


def _entry_v1(entry):
    if not isinstance(entry, dict):
        return None, "not an object"
    if not valid_name(entry.get("name")):
        return None, "the name is not a valid skill name"
    if not isinstance(entry.get("description"), str) or not entry["description"]:
        return None, "the description is missing"
    files = entry.get("files")
    if not isinstance(files, list) or not files or len(files) > MAX_FILES:
        return None, "the list of files is missing, empty or too long"
    if not all(safe_file(path) for path in files):
        return None, "a file path leaves the skill folder"
    if not any(path.lower() == "skill.md" for path in files):
        return None, "SKILL.md is not in the list of files"
    return {"name": entry["name"], "description": entry["description"], "type": "files",
            "files": sorted(set(files)), "digest": ""}, ""


def read_index(data):
    """Read a parsed index. Returns {"version", "entries", "problems", "readable"}.

    `problems` lists the entries that were left out, each with the reason.
    `readable` is False when the `skills` command line would refuse the
    whole index: it reads the older form all or nothing, and the current
    form only when one entry at least is valid. Raises ValueError when the
    data is not an index this tool knows."""
    if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
        raise ValueError("it has no list of skills")
    schema = data.get("$schema")
    if schema is not None and schema != SCHEMA_V2:
        raise ValueError("it is written to a schema this tool does not know")
    read = _entry_v2 if schema == SCHEMA_V2 else _entry_v1
    entries, problems, seen = [], [], set()
    for position, raw in enumerate(data["skills"][:MAX_ENTRIES]):
        entry, why = read(raw)
        name = raw.get("name") if isinstance(raw, dict) and isinstance(raw.get("name"), str) else ""
        if entry and entry["name"] in seen:
            entry, why = None, "the name appears twice"
        if entry is None:
            problems.append({"position": position, "name": name[:64], "why": why})
            continue
        seen.add(entry["name"])
        entries.append(entry)
    if len(data["skills"]) > MAX_ENTRIES:
        problems.append({"position": MAX_ENTRIES, "name": "", "why": "the index is longer than "
                         "%d entries; the rest was not read" % MAX_ENTRIES})
    readable = bool(entries) if schema == SCHEMA_V2 else not problems
    return {"version": "0.2.0" if schema == SCHEMA_V2 else "0.1.0", "entries": entries,
            "problems": problems, "readable": readable}


def pack(read_file, paths, modes=None):
    """One zip archive that holds `paths` at its root, as bytes. The same
    files always give the same bytes: names in order, one fixed date.
    `read_file(path)` returns the content of one file."""
    modes = modes or {}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(paths):
            member = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            member.compress_type = zipfile.ZIP_DEFLATED
            member.external_attr = (0o100000 | (0o755 if modes.get(path) else 0o644)) << 16
            archive.writestr(member, read_file(path))
    return out.getvalue()


def packed_hashes(data):
    """{path: sha256} of every member of a zip made by pack()."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: hashlib.sha256(archive.read(name)).hexdigest()
                for name in archive.namelist()}


def index_v2(listed):
    """The current index for `listed`: [{"name", "description", "url", "digest"}]."""
    return {"$schema": SCHEMA_V2,
            "skills": [{"name": item["name"], "type": "archive",
                        "description": item["description"], "url": item["url"],
                        "digest": item["digest"]}
                       for item in sorted(listed, key=lambda item: item["name"])]}


def index_v1(listed):
    """The older index for `listed`: [{"name", "description", "files"}]."""
    return {"skills": [{"name": item["name"], "description": item["description"],
                        "files": sorted(item["files"])}
                       for item in sorted(listed, key=lambda item: item["name"])]}

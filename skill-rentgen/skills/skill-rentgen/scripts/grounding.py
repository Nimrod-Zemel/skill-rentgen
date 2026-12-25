"""Stage 5: grounding. Where does the knowledge in this skill come from?

WHY: a skill whose knowledge came out of a model cannot know more than the
model that wrote it. A skill that is grounded names its source, carries
knowledge a model does not hold, tells the agent to check before it speaks,
and was measured. This stage counts the signs of that, each with the file
it was found in. It reads files as text and runs nothing.

Rules that tests check:
1. The class comes from the table in rules/grounding.json and from nothing else.
2. This stage reports no finding, so it can never change a verdict.
3. A sign is found only with evidence: a file, and what was seen in it.
4. It says what the signs show (what the skill is grounded in) and never
   who typed it.
5. The word synthetic is kept for a skill that states facts about a field.
   A skill that teaches how to work a tool is a procedure skill, and the
   question does not apply to it.
"""
from __future__ import annotations

import json
import os
import re

from common import (clean_snippet, is_doc_path, is_test_path, load_json, progress, read_text,
                    rule_file)

SIGNS = ("named_source", "outside_knowledge", "verification", "measured", "freshness")
MAX_FILES = 600
MAX_BYTES = 300000
URL = re.compile(r"https?://([A-Za-z0-9][A-Za-z0-9.-]{1,80}\.[A-Za-z]{2,24})(?=[/:?#\s\"'<>)\]]|$)")
MONTH = (r"(?:January|February|March|April|May|June|July|August|September|October|November|"
         r"December)")
DATE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b|\b\d{1,2}[./]\d{1,2}[./]20\d{2}\b|\b%s\s+20\d{2}\b|"
                  r"\b\d{1,2}\s+%s\s+20\d{2}\b" % (MONTH, MONTH))
COPYRIGHT = re.compile(r"Copyright\s+(?:\(c\)\s+|\u00a9\s+)?(?:20\d{2}(?:\s*-\s*20\d{2})?,?\s+)"
                       r"([^\n<>(){}\[\]]{3,60})", re.I)
BYLINE = re.compile(r"^\**\s*(?:By|Author|Written by|Maintained by)\s*:?\s*\**\s*\[?"
                    r"([A-Z][A-Za-z .'-]{2,40})", re.M)
QUESTION = re.compile(r"^\s*(?:[-*]|\d+\.)\s+[\"\u201c\u05f4]?([^\n\"\u201d\u05f4]{15,160}\?)", re.M)
FENCE = re.compile(r"```.*?```", re.S)
DATA_EXT = (".json", ".csv", ".tsv", ".yaml", ".yml")
NOT_DATA = ("package.json", "package-lock.json", "plugin.json", "marketplace.json",
            "metadata.json", "skill-capabilities.json", "tsconfig.json", "hooks.json",
            ".mcp.json", "settings.json")
NOT_DATA_DIRS = ("schemas", "schema", "i18n", "locales", "locale", "node_modules", ".github")


def _base(rel):
    return os.path.basename(rel).lower()


def _skipped_doc(rel, skip):
    stem = os.path.splitext(_base(rel))[0].replace("-", "_")
    return any(stem == name or stem.startswith(name + ".") for name in skip)


def _is_data(rel):
    low = rel.lower()
    if not low.endswith(DATA_EXT) or _base(rel) in NOT_DATA or low.endswith(".schema.json"):
        return False
    return not any(part in NOT_DATA_DIRS for part in low.split("/")[:-1])


def _records(rel, text):
    """How many records a data file holds: rows of a table, or objects in a list."""
    low = rel.lower()
    if low.endswith((".csv", ".tsv")):
        mark = "\t" if low.endswith(".tsv") else ","
        rows = [line for line in text.splitlines() if line.strip()]
        return max(0, len(rows) - 1) if rows and mark in rows[0] else 0
    if not low.endswith(".json"):
        return 0
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return 0
    best = 0
    stack, seen = [data], 0
    while stack and seen < 2000:
        node = stack.pop()
        seen += 1
        if isinstance(node, list):
            if node and all(isinstance(item, dict) for item in node):
                best += len(node)
            stack.extend(item for item in node[:50] if isinstance(item, (list, dict)))
        elif isinstance(node, dict):
            stack.extend(value for value in node.values() if isinstance(value, (list, dict)))
    return best


def _author(value):
    if isinstance(value, dict):
        value = value.get("name")
    return value.strip() if isinstance(value, str) else ""


def _named(root, structure, texts, rules):
    generic = set(rules["generic_authors"])
    found = []

    def add(where, name):
        name = re.sub(r"\s+", " ", name).strip(" .,*_`")
        name = re.split(r"\s+(?:and contributors|All rights reserved)|\.\s", name, flags=re.I)[0]
        if len(name) >= 3 and name.lower() not in generic and not any(
                item[1].lower() == name.lower() for item in found):
            found.append((where, name))

    for rel in texts:
        if _base(rel) in ("plugin.json", "metadata.json", "package.json"):
            try:
                data = json.loads(texts[rel])
            except (ValueError, RecursionError):
                continue
            if isinstance(data, dict):
                add(rel, _author(data.get("author")))
    for skill in structure.get("skills", []):
        meta = skill.get("fm") or {}
        inner = meta.get("metadata") if isinstance(meta.get("metadata"), dict) else {}
        add(skill.get("file", "SKILL.md"), _author(meta.get("author")) or _author(inner.get("author")))
    for rel, text in texts.items():
        stem = os.path.splitext(_base(rel))[0]
        if stem in ("license", "licence", "readme") or _base(rel).startswith("skill"):
            for match in COPYRIGHT.finditer(text[:6000]):
                add(rel, match.group(1))
            if stem == "readme" or _base(rel).startswith("skill"):
                for match in BYLINE.finditer(text[:6000]):
                    add(rel, match.group(1))
    return found[:3]


def _credited(structure, texts, rules):
    """A named guide, method or body that the skill says its knowledge is built on."""
    places = [(skill.get("file", "SKILL.md"), skill.get("description") or "")
              for skill in structure.get("skills", [])]
    places += [(rel, text[:4000]) for rel, text in texts.items()
               if _base(rel).startswith(("skill", "readme"))]
    refused = set(rules["credit_not"])
    for rel, text in places:
        for pattern in rules["credit_patterns"]:
            for match in re.finditer(pattern, text):
                name = re.split(r"\.\s", re.sub(r"\s+", " ", match.group(1)))[0].strip(" .,*_`\"'")
                if len(name) >= 4 and name.lower() not in refused and \
                        name.split(" ")[0].lower() not in refused:
                    return "credits:%s: %s" % (rel, name)
    return ""


def run(root, work, opts):
    intake = load_json(os.path.join(work, "intake.json"))
    structure = load_json(os.path.join(work, "structure.json"))
    rules = rule_file("grounding.json")
    infra = set(rules["infra_hosts"])
    skip = rules["skip_docs"]
    texts, content, data_files, eval_files, scheduled = {}, [], [], [], []
    for entry in intake.get("files", [])[:MAX_FILES * 4]:
        rel = entry["p"]
        low = rel.lower()
        parts = low.split("/")
        wanted = is_doc_path(rel) or low.endswith(DATA_EXT) or (
            ".github/workflows/" in low and low.endswith((".yml", ".yaml")))
        if not wanted or len(texts) >= MAX_FILES:
            continue
        progress(work, "grounding", rel)
        try:
            text, _ = read_text(os.path.join(root, *rel.split("/")), MAX_BYTES)
        except OSError:
            continue
        texts[rel] = text
        if any(part in rules["eval_dirs"] for part in parts[:-1]):
            eval_files.append(rel)
        elif ".github/workflows/" in low:
            if re.search(r"^\s*schedule\s*:", text, re.M) and re.search(r"cron\s*:", text):
                scheduled.append(rel)
        elif is_test_path(rel) or "node_modules" in parts:
            continue
        elif is_doc_path(rel) and not _skipped_doc(rel, skip):
            content.append(rel)
        elif _is_data(rel):
            data_files.append(rel)

    signs = {}

    named = _named(root, structure, texts, rules)
    credit = _credited(structure, texts, rules)
    signs["named_source"] = {"found": bool(named or credit),
                             "evidence": ["%s: %s" % item for item in named] +
                                         ([credit] if credit else [])}

    hosts, dated, records, record_files = {}, [], 0, []
    for rel in content + data_files:
        text = texts[rel]
        here = set()
        for match in URL.finditer(text):
            host = match.group(1).lower().rstrip(".")
            if host not in infra and not host.endswith((".example", ".test", ".invalid", ".local")):
                here.add(host)
                hosts.setdefault(host, rel)
        if here and DATE.search(text) and not _base(rel).startswith(("skill", "readme")):
            dated.append(rel)
        if rel in data_files:
            count = _records(rel, text)
            if count:
                records += count
                record_files.append((rel, count))
    need = rules["outside_knowledge"]
    evidence = []
    if len(hosts) >= need["min_hosts"]:
        evidence.append("sources:%d:%s" % (len(hosts), ", ".join(sorted(hosts)[:4])))
    if records >= need["min_records"]:
        top = sorted(record_files, key=lambda item: -item[1])[:2]
        evidence.append("records:%d:%s" % (records, ", ".join(item[0] for item in top)))
    if len(dated) >= need["min_dated_files"]:
        evidence.append("dated:%d:%s" % (len(dated), ", ".join(dated[:2])))
    signs["outside_knowledge"] = {"found": bool(evidence), "evidence": evidence}

    hits = {}
    for rel in content:
        for pattern in rules["verification_patterns"]:
            if pattern["id"] in hits:
                continue
            match = re.search(pattern["re"], texts[rel], re.I)
            if match:
                hits[pattern["id"]] = "%s: %s" % (rel, clean_snippet(match.group(0), 70))
    signs["verification"] = {"found": len(hits) >= rules["verification"]["min_patterns"],
                             "evidence": list(hits.values())[:3]}

    baseline = ""
    for rel in eval_files + [r for r in texts if _base(r).startswith("readme")]:
        if any(re.search(pattern, texts[rel], re.I) for pattern in rules["baseline_patterns"]):
            baseline = rel
            break
    signs["measured"] = {"found": bool(eval_files and baseline),
                         "evidence": (["evals:%d:%s" % (len(eval_files), eval_files[0])]
                                      if eval_files else []) +
                                     (["baseline:%s" % baseline] if eval_files and baseline else [])}

    fresh = ""
    for rel in content + data_files:
        if any(re.search(pattern, texts[rel], re.I) for pattern in rules["freshness_patterns"]) \
                and DATE.search(texts[rel]):
            fresh = rel
            break
    evidence = []
    if fresh:
        evidence.append("read_on:%s" % fresh)
    if scheduled:
        evidence.append("schedule:%s" % scheduled[0])
    signs["freshness"] = {"found": bool(evidence), "evidence": evidence}

    prose = "\n".join(FENCE.sub("", texts[rel]) for rel in content)
    words = max(1, len(prose.split()))
    facts = len(re.findall(rules["knowledge_skill"]["fact_pattern"], prose, re.I))
    per_1000 = round(1000.0 * facts / words, 1)
    holds_knowledge = (facts >= rules["knowledge_skill"]["min_facts"] and
                       per_1000 >= rules["knowledge_skill"]["min_per_1000_words"])

    have = {name for name in SIGNS if signs[name]["found"]}
    marks = have | ({"credited_source"} if credit else set())
    deep = rules["deep_needs"]
    if all(name in have for name in deep["all"]) and any(name in have for name in deep["one_of"]):
        kind = "deep"
    elif not holds_knowledge:
        kind = "procedure"
    elif not any(name in marks for name in rules["synthetic_when_none_of"]):
        kind = "synthetic"
    else:
        kind = "partial"

    questions = []
    for rel in [r for r in content if _base(r).startswith(("skill", "readme"))]:
        for match in QUESTION.finditer(texts[rel]):
            text = clean_snippet(match.group(1), 160)
            if text not in questions:
                questions.append(text)
    return {"grounding": {"class": kind, "found": len(have), "of": len(SIGNS),
                          "skill_kind": "knowledge" if holds_knowledge else "procedure",
                          "facts_per_1000_words": per_1000,
                          "signs": [{"id": name, "found": signs[name]["found"],
                                     "evidence": [clean_snippet(item, 200)
                                                  for item in signs[name]["evidence"]]}
                                    for name in SIGNS],
                          "questions": questions[:5],
                          "files_read": len(texts)},
            "findings": []}

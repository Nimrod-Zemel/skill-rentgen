"""Tests for the catalog: reading an index, writing one, and taking one
skill from one. Standard library only. The network is stood in for by a
function that answers from a table; no test opens a connection.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import unittest
import zipfile

import fixtures
import helpers
from helpers import engine

V2 = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
GOOD = "sha256:" + "ab" * 32
MEETING = os.path.join(helpers.EXAMPLES, "meeting-notes")
LEADS = os.path.join(helpers.EXAMPLES, "lead-enricher")


def entry(**changes):
    base = {"name": "notes", "type": "archive", "description": "Takes notes.",
            "url": "notes.zip", "digest": GOOD}
    base.update(changes)
    return base


class IndexRules(unittest.TestCase):
    """An index is accepted by the rules the `skills` command line uses."""

    def test_the_current_form_keeps_good_entries_and_names_the_others(self):
        import catalog
        cases = [(entry(), ""), (entry(name="Notes"), "name"), (entry(name="-notes"), "name"),
                 (entry(name="no--tes"), "name"), (entry(name="n" * 65), "name"),
                 (entry(name=7), "name"), (entry(description=""), "description"),
                 (entry(name="long", description="x" * 1025), "description"),
                 (entry(name="kind", type="folder"), "type"), (entry(name="where", url=" "), "url"),
                 (entry(name="sum", digest="sha256:XYZ"), "digest"),
                 (entry(name="md5", digest="md5:" + "a" * 32), "digest"),
                 ("not an object", "not an object"), (entry(), "twice")]
        index = catalog.read_index({"$schema": V2, "skills": [case[0] for case in cases]})
        self.assertEqual(index["version"], "0.2.0")
        self.assertEqual([item["name"] for item in index["entries"]], ["notes"])
        self.assertTrue(index["readable"])
        self.assertEqual(len(index["problems"]), len(cases) - 1)
        for problem, (_, word) in zip(index["problems"], cases[1:]):
            self.assertIn(word, problem["why"])
        self.assertTrue(catalog.valid_name("a"))
        self.assertTrue(catalog.valid_name("pdf-tools-2"))
        # With no entry left, the installer would refuse the index.
        self.assertFalse(catalog.read_index({"$schema": V2, "skills": [entry(name="X")]})["readable"])

    def test_the_older_form_is_all_or_nothing_for_the_installer(self):
        import catalog
        good = {"name": "notes", "description": "Takes notes.", "files": ["SKILL.md", "a/b.py"]}
        index = catalog.read_index({"skills": [good]})
        self.assertEqual((index["version"], index["readable"]), ("0.1.0", True))
        self.assertEqual(index["entries"][0]["type"], "files")
        for files in (["a.py"], ["SKILL.md", "../x"], ["SKILL.md", "/etc/x"], ["SKILL.md", "a\\b"],
                      ["SKILL.md", "C:/x"], ["SKILL.md", "a//b"], ["SKILL.md", "a/./b"],
                      ["SKILL.md", "nul\x00"], [], "SKILL.md", ["SKILL.md", 5]):
            index = catalog.read_index({"skills": [good, dict(good, name="other", files=files)]})
            self.assertEqual([item["name"] for item in index["entries"]], ["notes"], files)
            self.assertFalse(index["readable"], files)

    def test_what_is_not_an_index_is_refused(self):
        import catalog
        for data in ([], {}, {"skills": "all"}, {"skills": {}}, None, "index",
                     {"$schema": "https://example.com/next.json", "skills": [entry()]}):
            with self.assertRaises(ValueError):
                catalog.read_index(data)
        long_index = catalog.read_index({"$schema": V2, "skills": [
            entry(name="s%d" % number) for number in range(catalog.MAX_ENTRIES + 5)]})
        self.assertEqual(len(long_index["entries"]), catalog.MAX_ENTRIES)
        self.assertIn("longer than", long_index["problems"][-1]["why"])

    def test_the_same_files_always_make_the_same_archive(self):
        import catalog
        files = {"SKILL.md": b"# hi\n", "scripts/run.py": b"print(1)\n"}
        first = catalog.pack(files.__getitem__, files, {"scripts/run.py": True})
        again = catalog.pack(files.__getitem__, dict(reversed(list(files.items()))),
                             {"scripts/run.py": True})
        self.assertEqual(first, again)
        self.assertEqual(catalog.packed_hashes(first),
                         {name: hashlib.sha256(data).hexdigest() for name, data in files.items()})
        with zipfile.ZipFile(io.BytesIO(first)) as archive:
            self.assertEqual(archive.namelist(), ["SKILL.md", "scripts/run.py"])
            self.assertEqual(archive.getinfo("scripts/run.py").external_attr >> 16 & 0o777, 0o755)
            self.assertEqual(archive.getinfo("SKILL.md").external_attr >> 16 & 0o777, 0o644)


class Build(unittest.TestCase):
    """`catalog build` lists what passes, with the bytes that were scanned."""

    def _shelf(self, ws):
        shelf = ws.join("shelf")
        shutil.copytree(MEETING, os.path.join(shelf, "meeting-notes"))
        shutil.copytree(LEADS, os.path.join(shelf, "lead-enricher"))
        fixtures.build("rl01-cred-read", os.path.join(shelf, "reads-keys"))
        shutil.copytree(MEETING, os.path.join(shelf, "Other_Name"))
        os.makedirs(os.path.join(shelf, "not-a-skill"))
        return shelf

    def test_only_what_passes_is_listed_and_the_rest_is_said(self):
        import catalog
        with helpers.Workspace() as ws:
            shelf, site = self._shelf(ws), ws.join("site")
            code, text, err = helpers.run_cli("catalog", "build", shelf, "--to", site, "--lang", "en",
                                              "--out", ws.join("out"), "--output-format", "json")
            self.assertEqual(code, 2, text + err)
            rows = {row["name"]: row["outcome"] for row in json.loads(text)["rows"]}
            self.assertEqual(rows, {"meeting-notes": "listed", "lead-enricher": "needs-acceptance",
                                    "reads-keys": "refused", "Other_Name": "name"})
            current = os.path.join(site, ".well-known", "agent-skills")
            with open(os.path.join(current, "index.json"), encoding="utf-8") as handle:
                raw = json.load(handle)
            index = catalog.read_index(raw)
            self.assertEqual((index["version"], index["problems"]), ("0.2.0", []))
            listed = index["entries"]
            self.assertEqual([item["name"] for item in listed], ["meeting-notes"])
            self.assertEqual(sorted(raw["skills"][0]), ["description", "digest", "name", "type", "url"])
            with open(os.path.join(current, listed[0]["url"]), "rb") as handle:
                artifact = handle.read()
            self.assertEqual(catalog.digest_of(artifact), listed[0]["digest"])
            # The archive holds SKILL.md at its root, and the bytes of the folder.
            hashes = catalog.packed_hashes(artifact)
            self.assertEqual(sorted(hashes), ["SKILL.md", "scripts/notes.py"])
            for rel, digest in hashes.items():
                with open(os.path.join(MEETING, rel), "rb") as handle:
                    self.assertEqual(hashlib.sha256(handle.read()).hexdigest(), digest)
            with open(os.path.join(current, "skill-rentgen.json"), encoding="utf-8") as handle:
                beside = json.load(handle)
            self.assertEqual(beside["listed"][0]["verdict"], "approve")
            self.assertEqual(sorted(item["name"] for item in beside["left_out"]),
                             ["Other_Name", "lead-enricher", "reads-keys"])
            self.assertFalse(os.path.exists(os.path.join(site, ".well-known", "skills")))

    def test_a_caution_is_listed_only_when_accepted_and_two_builds_agree(self):
        with helpers.Workspace() as ws:
            shelf = ws.join("shelf")
            shutil.copytree(MEETING, os.path.join(shelf, "meeting-notes"))
            shutil.copytree(LEADS, os.path.join(shelf, "lead-enricher"))
            digests = []
            for site in ("one", "two"):
                code, text, err = helpers.run_cli(
                    "catalog", "build", shelf, "--to", ws.join(site), "--accept-caution", "--legacy",
                    "--lang", "en", "--out", ws.join("out"))
                self.assertEqual(code, 0, text + err)
                self.assertIn("2 listed, 0 left out", text)
                with open(ws.join(site, ".well-known", "agent-skills", "index.json")) as handle:
                    digests.append([item["digest"] for item in json.load(handle)["skills"]])
            self.assertEqual(digests[0], digests[1])
            older = ws.join("one", ".well-known", "skills")
            with open(os.path.join(older, "index.json"), encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["skills"][1]["files"], ["SKILL.md", "scripts/notes.py"])
            with open(os.path.join(older, "meeting-notes", "scripts", "notes.py"), "rb") as one, \
                    open(os.path.join(MEETING, "scripts", "notes.py"), "rb") as two:
                self.assertEqual(one.read(), two.read())

    def test_a_catalog_is_not_written_into_a_skill_it_lists(self):
        with helpers.Workspace() as ws:
            shelf = ws.join("shelf")
            shutil.copytree(MEETING, os.path.join(shelf, "meeting-notes"))
            code, _, err = helpers.run_cli("catalog", "build", shelf, "--to",
                                           os.path.join(shelf, "meeting-notes", "site"))
            self.assertEqual(code, 10)
            self.assertIn("inside a skill", err)
            self.assertEqual(helpers.run_cli("catalog", "build", ws.join("empty"), "--to",
                                             ws.join("s"))[0], 10)
            self.assertEqual(helpers.run_cli("catalog")[0], 10)


class Check(unittest.TestCase):
    """`catalog check`, and `scan --skill`, on a catalog kept in a folder."""

    def _site(self, ws, name="good-catalog-entry"):
        index_file = fixtures.build(name, ws.join("fx-" + name))
        return index_file, os.path.dirname(os.path.dirname(os.path.dirname(index_file)))

    def test_a_listed_skill_is_compared_with_its_digest_and_then_scanned(self):
        with helpers.Workspace() as ws:
            index_file, site = self._site(ws)
            for target in (site, index_file):
                code, text, err = helpers.run_cli("catalog", "check", target, "--lang", "en",
                                                  "--out", ws.join("out"))
                self.assertEqual(code, 0, text + err)
                self.assertIn("digest matches", text)
                self.assertIn("form 0.2.0, 1 skills", text)
            code, text, _ = helpers.run_cli("scan", site, "--skill", "listed-notes", "--lang", "en",
                                            "--out", ws.join("out"), "--output-format", "json")
            source = json.loads(text)["subject"]["source"]
            self.assertEqual((source["kind"], source["skill"]), ("catalog", "listed-notes"))
            self.assertRegex(source["digest"], r"^sha256:[0-9a-f]{64}$")
            import minischema
            with open(os.path.join(helpers.SKILL, "schemas", "report.schema.json"),
                      encoding="utf-8") as handle:
                self.assertEqual(minischema.check(json.loads(text), json.load(handle)), [])
            with open(ws.join("out", "listed-notes.en.md"), encoding="utf-8") as handle:
                self.assertIn(source["digest"][:30], handle.read())

    def test_a_file_that_is_not_the_one_the_index_describes_is_refused(self):
        with helpers.Workspace() as ws:
            _, site = self._site(ws, "hostile-catalog-other-bytes")
            code, text, err = helpers.run_cli("catalog", "check", site, "--lang", "en",
                                              "--out", ws.join("out"))
            self.assertEqual(code, 2, text + err)
            self.assertIn("DIGEST DOES NOT MATCH", text)
            self.assertIn("DO NOT INSTALL", text)
            home = ws.join("home")
            code, text, _ = helpers.run_cli("add", site, "--skill", "swapped-notes", "--lang", "en",
                                            "--out", ws.join("out"), home=home)
            self.assertEqual(code, 2)
            self.assertFalse(os.path.exists(os.path.join(home, ".claude", "skills")))

    def test_an_index_cannot_point_out_of_its_folder(self):
        with helpers.Workspace() as ws:
            index_file, site = self._site(ws)
            with open(index_file, encoding="utf-8") as handle:
                index = json.load(handle)
            secret = ws.join("secret.zip")
            shutil.copy(os.path.join(os.path.dirname(index_file), "listed-notes.zip"), secret)
            for url, word in (("../../../secret.zip", "outside"), ("/../secret.zip", "outside"),
                              ("https://other.example/x.zip", "another address"),
                              ("//other.example/x.zip", "another address"),
                              ("file:///etc/passwd", "another address"),
                              ("gone.zip", "not in the catalog folder")):
                index["skills"][0]["url"] = url
                with open(index_file, "w", encoding="utf-8") as handle:
                    json.dump(index, handle)
                code, _, err = helpers.run_cli("scan", index_file, "--out", ws.join("out"))
                self.assertEqual(code, 10, url)
                self.assertIn(word, err, url)

    def test_the_skill_asked_for_must_be_one_the_catalog_lists(self):
        with helpers.Workspace() as ws:
            index_file, site = self._site(ws)
            code, _, err = helpers.run_cli("catalog", "check", site, "--skill", "nobody")
            self.assertEqual(code, 10)
            self.assertIn("does not list", err)
            code, _, err = helpers.run_cli("scan", MEETING, "--skill", "meeting-notes")
            self.assertEqual(code, 10)
            self.assertIn("no catalog index", err)
            code, _, err = helpers.run_cli("scan", os.path.join(MEETING, "SKILL.md"), "--skill", "x")
            self.assertEqual(code, 10)
            self.assertIn("--skill names one skill of a catalog", err)
            with open(index_file, encoding="utf-8") as handle:
                index = json.load(handle)
            index["skills"].append(dict(index["skills"][0], name="second"))
            with open(index_file, "w", encoding="utf-8") as handle:
                json.dump(index, handle)
            code, _, err = helpers.run_cli("scan", index_file)
            self.assertEqual(code, 10)
            self.assertIn("Say which one with --skill: listed-notes, second", err)

    def test_the_older_form_is_scanned_and_said_to_carry_no_digest(self):
        with helpers.Workspace() as ws:
            site = ws.join("site", ".well-known", "skills")
            shutil.copytree(MEETING, os.path.join(site, "meeting-notes"))
            with open(os.path.join(site, "index.json"), "w", encoding="utf-8") as handle:
                json.dump({"skills": [{"name": "meeting-notes", "description": "Notes.",
                                       "files": ["SKILL.md", "scripts/notes.py"]}]}, handle)
            code, text, err = helpers.run_cli("catalog", "check", ws.join("site"), "--lang", "en",
                                              "--out", ws.join("out"))
            self.assertEqual(code, 0, text + err)
            self.assertIn("no digest in this form", text)
            self.assertIn("cannot tell whether a file was changed", text)


class Web:
    """A stand-in for the network: answers from a table of address to bytes."""

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def __call__(self, url, cap):
        self.asked.append(url)
        if url not in self.pages:
            raise engine.NotThere("the stand-in has no %s" % url)
        data = self.pages[url]
        if isinstance(data, Exception):
            raise data
        if len(data) > cap:
            raise engine.Refused("SR-IN-003", "too large")
        return data


class OverTheNetwork(unittest.TestCase):
    """A catalog at an https address. The fetch function is stood in for."""

    def setUp(self):
        self.saved = engine.fetch
        engine._INDEX_SEEN.clear()
        artifact = fixtures.make_zip([("SKILL.md", fixtures.skill_md(
            "web-notes", fixtures.DESC, "Summarise the notes the user pastes.").encode(), None)])
        self.artifact = artifact
        self.digest = "sha256:" + hashlib.sha256(artifact).hexdigest()
        self.index = {"$schema": V2, "skills": [{
            "name": "web-notes", "type": "archive", "description": fixtures.DESC,
            "url": "/.well-known/agent-skills/web-notes.zip", "digest": self.digest}]}
        self.base = "https://skills.dan-catalog.example/.well-known/agent-skills/"

    def tearDown(self):
        engine.fetch = self.saved
        engine._INDEX_SEEN.clear()

    def _serve(self, **more):
        pages = {self.base + "index.json": json.dumps(self.index).encode(),
                 self.base + "web-notes.zip": self.artifact}
        pages.update(more)
        engine.fetch = Web(pages)
        return engine.fetch

    def test_one_skill_is_taken_compared_and_scanned(self):
        web = self._serve()
        with helpers.Workspace() as ws:
            summary, report, _ = helpers.scan_inline("https://skills.dan-catalog.example/docs",
                                                     ws.join("out"))
            self.assertEqual(summary["internal"], "approve")
            self.assertEqual(report["subject"]["source"], {
                "kind": "catalog", "url": self.base + "index.json", "commit": None,
                "skill": "web-notes", "digest": self.digest})
            # The path that was given is tried before the root, the current place before the older.
            self.assertEqual(web.asked[0],
                             "https://skills.dan-catalog.example/docs/.well-known/agent-skills/index.json")
            self.assertEqual(web.asked[-1], self.base + "web-notes.zip")

    def test_other_bytes_on_the_way_are_a_red_line(self):
        self._serve(**{self.base + "web-notes.zip": self.artifact + b"\x00"})
        with helpers.Workspace() as ws:
            summary, report, _ = helpers.scan_inline("https://skills.dan-catalog.example",
                                                     ws.join("out"))
            self.assertEqual(summary["internal"], "reject")
            self.assertEqual(helpers.rule_ids(report), ["SR-IN-012"])

    def test_an_artifact_on_another_host_is_not_fetched(self):
        self.index["skills"][0]["url"] = "https://cdn.elsewhere.example/web-notes.zip"
        web = self._serve()
        with helpers.Workspace() as ws:
            with self.assertRaises(engine.ToolError) as caught:
                helpers.scan_inline("https://skills.dan-catalog.example", ws.join("out"))
            self.assertIn("another host", str(caught.exception))
            self.assertFalse(any("elsewhere" in url for url in web.asked))

    def test_what_is_recorded_is_the_entry_and_a_new_digest_is_noticed(self):
        self._serve()
        with helpers.Workspace() as ws:
            home, reg, out = ws.join("home"), ws.join("reg"), ws.join("out")
            with helpers.HomeFolder(home):
                _, _, outcome, where = engine.add("https://skills.dan-catalog.example", "en", out, reg,
                                                  False, runner=engine.run_stage_inline)
                self.assertEqual(outcome, "installed")
                with open(os.path.join(reg, "registry.json"), encoding="utf-8") as handle:
                    record = list(json.load(handle)["skills"].values())[0]
                self.assertEqual(record["upstream"], {
                    "kind": "catalog", "url": self.base + "index.json", "skill": "web-notes",
                    "digest": self.digest})
                changes, _, _ = engine.check(reg, "", "en", out, upstream=True,
                                             runner=engine.run_stage_inline)
                self.assertEqual(changes, [])
                engine._INDEX_SEEN.clear()
                self.index["skills"][0]["digest"] = "sha256:" + "cd" * 32
                self._serve()
                changes, _, _ = engine.check(reg, "", "en", out, upstream=True,
                                             runner=engine.run_stage_inline)
                self.assertEqual([item["status"] for item in changes], ["upstream"])
                # A catalog that no longer lists the skill has moved on without it.
                engine._INDEX_SEEN.clear()
                self.index["skills"][0]["name"] = "renamed"
                self._serve()
                changes, _, _ = engine.check(reg, "", "en", out, upstream=True,
                                             runner=engine.run_stage_inline)
                self.assertTrue(changes[0]["upstream_moved"])

    def test_an_address_that_is_not_a_public_https_host_is_never_opened(self):
        for host in ("127.0.0.1", "10.0.0.8", "[::1]", "localhost", "printer.local", "db.internal",
                     "intranet", "wiki.corp", "169.254.169.254", ""):
            self.assertFalse(engine.public_host(host), host)
        for host in ("skills.example.com", "Docs.Example.ORG."):
            self.assertTrue(engine.public_host(host), host)
        opened = []
        saved = engine.urllib.request.build_opener
        engine.urllib.request.build_opener = lambda *handlers: opened.append(handlers)
        try:
            for url in ("http://skills.example.com/index.json", "https://127.0.0.1/index.json",
                        "https://user:pw@skills.example.com/index.json", "https://localhost/x",
                        "https://skills.example.com:8443/index.json", "ftp://skills.example.com/x",
                        "https://skills.example.com:bad/x"):
                with self.assertRaises(engine.ToolError, msg=url):
                    self.saved(url, 100)
        finally:
            engine.urllib.request.build_opener = saved
        self.assertEqual(opened, [])

    def test_a_redirect_to_another_host_is_refused(self):
        handler = engine._SameHost()
        request = engine.urllib.request.Request("https://skills.example.com/a/index.json")
        for target in ("https://evil.example/index.json", "http://skills.example.com/index.json",
                       "https://skills.example.com:8443/index.json"):
            with self.assertRaises(engine.ToolError, msg=target):
                handler.redirect_request(request, None, 302, "Found", {}, target)
        again = handler.redirect_request(request, None, 302, "Found", {},
                                         "https://skills.example.com/b/index.json")
        self.assertEqual(again.full_url, "https://skills.example.com/b/index.json")

    def test_a_host_that_cannot_be_reached_says_what_to_do(self):
        engine.fetch = Web({self.base + "index.json": engine.Unreachable(
            "could not reach skills.dan-catalog.example: closed. Download the skill and give the file")})
        with helpers.Workspace() as ws, self.assertRaises(engine.Unreachable) as caught:
            helpers.scan_inline("https://skills.dan-catalog.example", ws.join("out"))
        self.assertIn("Download the skill and give the file", str(caught.exception))
        # A repository host is not asked for a catalog.
        for address in ("https://gitlab.com/group/project", "https://github.com/owner"):
            with helpers.Workspace() as ws, self.assertRaises(engine.ToolError) as caught:
                helpers.scan_inline(address, ws.join("out"))
            self.assertIn("catalog", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

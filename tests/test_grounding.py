"""Where a skill's knowledge comes from: deep (grounded), partly, or synthetic."""
from __future__ import annotations

import json
import os
import unittest

import helpers
import common

SKILL = """---
name: %s
description: %s
---

# %s

%s
"""
PLAIN = "Write three tips for a better post. Keep them short."
# A skill that states facts about a field: it holds knowledge, so the question applies.
KNOW = ("Post on Tuesday or Wednesday at 8 AM. Most recruiters answer within a day. "
        "Engagement drops 40% on Friday. The audience is investors and customers. "
        "A salary range lifts conversion by 15%. The market rewards short posts. "
        "Typically 3 hashtags are enough.")
CARD = """# Track %d

Status: open. Read on 2026-11-2%d from https://grants.innovation-body.org/track-%d
"""


def build(ws, name, body=KNOW, description="Help with posts. Use when asked for tips.",
          files=None):
    root = ws.join(name)
    os.makedirs(root)
    with open(os.path.join(root, "SKILL.md"), "w", encoding="utf-8") as handle:
        handle.write(SKILL % (name, description, name, body))
    for rel, text in (files or {}).items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


def deep_files():
    files = {"metadata.json": json.dumps({"author": "Dana Levi"}),
             "references/method.md": "Read the official page before you state a date.\n"
                                     "Never state an amount from memory.\n"
                                     "End with what was not checked.\n"}
    for index in range(1, 5):
        files["knowledge/track-%d.md" % index] = CARD % (index, index, index)
    return files


class Grounding(unittest.TestCase):
    def scan(self, ws, root, lang="en"):
        out = ws.join("out-" + os.path.basename(root))
        summary, report, _ = helpers.scan_inline(root, out, lang)
        return summary, report, out

    def test_a_skill_that_teaches_a_tool_is_a_procedure_skill(self):
        with helpers.Workspace() as ws:
            summary, report, out = self.scan(ws, build(ws, "post-tips", body=PLAIN))
            ground = report["grounding"]
            self.assertEqual((ground["class"], ground["skill_kind"]), ("procedure", "procedure"))
            self.assertIn("Knowledge: PROCEDURE SKILL", summary["terminal"][-1])
            text = open(os.path.join(out, "post-tips.en.md"), encoding="utf-8").read()
            self.assertIn("Procedure skill: the question does not apply.", text)
            self.assertNotIn("Synthetic.", text)
            # The deletion test is for a skill that holds knowledge.
            self.assertFalse(os.path.exists(os.path.join(out, "post-tips.deletion-test.md")))

    def test_a_skill_that_states_facts_with_nothing_behind_them_is_synthetic(self):
        with helpers.Workspace() as ws:
            summary, report, out = self.scan(ws, build(ws, "post-tips"))
            ground = report["grounding"]
            self.assertEqual((ground["class"], ground["found"]), ("synthetic", 0))
            self.assertEqual([sign["id"] for sign in ground["signs"]],
                             ["named_source", "outside_knowledge", "verification", "measured",
                              "freshness"])
            self.assertEqual(ground["skill_kind"], "knowledge")
            self.assertIn("Knowledge: SYNTHETIC, 0 of 5", summary["terminal"][-1])
            text = open(os.path.join(out, "post-tips.en.md"), encoding="utf-8").read()
            self.assertIn("Synthetic.", text)
            self.assertIn("not who typed it", text)

    def test_a_named_author_alone_does_not_ground_a_skill(self):
        with helpers.Workspace() as ws:
            root = build(ws, "post-tips", files={"metadata.json": json.dumps({"author": "Dana Levi"})})
            ground = self.scan(ws, root)[1]["grounding"]
            self.assertEqual((ground["class"], ground["found"]), ("synthetic", 1))
            self.assertEqual(ground["signs"][0]["evidence"], ["metadata.json: Dana Levi"])
            # A placeholder is not a name.
            root = build(ws, "post-tips-2", files={"metadata.json": json.dumps({"author": "Your Name"})})
            self.assertFalse(self.scan(ws, root)[1]["grounding"]["signs"][0]["found"])

    def test_a_named_source_its_own_dated_cards_and_checking_make_a_deep_skill(self):
        with helpers.Workspace() as ws:
            summary, report, out = self.scan(ws, build(ws, "grant-finder", files=deep_files()), "he")
            ground = report["grounding"]
            found = {sign["id"] for sign in ground["signs"] if sign["found"]}
            self.assertEqual(ground["class"], "deep")
            self.assertEqual(found, {"named_source", "outside_knowledge", "verification", "freshness"})
            self.assertIn("Knowledge: DEEP (grounded), 4 of 5", summary["terminal"][-1])
            text = open(os.path.join(out, "grant-finder.he.md"), encoding="utf-8").read()
            self.assertIn(helpers.load_strings("he")["ui"]["ground_deep"], text)
            page = open(os.path.join(out, "grant-finder.he.html"), encoding="utf-8").read()
            self.assertIn(helpers.load_strings("he")["ui"]["ground_title"], page)

    def test_between_the_two_is_partly_grounded(self):
        with helpers.Workspace() as ws:
            files = deep_files()
            del files["metadata.json"]                 # the knowledge, with nobody behind it
            ground = self.scan(ws, build(ws, "grant-finder", files=files))[1]["grounding"]
            self.assertEqual(ground["class"], "partial")
            # A method credited to a named person, and nothing else to check it by.
            root = build(ws, "deck-review", description="Review a deck. Built on the Glance "
                         "Method of Dana Levi. Use when a deck is shared.")
            ground = self.scan(ws, root)[1]["grounding"]
            self.assertEqual(ground["class"], "partial")
            self.assertTrue(ground["signs"][0]["evidence"][0].startswith("credits:"))

    def test_measured_needs_the_comparison_without_the_skill(self):
        with helpers.Workspace() as ws:
            root = build(ws, "a", files={"evals/cases.json": json.dumps([{"q": "x"}])})
            sign = self.scan(ws, root)[1]["grounding"]["signs"][3]
            self.assertEqual((sign["found"], len(sign["evidence"])), (False, 1))
            root = build(ws, "b", files={"evals/cases.json": json.dumps([{"q": "x"}]),
                                         "evals/README.md": "24 of 25 with the skill, 21 without the skill.\n"})
            self.assertTrue(self.scan(ws, root)[1]["grounding"]["signs"][3]["found"])

    def test_the_class_never_moves_a_verdict(self):
        with helpers.Workspace() as ws:
            plain = self.scan(ws, build(ws, "one"))[1]
            deep = self.scan(ws, build(ws, "two", files=deep_files()))[1]
            self.assertNotEqual(plain["grounding"]["class"], deep["grounding"]["class"])
            self.assertEqual(plain["verdict"]["internal"], deep["verdict"]["internal"])
            self.assertEqual(plain["security_score"], deep["security_score"])
            self.assertFalse([item for item in deep["findings"] + plain["findings"]
                              if "ground" in json.dumps(item).lower()])

    def test_when_this_part_does_not_finish_the_verdict_stands_and_the_class_is_unknown(self):
        import skill_rentgen as engine

        def runner(name, root, work):
            if name == "grounding":
                return {"status": "failed", "detail": "stopped by the test"}
            return engine.run_stage_inline(name, root, work)

        with helpers.Workspace() as ws:
            root = build(ws, "one", files=deep_files())
            summary, report, _ = engine.scan(root, "en", ws.join("o"), runner=runner)
            self.assertEqual(report["grounding"]["class"], "unknown")
            self.assertEqual(report["verdict"]["internal"], "approve")
            self.assertNotIn("Knowledge:", "\n".join(summary["terminal"]))
            self.assertFalse(os.path.exists(os.path.join(ws.join("o"), "one.deletion-test.md")))

    def test_the_deletion_test_page_asks_the_skills_own_questions(self):
        with helpers.Workspace() as ws:
            body = "Example prompts:\n- \"Which track fits a seed company raising four million?\"\n"
            _, report, out = self.scan(ws, build(ws, "grant-finder", body=body, files=deep_files()))
            page = open(os.path.join(out, "grant-finder.deletion-test.md"), encoding="utf-8").read()
            self.assertIn("Which track fits a seed company raising four million?", page)
            self.assertIn("without the skill", page)

    def test_the_rules_are_data_and_both_languages_have_every_line(self):
        rules = common.rule_file("grounding.json")
        self.assertEqual(rules["deep_needs"]["all"], ["named_source", "outside_knowledge"])
        en, he = helpers.load_strings("en")["ui"], helpers.load_strings("he")["ui"]
        keys = [key for key in en if key.startswith("ground_")]
        self.assertGreater(len(keys), 25)
        for key in keys:
            self.assertTrue(he.get(key), key)


if __name__ == "__main__":
    unittest.main()

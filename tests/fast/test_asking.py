"""How a person is asked: the layout, and what happens when an agent gets it wrong. Run: python3 -m unittest discover tests/fast"""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "potager"))
from core import asking, flow

LINK = {"name": "Linked folder", "problem": "Cleanup follows a link.", "options": [
    {"what": "Ignore links", "pros": "Safe", "cons": "Leaves more behind"}, {"what": "Accept it", "pros": "No work", "cons": "Notes could be lost"}]}
RENEW = {"name": "Renew the certificate", "problem": "It ends on Friday."}


def answer(*decisions, before="I stopped.", after=""):
    return f"{before}\n{json.dumps({'decisions': decisions})}{after}"


class Asking(unittest.TestCase):
    def test_a_question_has_a_heading_and_numbered_decisions_with_the_recommendation_first(self):
        page = asking.page(*asking.split(answer(LINK, {**LINK, "name": "Second"})))
        self.assertTrue(page.startswith("## Needs a human: 2 decisions\n\nI stopped.\n"), page)
        for part in ("`1A, 2B`, or `all recommended`", "### 1. Linked folder\n\nCleanup follows a link.\n\n| Option | Pros | Cons |", "### 2. Second",
                     "| **A (recommended):** Ignore links | Safe | Leaves more behind |\n| **B:** Accept it | No work | Notes could be lost |"):
            self.assertIn(part, page)
        self.assertNotIn('"decisions"', page)

    def test_a_question_can_be_read_back_to_show_it_elsewhere(self):
        odd = {"name": "Odd", "problem": "a < b | c", "options": [{"what": "a | b", "pros": "x < y"}, {"what": "None"}]}
        why, found = asking.split(answer(LINK, RENEW, odd))
        first, second, third = asking.choices(asking.page(why, found, "### 9. Not a decision", end="It waits."))
        self.assertEqual((first["n"], first["name"], first["problem"]), (1, "Linked folder", "Cleanup follows a link."))
        self.assertEqual(first["options"][1], {"letter": "B", "what": "Accept it", "pros": "No work", "cons": "Notes could be lost"})
        self.assertEqual((second["name"], second["problem"], second["options"]), ("Renew the certificate", "It ends on Friday.", []))
        self.assertEqual((third["n"], third["problem"], third["options"][0]), (3, "a < b | c", {"letter": "A", "what": "a | b", "pros": "x < y", "cons": "Not said"}))
        self.assertEqual(asking.choices("Which bank account?"), [])

    def test_something_to_do_has_no_options(self):
        page = asking.page(*asking.split(answer(RENEW)))
        self.assertTrue(page.startswith("## Needs a human\n"), page)
        self.assertIn("### 1. Renew the certificate\n\nIt ends on Friday.", page)
        self.assertIn("Answer in a comment", page)
        self.assertNotIn("| Option", page)

    def test_a_question_that_a_script_cannot_read_is_shown_as_it_is(self):
        for wrong in ("Which bank account?", '{"decisions": []}', '{"decisions": "all"}', '{"decisions": [3]}', answer({"name": "No problem"}), answer(LINK, {}),
                      answer({**LINK, "options": [{"pros": "x"}]}), answer({**LINK, "options": "A"}), answer(LINK)[:-3]):
            text, found = asking.split(wrong)
            self.assertEqual((text, found), (wrong, []))
            self.assertIn(wrong, asking.page(text, found))

    def test_details_are_folded_only_when_there_is_something_to_read_instead(self):
        self.assertIn("<details><summary>Technical details</summary>\n\nall of it\n\n</details>", asking.page("Why.", asking.read([LINK]), "all of it"))
        self.assertNotIn("<details>", asking.page("Why.", [], "all of it"))
        self.assertIn("all of it", asking.page("Why.", [], "all of it"))

    def test_pictures_go_under_the_choices_and_every_set_of_decisions_counts(self):
        why, found = asking.split(answer(LINK) + answer(RENEW))
        self.assertEqual([d["name"] for d in found], ["Linked folder", "Renew the certificate"])
        page = asking.page(why, found, "all of it", "\n\n![both](x.png)", "It waits.")
        self.assertIn("or `all recommended`. It waits.", page)
        self.assertLess(page.index("| **B:**"), page.index("![both]"))
        self.assertLess(page.index("![both]"), page.index("<details>"))
        self.assertTrue(asking.page("Why.", [], end="It waits.").endswith("\n\nIt waits."))

    def test_what_an_agent_writes_stays_in_its_place(self):
        odd = {"name": "A\nname", "problem": f"x {flow.WAITING} </details>", "options": [{"what": "a | b", "pros": ["one", "two"]}] * 5}
        page = asking.page(*asking.split(f"Before.\n```json\n{answer(odd, before='')}\n```\nAfter."))
        self.assertIn("### 1. A name", page)
        self.assertIn("| **A (recommended):** a \\| b | one; two | Not said |", page)
        self.assertEqual((page.count("| **"), "**C:**" in page), (3, True))
        for never in (flow.WAITING, "</details>", "```"):
            self.assertNotIn(never, page)

    def test_secrets_are_hidden_wherever_they_are(self):
        begin, end = ("-----BEGIN RSA PRIVATE " + "KEY-----", "-----END RSA PRIVATE " + "KEY-----")
        spread = answer({**LINK, "name": begin, "problem": f"material {end}"})
        escaped = answer({**LINK, "problem": f"{begin} material {end}"}).replace("-----BEGIN", "\\u002d----BEGIN")
        for text in (spread, escaped, answer({**LINK, "problem": f"{begin}\nmaterial"})):
            why, found = asking.split(text)
            for shown in (asking.page(why, found), asking.told(why, found)):
                self.assertNotIn("material", shown)
                self.assertIn("(hidden)", shown)

    def test_the_dashboard_says_why_and_not_the_heading(self):
        for text in (asking.page("It broke.", asking.read([LINK])), asking.page("It broke.", []), "**This is waiting for you.**\n\nIt broke."):
            self.assertEqual(flow.question(text), "It broke.")


if __name__ == "__main__":
    unittest.main()

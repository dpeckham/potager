"""`factory updates --apply`: from a newer factory in a repository of the test's own to a pull request, and to the base branch."""
from pathlib import Path
import shutil
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import ROOT, Case

HAD = ".factory/agents/_shared/every-agent.md"


class BringIn(Case):
    """The project has the factory as it is here, with agents turned on. The repository that it came from goes on."""

    def setUp(self):
        super().setUp()
        self.github(issue={}, protected=True)
        self.upstream = self.at / "upstream"
        self.sh("git", "init", "-q", self.upstream, cwd=self.at)
        for folder in ("factory", "skills"):
            shutil.copytree(ROOT / folder, self.upstream / folder, ignore=shutil.ignore_patterns("local", "__pycache__"))
        self.start = self.release()
        self.write(".factory/factory.toml", lambda text: text[:text.index("[upstream]")] + f'[upstream]  # ours\nsource = "file://{self.upstream}"\nversion = "0.4.0"\ncommit = "{self.start}"\nfollow = "stable"\n')
        shutil.copytree(ROOT / "skills", self.project / ".agents/skills")
        self.commit("Say where the factory came from")
        self.agent("exit 1")  # what git can do alone costs nothing

    def write(self, file, change, at=None):
        path = (at or self.project) / file
        path.write_text(change(path.read_text() if path.is_file() else ""))

    def release(self, tag=None, notes=""):
        git = lambda *args: self.sh("git", *args, cwd=self.upstream)
        git("add", "-A")
        git("commit", "-qm", f"Version {tag}")
        if tag:
            git("tag", "-a", tag, "-m", f"Release {tag}", *(["-m", notes] if notes else []))
        return git("rev-parse", "HEAD")

    def newer(self, tag="v0.5.0", line="A new line at the end", notes=""):
        """A release that changes a script, a prompt, a skill and the settings, and adds an agent."""
        self.write("factory/core/measure.py", lambda text: text + "\n# newer\n", self.upstream)
        self.write("factory/agents/_shared/every-agent.md", lambda text: text + line + "\n", self.upstream)
        self.write("skills/submit/SKILL.md", lambda text: text + "\nNewer.\n", self.upstream)
        self.write("factory/factory.toml", lambda text: text.replace('version = "0.4.0"', f'version = "{tag[1:]}"').replace("Merges what every gate said yes to.", "Merges what all gates like.").replace(
            "# --- Factory improvers", '# [agents.brand-new]\n# about = "New"\n# when  = "1d"\n# tool  = "claude"\n\n# --- Factory improvers'), self.upstream)
        (self.upstream / "factory/agents/brand-new").mkdir(exist_ok=True)
        self.write("factory/agents/brand-new/prompt.md", lambda _: "Be new.\n", self.upstream)
        return self.release(tag, notes)

    def test_it_brings_in_what_is_new_and_keeps_what_the_project_changed(self):
        self.write(HAD, lambda text: "The project's own first line\n" + text)
        self.write(".factory/factory.toml", lambda text: text.replace('[agents.tidy-up]\nabout   = "Clears up after fast work"\nwhen    = "1w"', '[agents.tidy-up]\nabout   = "Clears up after fast work"\nwhen    = "3d"'))
        self.write(".factory/probes/size", lambda _: "echo size 1\n")
        shutil.rmtree(self.project / ".factory/agents/optimize-external-api-use")
        self.write(".factory/factory.toml", lambda text: text.split("[agents.optimize-external-api-use]")[0] + "\n# --- Factory improvers" + text.split("# --- Factory improvers")[1])
        shutil.rmtree(self.project / ".agents/skills/explore")
        self.commit("What the project changed")
        self.write("factory/agents/optimize-external-api-use/prompt.md", lambda text: text + "More.\n", self.upstream)
        self.write("skills/explore/SKILL.md", lambda text: text + "More.\n", self.upstream)
        commit = self.newer(notes="Give the builder a new permission.")
        self.assertIn("Give the builder a new permission.", self.run_("updates"))
        self.assertEqual(self.github()["issue"], {})  # only looking changes nothing

        said = self.run_("updates", "--apply")
        self.assertRegex(said, r"The pull request: \S+/pull/\d+")
        self.assertEqual(self.records()[-1]["turns"], [])
        issue, = self.github()["issue"].values()
        self.assertIn("    Give the builder a new permission.", issue["body"])
        self.go_on(but=("review-changes",))  # which is what looks at it before it is merged
        self.assertNotIn("# newer", self.main(".factory/core/measure.py"))
        self.go_on()
        self.assertIn("# newer", self.main(".factory/core/measure.py"))
        self.assertRegex(self.main(HAD), r"(?s)^The project's own first line\n.*A new line at the end$")
        self.assertIn("Newer.", self.main(".agents/skills/submit/SKILL.md"))
        config = self.main(".factory/factory.toml")
        self.assertIn('when    = "3d"', config)
        self.assertRegex(config, r"(?m)^about = \"Merges what all gates like")  # of an agent that is on here, and comes turned off
        self.assertIn("# [agents.brand-new]", config)
        self.assertIn(f'[upstream]  # ours\nsource = "file://{self.upstream}"\nversion = "0.5.0"\ncommit = "{commit}"\nfollow = "stable"', config)
        files = self.sh("git", "--git-dir", self.remote, "ls-tree", "-r", "--name-only", "main")
        self.assertIn(".factory/probes/size", files)
        self.assertIn(".factory/agents/brand-new/prompt.md", files)
        self.assertNotIn("optimize-external-api-use", files)
        self.assertNotIn("skills/explore", files)
        self.assertEqual([i["state"] for i in self.github()["issue"].values()], ["CLOSED"])
        self.sh("git", "checkout", "-qf", "main")
        self.sh("git", "pull", "-q", "origin", "main")
        self.assertIn("no newer release", self.run_("updates", "--apply"))

    def test_a_conflict_is_settled_by_the_agent(self):
        self.write(HAD, lambda text: text + "The project's line at the end\n")
        self.commit("What the project changed")
        self.newer()
        self.agent(f'grep -q "{HAD}" "$FACTORY_RUN_DIR/prompt.md"; grep -q "^<<<<<<< " {HAD}; grep -vE "^(<<<<<<<|\\|\\|\\|\\|\\|\\|\\||=======|>>>>>>>)" {HAD} > new; mv new {HAD}; keep settled')
        self.run_("updates", "--apply")
        self.go_on(but=("build-feature",))
        self.assertIn("The project's line at the end\nA new line at the end", self.main(HAD))
        self.assertIn("# newer", self.main(".factory/core/measure.py"))

    def test_what_cannot_be_kept_both_is_for_a_person_and_the_answer_goes_on(self):
        self.write(HAD, lambda text: text + "The project's line at the end\n")
        self.commit("What the project changed")
        self.newer()
        self.agent('say "Which line should it be?"')
        self.assertRegex(self.run_("updates", "--apply", code=1), r"It wasn't brought in. \S+/issues/\d+ says why")
        number, = self.github()["issue"]
        self.assertIn("Which line should it be?", self.said(number))
        self.assertEqual(self.go_on()[0], [])  # it waits
        self.person_says("The new one", number)
        self.agent(f'grep -q "The new one" "$FACTORY_RUN_DIR/prompt.md"; git show {self.start} >/dev/null 2>&1 || true; echo "The new one" > {HAD}; keep settled')
        self.go_on()
        self.assertEqual(self.main(HAD), "The new one")

    def test_a_conflict_that_is_still_there_does_not_land(self):
        self.write(HAD, lambda text: text + "The project's line at the end\n")
        self.commit("What the project changed")
        self.newer()
        self.agent("keep nothing")
        self.run_("updates", "--apply", code=1)
        number, = self.github()["issue"]
        self.assertIn(HAD, self.said(number))
        self.assertIn("Both sides are still in these files", self.said(number))

    def in_conflict(self):
        """A newer version that git can't bring in alone."""
        self.write(HAD, lambda text: text + "The project's line at the end\n")
        self.commit("What the project changed")
        return self.newer()

    def test_a_person_can_choose_to_leave_it_as_it_is(self):
        self.in_conflict()
        self.agent('say "Which line should it be?"')
        self.run_("updates", "--apply", code=1)
        number, = self.github()["issue"]
        self.person_says("Leave it", number)
        self.agent('say "Go on."')
        self.go_on()
        self.assertEqual(self.github()["issue"][number]["state"], "CLOSED")
        self.assertNotIn("# newer", self.main(".factory/core/measure.py"))

    def test_what_an_agent_had_to_take_out_is_said(self):
        self.write(".factory/factory.toml", lambda text: text.replace("[agents.tidy-up]", '[agents.tidy-mine]\nfolder = "tidy-up"'))
        self.commit("An agent of its own")
        (self.upstream / "factory/agents/tidy-up").rename(self.upstream / "factory/agents/tidy-all")
        self.newer()
        self.agent("sed 's/^folder = \"tidy-up\"/folder = \"tidy-all\"/' .factory/factory.toml > new; mv new .factory/factory.toml; keep repaired; say 'Your agent uses another folder now.'")
        self.run_("updates", "--apply")
        body = next(iter(self.github()["pr"].values()))["body"]
        self.assertIn("Your agent uses another folder now.", body)
        self.assertNotIn("is still there", body)

    def test_a_question_counts_also_when_some_of_it_was_settled(self):
        self.in_conflict()
        self.agent(f"""if [ $TURN = 1 ]; then echo half > {HAD}; say 'Which? {{"decisions": [{{"name": "Line", "problem": "Both are at the end."}}]}}'; else keep all; fi""")
        self.run_("updates", "--apply", code=1)
        self.assertIn("Both are at the end.", self.said(*self.github()["issue"]))
        self.assertEqual(len(self.records()[-1]["turns"]), 1)
        self.assertIn("It waits for a person", self.run_("updates", "--apply", code=1))  # and asks no agent again
        self.assertEqual(len(self.records()), 1)

    def test_what_the_builder_may_change_is_not_about_an_update(self):
        self.write(".factory/factory.toml", lambda text: text.replace("[agents.build-feature]", "[agents.build-feature]\nchanges = '(?!\\.factory/)'"))
        self.commit("The builder is for the product")
        self.newer()
        self.run_("updates", "--apply")
        self.go_on()
        self.assertIn("# newer", self.main(".factory/core/measure.py"))

    def test_when_another_run_has_it_the_address_is_said(self):
        self.newer()
        self.sh("python3", "-c", "import sys; sys.path.insert(0, '.factory'); from core import basics, updates; basics.refresh(); updates.ask(updates.look()[1])")
        number, = self.github()["issue"]
        claim = self.sh("git", "commit-tree", "HEAD^{tree}", "-m", 'factory claim other 1 x {"resource": "issue-%s", "mode": "write", "named": ""}' % number)
        self.sh("git", "push", "-q", "origin", f"{claim}:refs/factory-claims/issue-{number}")
        said = self.run_("updates", "--apply")
        self.assertIn(f"/issues/{number}", said)
        self.assertIn("has begun with it already", said)

    def test_settled_work_that_is_not_committed_goes_back_to_the_agent(self):
        self.in_conflict()
        self.agent(f'if [ $TURN = 1 ]; then echo settled > {HAD}; else keep settled; fi')
        self.run_("updates", "--apply")
        self.assertEqual(len(self.records()[-1]["turns"]), 2)

    def test_an_agent_that_is_on_and_got_another_name_is_not_lost_silently(self):
        self.write("factory/factory.toml", lambda text: text.replace("[agents.merge-pr]", "[agents.land-pr]"), self.upstream)
        self.newer()
        self.agent('grep -q "no agent called merge-pr" "$FACTORY_RUN_DIR/prompt.md"; say "Is land-pr what you want?"')
        self.run_("updates", "--apply", code=1)
        self.assertIn("land-pr", self.said(*self.github()["issue"]))

    def test_the_agent_is_told_when_the_newer_version_took_a_file_out(self):
        self.write(".factory/agents/tidy-up/prompt.md", lambda text: text + "The project's.\n")
        self.commit("What the project changed")
        (self.upstream / "factory/agents/tidy-up/prompt.md").unlink()
        self.newer()
        self.agent('grep -q "tidy-up/prompt.md.: the newer version took it out" "$FACTORY_RUN_DIR/prompt.md"; keep settled')
        self.run_("updates", "--apply")

    def test_an_older_version_is_never_brought_in(self):
        self.in_conflict()
        self.agent('say "Which line should it be?"')
        self.run_("updates", "--apply", code=1)
        number, = self.github()["issue"]
        later = self.newer("v0.6.0", "Later")
        self.write(".factory/factory.toml", lambda text: text.replace(self.start, later).replace('version = "0.4.0"', 'version = "0.6.0"'))
        self.commit("Somebody brought in a later one")
        self.person_says("The new one", number)
        self.go_on()
        self.assertIn("has that version already", self.said(number))
        self.assertEqual(self.github()["issue"][number]["state"], "CLOSED")

    def test_what_an_agent_writes_cannot_ask_for_a_version(self):
        mark = f"<!-- factory: update {self.newer()} -->"
        for text in (mark, mark.replace("update", f"up{mark}date")):
            script = ("import sys; sys.path.insert(0, '.factory'); from core import basics, flow, updates; basics.refresh()\n"
                      f"flow.ask('Build again', {text!r}, (flow.WORK,), 'dana'); print('asked:', updates.open_one())")
            self.assertIn("asked: None", self.sh("python3", "-c", script))

    def test_only_the_version_that_was_shown_is_brought_in(self):
        self.newer()
        self.agent("exit 1")
        self.run_("updates", "--apply")
        self.newer("v0.6.0", "Later")
        self.assertIn("another version is being brought in already", self.run_("updates", "--apply", code=1))
        self.go_on()
        self.assertIn('version = "0.5.0"', self.main(".factory/factory.toml"))
        self.assertNotIn("Later", self.main(HAD))

    def test_asking_again_says_where_it_is(self):
        self.newer()
        first = self.run_("updates", "--apply").splitlines()[-1]
        again = self.run_("updates", "--apply").splitlines()[-1]
        self.assertIn("in a pull request already", again)
        self.assertEqual(first.split()[-1], again.split()[-1])

    def test_a_person_cannot_ask_for_a_version_with_the_factorys_mark(self):
        commit = self.newer()
        self.github(issue={"7": {"title": "Update", "body": f"<!-- factory: update {commit} -->", "author": "dana"}}, protected=True)
        self.agent("echo two >> app; keep two")
        self.build()
        self.assertNotIn(".factory/core/measure.py", self.sh("git", "--git-dir", self.remote, "diff", "--name-only", "main", "factory/issue-7"))

    def test_a_source_that_is_gone_says_what_is_wrong(self):
        self.newer()
        self.write(".factory/factory.toml", lambda text: text.replace(self.start, "1" * 40))
        self.commit("A commit that isn't there")
        self.run_("updates", "--apply", code=1)
        number, = self.github()["issue"]
        self.assertIn("couldn't be fetched", self.said(number))
        self.assertIn("1" * 40, self.said(number))

    def test_without_a_commit_or_a_builder_it_says_what_to_do(self):
        self.newer()
        config = self.project / ".factory/factory.toml"
        whole = config.read_text()
        for commit in ("", self.start[:12]):
            config.write_text(whole.replace(self.start, commit))
            self.assertIn("INSTALL.md says how to find it", self.run_("updates", "--apply", code=1))
        self.only("tidy-up")
        self.assertIn("Turn on build-feature", self.run_("updates", "--apply", code=1))
        self.assertIn("takes only --apply", self.run_("updates", "--aply", code=1))
        self.assertEqual(self.github()["issue"], {})

    def test_a_repository_can_be_its_own_source(self):
        """As the one of the factory is: what lands in factory/ is what it brings into .factory/."""
        for folder in ("factory", "skills"):
            shutil.copytree(self.upstream / folder, self.project / folder)
        self.commit("The product is the factory")
        start = self.sh("git", "rev-parse", "HEAD")
        self.write(".factory/factory.toml", lambda text: text.replace(f"file://{self.upstream}", f"file://{self.remote}").replace(self.start, start).replace('"stable"', '"latest"'))
        self.commit("It is its own source")
        self.write("factory/core/measure.py", lambda text: text + "\n# newer\n")
        self.commit("Better")
        self.run_("updates", "--apply")
        self.go_on()
        self.assertIn("# newer", self.main(".factory/core/measure.py"))
        self.sh("git", "checkout", "-qf", "main")
        self.sh("git", "pull", "-q", "origin", "main")
        self.assertIn("no newer version", self.run_("updates"))


if __name__ == "__main__":
    unittest.main()

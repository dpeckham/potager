"""`potager updates --apply`: from a newer potager in a repository of the test's own to a pull request, and to the base branch."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import ROOT, Case, free_port

HAD = ".potager/agents/_shared/every-agent.md"


class BringIn(Case):
    """The project has the potager as it is here, with agents turned on. The repository that it came from goes on."""

    def setUp(self):
        super().setUp()
        self.github(issue={}, protected=True)
        self.upstream = self.at / "upstream"
        self.sh("git", "init", "-q", self.upstream, cwd=self.at)
        for folder in ("potager", "skills"):
            shutil.copytree(ROOT / folder, self.upstream / folder, ignore=shutil.ignore_patterns("local", "__pycache__"))
        self.start = self.release()
        self.write(".potager/potager.toml", lambda text: text[:text.index("[upstream]")] + f'[upstream]  # ours\nsource = "file://{self.upstream}"\nversion = "0.4.0"\ncommit = "{self.start}"\nfollow = "stable"\n')
        shutil.copytree(ROOT / "skills", self.project / ".agents/skills")
        self.commit("Say where the potager came from")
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
        self.write("potager/core/measure.py", lambda text: text + "\n# newer\n", self.upstream)
        self.write("potager/agents/_shared/every-agent.md", lambda text: text + line + "\n", self.upstream)
        self.write("skills/submit/SKILL.md", lambda text: text + "\nNewer.\n", self.upstream)
        self.write("potager/potager.toml", lambda text: text.replace('version = "0.4.0"', f'version = "{tag[1:]}"').replace("Merges what every gate said yes to.", "Merges what all gates like.").replace(
            "# --- Potager improvers", '# [agents.brand-new]\n# about = "New"\n# when  = "1d"\n# tool  = "claude"\n\n# --- Potager improvers'), self.upstream)
        (self.upstream / "potager/agents/brand-new").mkdir(exist_ok=True)
        self.write("potager/agents/brand-new/prompt.md", lambda _: "Be new.\n", self.upstream)
        return self.release(tag, notes)

    def test_it_brings_in_what_is_new_and_keeps_what_the_project_changed(self):
        self.write(HAD, lambda text: "The project's own first line\n" + text)
        self.write(".potager/potager.toml", lambda text: text.replace('[agents.tidy-up]\nabout   = "Clears up after fast work"\nwhen    = "1w"', '[agents.tidy-up]\nabout   = "Clears up after fast work"\nwhen    = "3d"'))
        self.write(".potager/probes/size", lambda _: "echo size 1\n")
        shutil.rmtree(self.project / ".potager/agents/optimize-external-api-use")
        self.write(".potager/potager.toml", lambda text: text.split("[agents.optimize-external-api-use]")[0] + "\n# --- Potager improvers" + text.split("# --- Potager improvers")[1])
        shutil.rmtree(self.project / ".agents/skills/explore")
        self.commit("What the project changed")
        self.write("potager/agents/optimize-external-api-use/prompt.md", lambda text: text + "More.\n", self.upstream)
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
        self.assertNotIn("# newer", self.main(".potager/core/measure.py"))
        self.go_on()
        self.assertIn("# newer", self.main(".potager/core/measure.py"))
        self.assertRegex(self.main(HAD), r"(?s)^The project's own first line\n.*A new line at the end$")
        self.assertIn("Newer.", self.main(".agents/skills/submit/SKILL.md"))
        config = self.main(".potager/potager.toml")
        self.assertIn('when    = "3d"', config)
        self.assertRegex(config, r"(?m)^about = \"Merges what all gates like")  # of an agent that is on here, and comes turned off
        self.assertIn("# [agents.brand-new]", config)
        self.assertIn(f'[upstream]  # ours\nsource = "file://{self.upstream}"\nversion = "0.5.0"\ncommit = "{commit}"\nfollow = "stable"', config)
        files = self.sh("git", "--git-dir", self.remote, "ls-tree", "-r", "--name-only", "main")
        self.assertIn(".potager/probes/size", files)
        self.assertIn(".potager/agents/brand-new/prompt.md", files)
        self.assertNotIn("optimize-external-api-use", files)
        self.assertNotIn("skills/explore", files)
        self.assertEqual([i["state"] for i in self.github()["issue"].values()], ["CLOSED"])
        self.sh("git", "checkout", "-qf", "main")
        self.sh("git", "pull", "-q", "origin", "main")
        self.assertIn("no newer release", self.run_("updates", "--apply"))

    def before_reminder(self):
        for directory in (self.upstream / "skills", self.project / ".agents/skills"):
            (directory / "submit/reminder.md").unlink()
            (directory / "submit/SKILL.md").write_text("The old instructions.\n")
        old = self.release()
        self.write(".potager/potager.toml", lambda text: text.replace(self.start, old).replace("[numbers]", '[issues]\nrequire_label = "choose"\n[pull_requests]\nrequire_label = "ready"\n[numbers]'))
        self.commit("An older installation")
        shutil.copytree(ROOT / "skills/submit", self.upstream / "skills/submit", dirs_exist_ok=True)

    def test_pickup_instructions_reach_an_existing_project_once_and_keep_its_own_words(self):
        self.before_reminder()
        self.write("AGENTS.md", lambda _: "# Our project\n\nKeep this.")
        self.write("CLAUDE.md", lambda _: "# Our other instructions\n")
        self.commit("Project instructions")
        for version in ("v0.5.0", "v0.6.0"):
            self.newer(version)
            self.run_("updates", "--apply")
            self.go_on()
            self.sh("git", "pull", "-q", "--ff-only", "origin", "main")
            for path, original in (("AGENTS.md", "# Our project\n\nKeep this."), ("CLAUDE.md", "# Our other instructions")):
                text = self.main(path)
                self.assertTrue(text.startswith(original + "\n\n"))
                self.assertEqual(text.count(".agents/skills/submit/SKILL.md"), 1)
                self.assertIn(".potager/potager.toml", text)
            self.assertIn("require_label", self.main(".agents/skills/submit/SKILL.md"))
            self.assertIn('require_label = "choose"', self.main(".potager/potager.toml"))
        self.assertTrue(all({"name": "choose"} in issue["labels"] for issue in self.github()["issue"].values()))
        self.assertTrue(all({"name": "ready"} in pr["labels"] for pr in self.github()["pr"].values()))

    def older_updater(self):
        self.before_reminder()
        self.newer()
        # Older updaters bring in the skill but leave the project's root files alone.
        self.sh("python3", "-c", "import sys; sys.path.insert(0, '.potager'); from core import commands, updates; updates.remind = lambda git, tree: tree; sys.exit(commands.find_updates('--apply'))")
        self.go_on()
        self.sh("git", "pull", "-q", "--ff-only", "origin", "main")
        self.assertEqual(len(self.github()["pr"]), 1)

    def restart(self):
        self.sh("python3", "-c", "import sys; sys.path.insert(0, '.potager'); from core.loop import Loop; loop = Loop(); loop.start = lambda *a: None; loop.look()")

    def test_a_restart_after_an_older_updater_proposes_the_reminder_once(self):
        (self.project / "CLAUDE.md").symlink_to("AGENTS.md")
        self.older_updater()
        self.restart()
        self.restart()
        self.assertEqual(len(self.github()["pr"]), 2)
        pull = self.github()["pr"]["3"]
        self.assertEqual((pull["headRefName"], pull["labels"]), ("potager/submit-reminder", [{"name": "ready"}]))
        self.assertEqual(self.sh("git", "--git-dir", self.remote, "diff", "--name-only", "main", pull["headRefName"]), "AGENTS.md")
        self.assertEqual(self.go_on()[0], ["check-pr", "merge-pr", "review-changes"])
        self.assertEqual(self.main("AGENTS.md"), (ROOT / "skills/submit/reminder.md").read_text().strip())
        self.assertEqual(self.main("CLAUDE.md"), "AGENTS.md")
        self.restart()
        self.assertEqual(len(self.github()["pr"]), 2)

    def test_two_machines_propose_the_reminder_once_and_closing_it_is_final(self):
        self.write("AGENTS.md", lambda _: "# Our instructions")
        self.older_updater()
        self.sh("python3", "-c", """import sys, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.potager')
from core import basics, flow, updates
basics.refresh()
both, original = threading.Barrier(2), flow.everybodys
def together(*args):
    answer = original(*args)
    both.wait(timeout=10)  # both saw that nobody had proposed it
    return answer
flow.everybodys = together
with ThreadPoolExecutor(2) as pool:
    list(pool.map(lambda _: updates.follow_up(), range(2)))""")
        data = self.github()
        self.assertEqual(len(data["pr"]), 2)
        pull = data["pr"]["3"]
        pull["state"] = "CLOSED"
        self.github(**data)
        self.sh("git", "push", "-q", "origin", ":" + pull["headRefName"])
        self.restart()
        self.assertEqual(len(self.github()["pr"]), 2)
        self.newer("v0.6.0")
        self.run_("updates", "--apply")
        self.go_on()
        self.assertEqual(self.main("AGENTS.md"), "# Our instructions")

    def test_a_fresh_install_does_not_start_a_reminder_pull_request(self):
        self.restart()
        self.assertNotIn("pr", self.github())

    def test_an_update_respects_a_removed_submit_skill(self):
        shutil.rmtree(self.project / ".agents/skills/submit")
        self.commit("This project doesn't use submit")
        self.newer()
        self.run_("updates", "--apply")
        self.go_on()
        self.assertEqual(self.sh("git", "--git-dir", self.remote, "ls-tree", "main", "AGENTS.md"), "")

    def test_a_conflict_is_settled_by_the_agent(self):
        self.write(HAD, lambda text: text + "The project's line at the end\n")
        self.commit("What the project changed")
        self.newer()
        self.agent(f'grep -q "{HAD}" "$POTAGER_RUN_DIR/prompt.md"; grep -q "^<<<<<<< " {HAD}; grep -vE "^(<<<<<<<|\\|\\|\\|\\|\\|\\|\\||=======|>>>>>>>)" {HAD} > new; mv new {HAD}; keep settled')
        self.run_("updates", "--apply")
        self.go_on(but=("build-feature",))
        self.assertIn("The project's line at the end\nA new line at the end", self.main(HAD))
        self.assertIn("# newer", self.main(".potager/core/measure.py"))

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
        self.agent(f'grep -q "The new one" "$POTAGER_RUN_DIR/prompt.md"; git show {self.start} >/dev/null 2>&1 || true; echo "The new one" > {HAD}; keep settled')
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
        self.assertNotIn("# newer", self.main(".potager/core/measure.py"))

    def test_what_an_agent_had_to_take_out_is_said(self):
        self.write(".potager/potager.toml", lambda text: text.replace("[agents.tidy-up]", '[agents.tidy-mine]\nfolder = "tidy-up"'))
        self.commit("An agent of its own")
        (self.upstream / "potager/agents/tidy-up").rename(self.upstream / "potager/agents/tidy-all")
        self.newer()
        self.agent("sed 's/^folder = \"tidy-up\"/folder = \"tidy-all\"/' .potager/potager.toml > new; mv new .potager/potager.toml; keep repaired; say 'Your agent uses another folder now.'")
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
        self.write(".potager/potager.toml", lambda text: text.replace("[agents.build-feature]", "[agents.build-feature]\nchanges = '(?!\\.potager/)'"))
        self.commit("The builder is for the product")
        self.newer()
        self.run_("updates", "--apply")
        self.go_on()
        self.assertIn("# newer", self.main(".potager/core/measure.py"))

    def test_when_another_run_has_it_the_address_is_said(self):
        self.newer()
        self.sh("python3", "-c", "import sys; sys.path.insert(0, '.potager'); from core import basics, updates; basics.refresh(); updates.ask(updates.look()[1])")
        number, = self.github()["issue"]
        claim = self.sh("git", "commit-tree", "HEAD^{tree}", "-m", 'potager claim other 1 x {"resource": "issue-%s", "mode": "write", "named": ""}' % number)
        self.sh("git", "push", "-q", "origin", f"{claim}:refs/potager-claims/issue-{number}")
        said = self.run_("updates", "--apply")
        self.assertIn(f"/issues/{number}", said)
        self.assertIn("has begun with it already", said)

    def test_settled_work_that_is_not_committed_goes_back_to_the_agent(self):
        self.in_conflict()
        self.agent(f'if [ $TURN = 1 ]; then echo settled > {HAD}; else keep settled; fi')
        self.run_("updates", "--apply")
        self.assertEqual(len(self.records()[-1]["turns"]), 2)

    def test_an_agent_that_is_on_and_got_another_name_is_not_lost_silently(self):
        self.write("potager/potager.toml", lambda text: text.replace("[agents.merge-pr]", "[agents.land-pr]"), self.upstream)
        self.newer()
        self.agent('grep -q "no agent called merge-pr" "$POTAGER_RUN_DIR/prompt.md"; say "Is land-pr what you want?"')
        self.run_("updates", "--apply", code=1)
        self.assertIn("land-pr", self.said(*self.github()["issue"]))

    def test_the_agent_is_told_when_the_newer_version_took_a_file_out(self):
        self.write(".potager/agents/tidy-up/prompt.md", lambda text: text + "The project's.\n")
        self.commit("What the project changed")
        (self.upstream / "potager/agents/tidy-up/prompt.md").unlink()
        self.newer()
        self.agent('grep -q "tidy-up/prompt.md.: the newer version took it out" "$POTAGER_RUN_DIR/prompt.md"; keep settled')
        self.run_("updates", "--apply")

    def test_an_older_version_is_never_brought_in(self):
        self.in_conflict()
        self.agent('say "Which line should it be?"')
        self.run_("updates", "--apply", code=1)
        number, = self.github()["issue"]
        later = self.newer("v0.6.0", "Later")
        self.write(".potager/potager.toml", lambda text: text.replace(self.start, later).replace('version = "0.4.0"', 'version = "0.6.0"'))
        self.commit("Somebody brought in a later one")
        self.person_says("The new one", number)
        self.go_on()
        self.assertIn("has that version already", self.said(number))
        self.assertEqual(self.github()["issue"][number]["state"], "CLOSED")

    def test_what_an_agent_writes_cannot_ask_for_a_version(self):
        mark = f"<!-- potager: update {self.newer()} -->"
        for text in (mark, mark.replace("update", f"up{mark}date")):
            script = ("import sys; sys.path.insert(0, '.potager'); from core import basics, flow, updates; basics.refresh()\n"
                      f"flow.ask('Build again', {text!r}, (flow.WORK,), 'dana'); print('asked:', updates.open_one())")
            self.assertIn("asked: None", self.sh("python3", "-c", script))

    def test_only_the_version_that_was_shown_is_brought_in(self):
        self.newer()
        self.agent("exit 1")
        self.run_("updates", "--apply")
        self.newer("v0.6.0", "Later")
        self.assertIn("another version is being brought in already", self.run_("updates", "--apply", code=1))
        self.go_on()
        self.assertIn('version = "0.5.0"', self.main(".potager/potager.toml"))
        self.assertNotIn("Later", self.main(HAD))

    def test_asking_again_says_where_it_is(self):
        self.newer()
        first = self.run_("updates", "--apply").splitlines()[-1]
        again = self.run_("updates", "--apply").splitlines()[-1]
        self.assertIn("in a pull request already", again)
        self.assertEqual(first.split()[-1], again.split()[-1])

    def test_a_person_cannot_ask_for_a_version_with_the_potagers_mark(self):
        commit = self.newer()
        self.github(issue={"7": {"title": "Update", "body": f"<!-- potager: update {commit} -->", "author": "dana"}}, protected=True)
        self.agent("echo two >> app; keep two")
        self.build()
        self.assertNotIn(".potager/core/measure.py", self.sh("git", "--git-dir", self.remote, "diff", "--name-only", "main", "potager/issue-7"))

    def test_a_source_that_is_gone_says_what_is_wrong(self):
        self.newer()
        self.write(".potager/potager.toml", lambda text: text.replace(self.start, "1" * 40))
        self.commit("A commit that isn't there")
        self.run_("updates", "--apply", code=1)
        number, = self.github()["issue"]
        self.assertIn("couldn't be fetched", self.said(number))
        self.assertIn("1" * 40, self.said(number))

    def test_without_a_commit_or_a_builder_it_says_what_to_do(self):
        self.newer()
        config = self.project / ".potager/potager.toml"
        whole = config.read_text()
        for commit in ("", self.start[:12]):
            config.write_text(whole.replace(self.start, commit))
            self.assertIn("INSTALL.md says how to find it", self.run_("updates", "--apply", code=1))
        self.only("tidy-up")
        self.assertIn("Turn on build-feature", self.run_("updates", "--apply", code=1))
        self.assertIn("takes only --apply", self.run_("updates", "--aply", code=1))
        self.assertEqual(self.github()["issue"], {})

    def test_a_repository_can_be_its_own_source(self):
        """As the one of the potager is: what lands in potager/ is what it brings into .potager/."""
        for folder in ("potager", "skills"):
            shutil.copytree(self.upstream / folder, self.project / folder)
        self.commit("The product is the potager")
        start = self.sh("git", "rev-parse", "HEAD")
        self.write(".potager/potager.toml", lambda text: text.replace(f"file://{self.upstream}", f"file://{self.remote}").replace(self.start, start).replace('"stable"', '"latest"'))
        self.commit("It is its own source")
        self.write("potager/core/measure.py", lambda text: text + "\n# newer\n")
        self.commit("Better")
        self.run_("updates", "--apply")
        self.go_on()
        self.assertIn("# newer", self.main(".potager/core/measure.py"))
        self.sh("git", "checkout", "-qf", "main")
        self.sh("git", "pull", "-q", "origin", "main")
        self.assertIn("no newer version", self.run_("updates"))

    # --- the agent that does it without a click

    def update_potager(self, follow="", code=0):
        self.turn_on("update-potager")
        if follow:
            self.write(".potager/potager.toml", lambda text: text.replace('follow = "stable"     # its own', f'follow = "{follow}"     # its own'))
        said = self.run_("run", "update-potager", code=code)
        return said if code else self.records()[-1]["said"]

    def test_the_agent_asks_for_a_release_and_the_builder_brings_it_in(self):
        self.newer()
        self.assertIn("Asked for 0.5.0", self.update_potager())
        self.assertIn("being brought in already", self.run_("run", "update-potager", code=10))
        self.go_on()
        self.assertIn('version = "0.5.0"', self.main(".potager/potager.toml"))
        self.assertIn("asked for before", self.run_("run", "update-potager", code=10))  # nor again when it was taken out
        self.assertEqual(len(self.github()["issue"]), 1)

    def test_the_agent_leaves_notes_to_a_person(self):
        self.newer(notes="Give the builder a new permission.")
        self.assertIn("left to the button", self.update_potager(code=10))
        self.assertEqual(self.github()["issue"], {})

    def test_the_agent_follows_what_it_is_told_itself(self):
        self.write("potager/core/measure.py", lambda text: text + "\n# newer\n", self.upstream)
        self.release()
        self.assertIn("no release of the potager yet", self.update_potager(code=10))
        self.assertIn("under [agents.update-potager]", self.run_("run", "update-potager", code=10))
        self.assertIn("Asked for commit", self.update_potager("latest"))
        self.assertIn("no release of the potager yet", self.run_("updates"))  # which goes by [upstream]

    def test_the_agent_reads_the_source_as_the_person_and_not_as_the_app(self):
        self.newer()
        self.env["GH_TOKEN"] = "the-persons-own"
        self.write(".potager/agents/update-potager/run", lambda text: text.replace("said, new =", "assert 'the-persons-own' not in str(os.environ)\nsaid, new ="))
        self.write(".potager/potager.toml", lambda text: text.replace(f"file://{self.upstream}", "https://source.example/potager"))
        self.sh("git", "config", "--global", f"url.file://{self.upstream}.insteadOf", "https://source.example/potager")
        self.assertIn("Asked for 0.5.0", self.update_potager())

    # --- the button on the dashboard

    def page(self, more="", live=True):
        """Starts the dashboard, and returns what asks it: (path, how) gives (code, text). `live` is whether a potager seems to run here."""
        port = free_port()
        self.this_machine(f"[dashboard]\nport = {port}\n{more}")
        script = f"import os, sys; sys.path.insert(0, '.potager'); from core import dashboard, loop\nif {live}: loop.live = lambda: {{'running': [], 'started': {{}}, 'reload': False}}\ndashboard.serve('--quiet')"
        server = subprocess.Popen([sys.executable, "-c", script], cwd=self.project, env=self.env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        self.assertIn("/api", server.stdout.readline())

        def ask(path, method="GET", **headers):
            headers = {"Host": f"localhost:{port}", "X-Potager": "run", "Origin": f"http://localhost:{port}", **{name.replace("_", "-"): value for name, value in headers.items()}}
            try:
                with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, headers=headers), timeout=60) as answer:
                    return answer.status, answer.read().decode()
            except urllib.error.HTTPError as wrong:
                with wrong:
                    return wrong.code, wrong.read().decode()
        return ask

    def shown(self, ask, true):
        """What the page says about a newer potager, once that is so."""
        for _ in range(20):
            found = json.loads(ask("/api?now")[1])
            if true(found["update"]):
                return found["update"]
            time.sleep(1)
        self.fail(f"it never was: {found['update']} {found['potager']}")

    def test_a_click_brings_in_the_version_that_was_shown(self):
        commit = self.newer(notes="Give the builder a new permission.")
        ask = self.page()
        found = self.shown(ask, bool)
        self.assertEqual((found["new"]["name"], found["new"]["commit"], found["coming"], found["cannot"], found["by_hand"]), ("0.5.0", commit, None, "", ""))
        self.assertEqual(found["new"]["notes"], [{"version": "0.5.0", "text": "Give the builder a new permission."}])
        self.assertEqual(self.github()["issue"], {})  # looking changes nothing
        self.newer("v0.6.0", "Later")
        self.assertEqual(ask(f"/api/update/{commit}", "POST")[0], 202)
        self.assertEqual(ask(f"/api/update/{commit}", "POST")[0], 202)  # a second click asks for nothing more
        self.assertEqual(len(self.github()["issue"]), 1)
        self.assertEqual(self.shown(ask, lambda update: update["coming"])["coming"]["commit"], commit)
        self.go_on()
        self.assertIn('version = "0.5.0"', self.main(".potager/potager.toml"))
        self.assertNotIn("Later", self.main(HAD))
        self.shown(ask, lambda update: update is None)  # it landed, and isn't offered again while this checkout is behind

    def test_only_this_machine_may_click(self):
        commit = self.newer()
        ask = self.page('names = ["mini", "localhost.example"]')
        self.shown(ask, bool)
        for others in ({"Host": "mini"}, {"X_Forwarded_For": "100.64.0.9"}, {"Forwarded": "for=100.64.0.9"}, {"Origin": "https://potager.example"}, {"Origin": "null"}):  # the last two are what a proxy that says it is `localhost` passes on
            self.assertFalse(json.loads(ask("/api", **others)[1])["may_update"], others)
            code, why = ask(f"/api/update/{commit}", "POST", **others)
            self.assertEqual((code, "itself can do this" in why), (403, True), others)
        self.assertTrue(json.loads(ask("/api")[1])["may_update"])
        self.assertEqual(ask(f"/api/update/{commit}", "POST", X_Potager="")[0], 403)  # a page somewhere else
        self.assertEqual(ask(f"/api/update/{'1' * 40}", "POST")[0], 409)  # nobody was shown that
        self.assertEqual(self.github()["issue"], {})

    def test_somebody_on_the_network_is_not_this_machine(self):
        """When it has an address there, everything but their own address fits."""
        script = ("import sys; sys.path.insert(0, '.potager'); from core.dashboard import from_here\n"
                  "here = '100.64.0.7'; headers = {'Host': f'{here}:8700', 'Origin': f'http://{here}:8700'}\n"
                  "print(from_here('POST', here, here, headers, {here}), from_here('POST', '100.64.0.9', here, headers, {here}), from_here('POST', here, here, {'Host': here}, {here}))")
        self.assertEqual(self.sh("python3", "-c", script), "True False False")

    def test_a_look_that_breaks_or_hangs_says_so(self):
        script = ("import sys, time; sys.path.insert(0, '.potager'); from core import updates\n"
                  "updates.PATIENCE = 1; watch = updates.Watch(); watch.look(); print(watch.wrong); print(time.time() - watch.at < 5)\n"
                  "updates.look = lambda **how: 1 / 0; watch.look(); print(watch.wrong)")
        self.write(".potager/potager.toml", lambda text: text.replace(f"file://{self.upstream}", "ssh://source.example/potager"))
        self.env["GIT_SSH_COMMAND"] = "sleep 60;"
        start = time.time()
        hung, soon, broke = self.sh("python3", "-c", script).splitlines()
        self.assertLess(time.time() - start, 30)
        self.assertEqual(("gave no answer in 1 seconds" in hung, soon, broke), (True, "True", "ZeroDivisionError: division by zero"))
        self.write(".potager/potager.toml", lambda text: text.replace('version = "0.4.0"', "version = 0.4"))
        self.assertIn("between quotes", self.run_("updates", code=1))

    def test_the_setting_for_others_counts_at_once(self):
        ask = self.page('names = ["mini"]')
        self.assertFalse(json.loads(ask("/api", Host="mini")[1])["may_update"])
        self.write(".potager/local/machine.toml", lambda text: text.replace("[dashboard]", "[dashboard]\nothers_may_update = true"))
        self.assertTrue(json.loads(ask("/api", Host="mini")[1])["may_update"])

    def test_the_page_stays_up_when_the_settings_on_the_base_branch_cannot_be_read(self):
        self.newer()
        ask = self.page()
        self.shown(ask, bool)
        self.sh("git", "checkout", "-qb", "aside")
        self.write(".potager/potager.toml", lambda text: "[broken\n" + text)
        self.commit("A slip")
        self.sh("git", "checkout", "-q", "main")
        self.shown(ask, lambda update: update is None)

    def test_the_page_stays_up_without_a_source_while_an_update_is_open(self):
        commit = self.newer()
        ask = self.page()
        self.shown(ask, bool)
        self.assertEqual(ask(f"/api/update/{commit}", "POST")[0], 202)
        self.write(".potager/potager.toml", lambda text: text[:text.index("[upstream]")])
        self.assertIsNone(self.shown(ask, lambda update: update and update["coming"])["new"])

    def test_others_may_click_when_the_machine_says_so(self):
        commit = self.newer()
        ask = self.page('names = ["mini"]\nothers_may_update = true')
        self.shown(ask, bool)
        self.assertEqual(ask(f"/api/update/{commit}", "POST", Host="mini")[0], 202)

    def test_the_page_says_what_is_missing_before_the_click(self):
        commit = self.newer()
        self.only("tidy-up")
        self.commit("Nobody builds or reviews")
        ask = self.page()
        found = self.shown(ask, bool)
        self.assertIn("Turn on build-feature", found["cannot"])
        self.assertIn("No agent that reviews is on", found["by_hand"])
        code, why = ask(f"/api/update/{commit}", "POST")
        self.assertEqual((code, "Turn on build-feature" in why), (409, True))

    def test_without_a_potager_that_runs_a_click_does_nothing(self):
        commit = self.newer()
        ask = self.page(live=False)
        self.shown(ask, bool)
        self.assertIn("no potager runs", ask(f"/api/update/{commit}", "POST")[1])
        self.assertEqual(self.github()["issue"], {})

    def test_the_page_looks_once_and_says_when_it_cannot(self):
        self.write(".potager/potager.toml", lambda text: text.replace(f"file://{self.upstream}", f"file://{self.at}/gone"))
        ask = self.page()
        for _ in range(20):
            found = json.loads(ask("/api?now")[1])
            if found["potager"]["unknown"]:
                break
            time.sleep(1)
        self.assertIn("failed", found["potager"]["unknown"])
        self.assertEqual((found["update"], found["potager"]["version"]), (None, "0.4.0"))

    def test_the_source_is_asked_once_in_a_while(self):
        self.newer()
        script = ("import sys; sys.path.insert(0, '.potager'); from core import updates; looks = []; real = updates.look; updates.look = lambda **how: looks.append(1) or real(**how)\n"
                  "watch = updates.Watch(); print(watch.now()); watch.thread.join(); print(watch.now()[0]['name'], watch.now()[0]['name'], len(looks))\n"
                  "watch.at -= updates.KEPT; watch.now(); watch.thread.join(); print(len(looks))")
        self.assertEqual(self.sh("python3", "-c", script).splitlines(), ["(None, '')", "0.5.0 0.5.0 1", "2"])


if __name__ == "__main__":
    unittest.main()

"""What a factory says when it isn't the newest one on the base branch: where it runs, and on the dashboard."""
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest import mock
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case, free_port
import github_app


class Looks(Case):
    """A factory that runs, and somebody else who changes it on the base branch."""
    agents = "check-pr", "merge-pr"

    def setUp(self):
        super().setUp()
        self.agent(f"for _ in $(seq 600); do [ -e {self.at}/go ] && break; sleep 0.1; done; echo two >> app; keep two")
        self.only(*self.agents)
        self.port = free_port()
        self.this_machine(f"[dashboard]\nport = {self.port}")
        self.commit("only the scripts")
        self.other, self.log = self.at / "other", self.at / "loop.log"
        self.sh("git", "clone", "-q", self.remote, self.other)

    def land(self, file=".factory/news.md", text=None, replace=None, date="2026-12-26T12:00:00"):
        """Somebody else changes this file on the base branch."""
        path = self.other / file
        path.write_text(path.read_text().replace(*replace) if replace else text or f"{time.time_ns()}\n")
        self.sh("git", "add", "-A", cwd=self.other)
        self.sh("env", f"GIT_COMMITTER_DATE={date}", "git", "commit", "-qm", "change", cwd=self.other)
        self.sh("git", "push", "-q", "origin", "main", cwd=self.other)

    def start(self, *args):
        with open(self.log, "a") as f:
            process = subprocess.Popen([str(self.project / ".factory/factory"), *args], cwd=self.project, env=self.env, stdout=f, stderr=f)

        def end():
            process.terminate()
            process.wait(60)
        self.addCleanup(end)
        return process

    def until(self, true, what):
        for n in range(600):
            if n % 20 == 0:
                self.look()
            found = true()
            if found:
                return found
            time.sleep(0.1)
        self.fail(f"never {what}:\n{self.log.read_text()}")

    def says(self, text):
        self.until(lambda: text in self.log.read_text(), f"said {text!r}")

    def look(self):
        """Makes the loop look at once."""
        queue = self.project / ".factory/local/loop/asked"
        queue.mkdir(parents=True, exist_ok=True)
        (queue / f"nobody-{time.time_ns()}").touch()  # always another one, since only a change makes it look

    def page(self, part="outdated"):
        """A part of what the dashboard shows. By itself, the notice."""
        def ask():
            try:
                with urllib.request.urlopen(f"http://localhost:{self.port}/api?now", timeout=60) as answer:
                    return json.loads(answer.read())
            except OSError:  # it is starting, or the factory reloads
                return None
        return self.until(ask, "answered")[part]

    def shows(self, *texts):
        def all_of_it():
            said = self.page()
            return said if all(text in json.dumps(said) for text in texts) else None
        return self.until(all_of_it, f"showed {texts}")

    def clears(self):
        self.until(lambda: self.page() is None, "lost its notice")

    def notice(self, state=None):
        return json.loads(self.sh("python3", "-c", "import json, sys; sys.path.insert(0, '.factory'); from core import basics, outdated; basics.refresh(); "
                                                   f"print(json.dumps(outdated.notice({state!r})))").splitlines()[-1])


class Permissions(Looks):
    """An app that lacks a permission is warned about, and the factory goes on."""
    agents = "build-feature", "check-pr", "merge-pr"

    def setUp(self):
        super().setUp()
        (self.at / "go").touch()  # a build needn't wait
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('notify     = ""', 'notify     = "capture"'))
        capture = self.project / ".factory/tools/capture"
        capture.write_text(f'#!/bin/sh\ncat >> "{self.at}/notice"\necho ---sent--- >> "{self.at}/notice"\n')
        capture.chmod(0o755)
        self.commit("tell somebody")
        self.sh("git", "pull", "-q", "origin", "main", cwd=self.other)

    def sent(self):
        path = self.at / "notice"
        return path.read_text().count("lacks a permission") if path.is_file() else 0

    def warns(self, count):
        self.until(lambda: len(self.page("lacking")) == count, f"showed {count} warnings")

    def test_it_warns_in_all_three_places_goes_on_and_stops_when_it_is_granted(self):
        with mock.patch.dict(github_app.MAY):
            del github_app.MAY["actions"]
            self.start()
            self.says("demo-factory[bot], the builder, lacks a permission on GitHub: actions (read).")
            self.says("https://github.com/settings/installations/5")
            self.says("/settings/apps/demo-factory/permissions")
            self.says("finished build-feature 7")
            self.warns(1)
            self.assertEqual(self.page("lacking")[0]["missing"], ["actions (read)"])
            for _ in range(3):
                self.look()
                time.sleep(1.5)
            self.assertEqual(self.sent(), 1)
            github_app.MAY["actions"] = "read"
            self.warns(0)
            self.says("have the permissions they need now")

    def test_an_update_that_needs_more_is_warned_about_after_the_reload(self):
        self.start()
        self.says("finished build-feature 7")
        self.assertEqual(self.page("lacking"), [])
        self.assertNotIn("lacks", self.log.read_text())
        self.until(lambda: "two" in self.main("app"), "merged what was built")  # it moves main, so a push before that can be refused
        self.sh("git", "pull", "-q", "origin", "main", cwd=self.other)  # with what the build landed
        self.land(".factory/core/basics.py", replace=('"checks": "read",', '"checks": "read", "workflows": "write",'))
        self.says("reloaded")
        self.says("lacks a permission on GitHub: workflows (write).")
        self.warns(2)  # the builder and the approver

    def test_nothing_is_said_to_be_missing_when_github_is_away(self):
        self.env["GITHUB_API_URL"] = "http://127.0.0.1:9"  # nothing answers there
        self.start()
        self.says("couldn't reach GitHub")
        self.assertNotIn("lacks", self.log.read_text())
        self.assertEqual(self.sent(), 0)


class Waiting(Looks):
    """A reload waits for a build, which goes on until the test lets it end."""
    agents = "build-feature", "check-pr", "merge-pr"

    def setUp(self):
        super().setUp()
        self.process = self.start()
        self.says("started build-feature 7")
        self.land()
        self.says("it reloads when what runs now is finished")
        self.assertTrue(self.shows("it reloads when")["waits"])

    def end_the_build(self):
        (self.at / "go").touch()
        self.says("finished build-feature 7")

    def test_it_is_called_off_when_somebody_works_in_the_checkout(self):
        self.sh("git", "switch", "-qc", "mine", "HEAD~1")
        (self.project / ".factory/core/loop.py").write_text("import no_such_module\n")
        self.shows("1 change behind main", "on the branch mine", "aren't committed")
        self.end_the_build()
        self.shows("on the branch mine")
        self.assertNotIn("reloaded", self.log.read_text())
        self.sh("git", "checkout", "-q", ".")
        self.sh("git", "switch", "-q", "main")
        self.says("reloaded")
        self.clears()

    def test_settings_that_are_half_written_do_not_end_the_factory(self):
        with open(self.project / ".factory/factory.toml", "a") as f:
            f.write("\n[half")
        self.end_the_build()
        self.says("factory.toml: ")
        with self.assertRaises(subprocess.TimeoutExpired):  # it goes on, also after it had time to notice that the build ended
            self.process.wait(6)
        self.assertNotIn("reloaded", self.log.read_text())
        self.sh("git", "checkout", "-q", ".factory/factory.toml")
        self.says("reloaded")
        self.clears()


class Outdated(Looks):
    def test_a_checkout_that_somebody_works_in(self):
        self.sh("git", "switch", "-qc", "mine")
        (self.project / "app").write_text("mine\n")
        for _ in range(3):
            self.land()
        self.start()
        self.says("3 changes behind main, the oldest from December 26")
        self.says("git switch main")
        self.shows("3 changes behind main", "on the branch mine", "changes that aren't committed")
        self.assertEqual((self.project / "app").read_text(), "mine\n")
        self.sh("git", "checkout", "-q", "app")
        self.sh("git", "switch", "-q", "main")
        self.says("reloaded")
        self.clears()

    def test_a_pull_that_fails(self):
        (self.project / "app").write_text("mine\n")
        self.sh("git", "commit", "-qam", "mine")
        self.land()
        self.start()
        self.says("1 change behind main, from December 26")
        self.shows("commits of its own", "git pull --rebase origin main")
        self.sh("git", "fetch", "-q")
        self.sh("git", "reset", "-q", "--hard", "origin/main")
        self.clears()
        (self.project / ".factory/more.md").write_text("in the way\n")  # git refuses to write over it
        self.land(".factory/more.md")
        self.says("can't be pulled")
        self.until(lambda: "more.md" in json.dumps(self.page()), "named the file")
        (self.project / ".factory/more.md").unlink()
        self.clears()

    def test_a_new_version_that_does_not_start(self):
        self.start()
        self.says("Ctrl-C stops it")
        self.clears()
        self.land(".factory/core/loop.py", replace=("import uuid\n", "import uuid\nimport no_such_module\n"))
        self.says("the new one doesn't start")
        self.shows("1 change behind main", "Each run uses the new one already", "no_such_module")
        self.land(".factory/core/loop.py", replace=("import no_such_module\n", "import colorsys\n"))
        self.says("reloaded")
        self.clears()

    def test_a_new_version_that_cannot_take_over(self):
        """It is refused also when the folder it would empty isn't there: a build can make that one later."""
        self.start()
        self.says("Ctrl-C stops it")
        mine, old = '"loop.json", LOCAL / "loop" / "asked"', '"loop.json", LOCAL / "asked"'
        self.land(".factory/core/loop.py", replace=(mine, old))
        self.says("would delete")
        self.shows("1 change behind main", "it can't take over", "move that folder away")
        self.land(".factory/core/loop.py", replace=(old, mine + "  # newer"))
        self.says("reloaded")
        self.clears()

    def test_a_dashboard_by_itself_says_it_and_pulls_nothing(self):
        before = self.sh("git", "rev-parse", "HEAD")
        self.land("app")
        self.start("dashboard", "--quiet")
        self.assertIsNone(self.page())  # the product alone
        self.land()
        self.shows("1 change behind main", "No factory runs here")
        self.assertEqual(self.sh("git", "rev-parse", "HEAD"), before)
        self.sh("git", "pull", "-q", "--ff-only", "origin", "main")
        self.until(lambda: self.page() is None, "lost its notice")
        self.sh("git", "switch", "-qc", "mine")
        self.land()
        self.shows("on the branch mine")
        Path(self.remote).rename(self.at / "away")  # GitHub is away: what is newest isn't known
        self.until(lambda: self.page() is None, "lost its notice")

    def test_only_what_is_missing_counts(self):
        self.sh("git", "switch", "-qc", "mine")
        (self.project / ".factory/mine.md").write_text("mine\n")
        self.sh("git", "add", "-A")
        self.sh("git", "commit", "-qm", "ahead")
        self.assertIsNone(self.notice())  # it has a change of its own, and lacks none
        self.land("app")
        self.assertIsNone(self.notice())
        old = self.sh("git", "rev-parse", "HEAD")
        self.land()
        self.sh("git", "pull", "-q", "--rebase", "origin", "main")
        self.assertIsNone(self.notice())
        said = self.notice({"commit": old})  # the loop is older than the checkout
        self.assertIn("1 change behind", said["say"])
        self.assertIn("on the branch mine", said["reasons"][0]["why"])
        self.assertTrue(self.notice({"commit": old, "reload": True})["waits"])


if __name__ == "__main__":
    unittest.main()

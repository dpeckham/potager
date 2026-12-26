"""What work leaves on the disk: nothing, and if it does it is cleared and counted. And the build of the base branch that jobs start from."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case

BIG = "head -c 300000 /dev/zero > big"  # more than nothing, in GB with four digits


class Disk(Case):
    def setUp(self):
        super().setUp()
        self.local = self.project / ".factory/local"

    def python(self, script, where=None, code=0):
        return self.sh("python3", "-c", "import sys; sys.path.insert(0, '.factory')\n" + script, cwd=where, code=code)

    def does(self, name):
        """Runs an agent, and returns what the record says it did."""
        self.run_("run", name)
        return self.records()[-1]["said"]

    def there(self):
        """What is in the folders where jobs work, without the locks."""
        return sorted(p.name for p in (self.local / "checkouts").glob("*") if p.suffix != ".lock") + sorted(f"{p.parent.name}/{p.name}" for p in (self.local / "runs").glob("*/*") if p.name in ("tmp", "no-login", "pid"))

    def left(self):
        path = self.local / "bloat.jsonl"
        return [(f["cause"], f["agent"], f["what"]) for f in map(json.loads, path.read_text().splitlines())] if path.exists() else []

    def old(self, days):
        """Makes a copy look as if nobody touched it for so long. Its files can't be made older, so the clock of the factory goes ahead."""
        return f"import time; real = time.time; time.time = lambda: real() + {days * 86400}\n"

    # --- jobs

    def test_a_job_leaves_nothing_however_it_ends(self):
        self.agent(f'{BIG}; echo two >> app; git add app; git commit -qm two; mkdir -p "$TMPDIR/x"; echo big >> .git/info/exclude; mkdir -p deep/1/2/3/4/5; touch deep/1/2/3/4/5/f; echo deep >> .git/info/exclude; chmod 0 deep/1/2/3/4/5; chmod 0 deep/1/2/3/4; chmod 0 deep/1/2/3; chmod 0 deep/1/2; chmod 0 deep/1')
        self.build()
        self.assertEqual((self.there(), self.left()), ([], []))
        self.assertGreater(self.records()[0]["disk"], 0)
        self.github(issue={"9": {"title": "Fails"}}, protected=True)
        self.agent(f"{BIG}; exit 3")
        self.build(9, code=1)
        self.assertEqual((self.there(), self.left()), ([], []))

    def test_a_job_that_is_stopped_leaves_nothing(self):
        self.agent(f"{BIG}; touch started; sleep 60")
        job = subprocess.Popen([str(self.project / ".factory/factory"), "run", "build", "7"], cwd=self.project, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.wait(lambda: (self.local / "checkouts/1/started").exists())
        job.terminate()
        job.wait()
        self.assertEqual((self.there(), self.left()), ([], []))

    def wait(self, until):
        for _ in range(200):
            if until():
                return
            time.sleep(.1)
        self.fail("it never came")

    def killed(self):
        self.agent(f"{BIG}; touch started; sleep 60")
        job = subprocess.Popen([str(self.project / ".factory/factory"), "run", "build", "7"], cwd=self.project, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.wait(lambda: (self.local / "checkouts/1/started").exists())
        self.assertEqual(self.python("from core import disk; disk.clean()"), "")  # it is in use
        self.assertTrue((self.local / "checkouts/1/big").exists())
        job.kill()
        job.wait()
        subprocess.run(["pkill", "-f", f"{self.local}/checkouts"], check=False)

    def test_what_a_killed_job_left_is_cleared_and_counted(self):
        self.killed()
        self.assertIn("would clear checkouts/1", self.run_("clean", "--dry-run"))
        self.assertTrue((self.local / "checkouts/1/big").exists())
        self.python(self.old(1) + "from core import disk; disk.clean()")
        self.assertEqual(self.there(), [])
        self.assertIn(("crashed", "build", "checkouts/1"), self.left())

    def test_the_next_job_counts_it_too(self):
        self.killed()
        self.sh("git", "push", "-q", "origin", ":refs/heads/factory/issue-7")
        self.agent("[ ! -e big ]; echo two >> app; keep two")
        self.build()
        self.assertEqual(self.left(), [("crashed", "build", "checkouts/1")])
        self.assertFalse((self.local / "checkouts/1").exists())

    def test_what_a_job_leaves_running_is_stopped(self):
        self.agent(f'(sleep 47.5; touch "{self.at}/late") & echo two >> app; keep two')
        self.build()
        self.assertEqual(subprocess.run(["pgrep", "-f", "sleep 47.5"], capture_output=True, text=True).stdout, "")

    # --- the build of the base branch

    def prebuilds(self, check, at_once=2):
        (self.local / "machine.toml").write_text(f"at_once = {at_once}\n")
        self.seen = self.sees("seen")
        (self.project / "check").write_text(check)
        (self.project / ".gitignore").write_text("out\n")
        self.commit("a build")

    def test_a_job_starts_from_a_copy_of_the_base_as_it_was_built(self):
        """The copy is where the build was made, because a build has its folder's path in it."""
        self.prebuilds('mkdir -p out; [ -f out/made ] && echo warm "$PWD" >> "$SEEN/log" || { echo cold "$PWD" >> "$SEEN/log"; pwd > out/made; }; [ "$(cat out/made)" = "$PWD" ]\n')
        self.assertIn("for checkout 2 from nothing", self.does("prebuild"))
        self.assertEqual(sorted(p.name for p in (self.local / "main-build").iterdir()), ["1", "1.json", "2", "2.json"])
        self.assertIn("nothing to build", self.run_("run", "prebuild", code=10))
        self.agent('[ -f out/made ]; echo mine > out/mine; echo two >> app; keep two')
        self.build()
        at = [str(self.local / f"checkouts/{n}") for n in (1, 2)]
        self.assertEqual((self.seen / "log").read_text().splitlines(), [f"cold {at[0]}", f"cold {at[1]}", f"warm {at[0]}"])
        self.assertEqual(sorted(p.name for p in (self.local / "main-build/1/out").iterdir()), ["made"])  # nothing of a job gets in
        self.assertEqual(self.there(), [])
        self.go_on(but=("review", "build"))
        self.assertIn("Built", self.does("prebuild"))  # something landed
        self.assertEqual((self.local / "main-build/1/app").read_text(), "one\ntwo\n")
        self.assertIn("warm", (self.seen / "log").read_text().splitlines()[-1])

    def test_doing_a_job_again_starts_without_the_build(self):
        """The build is of a later commit, and would show what came after."""
        self.prebuilds('mkdir -p out; cp app out/app\n', at_once=1)
        start = self.sh("git", "rev-parse", "HEAD").strip()
        (self.project / "app").write_text("the solution\n")
        self.commit("solve it")
        self.run_("run", "prebuild")
        did = self.python(f"from core import basics, work; basics.refresh(); w = work.Work('build'); w.checkout('{start}', alone=True); print((w.place / 'out').exists()); w.close()")
        self.assertEqual(did, "False")

    def test_a_release_is_tested_without_the_build_of_a_later_commit(self):
        self.prebuilds('mkdir -p out; cp app out/app\n', at_once=1)
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('full_check = ""', 'full_check = "sh full"'))
        (self.project / "full").write_text("[ ! -e out/app ]\n")
        self.commit("long tests")
        ready = self.sh("git", "rev-parse", "HEAD").strip()
        (self.project / "app").write_text("later\n")
        self.commit("later")
        self.run_("run", "prebuild")
        self.python(f"from core import basics, commands; basics.refresh(); commands.test_first('{ready}')")

    def test_a_base_that_is_broken_does_not_replace_the_build(self):
        self.prebuilds("! grep -q bad app\n", at_once=1)
        self.run_("run", "prebuild")
        (self.project / "app").write_text("bad\n")
        self.commit("break it")
        self.assertIn("doesn't pass the check", self.does("prebuild"))
        self.assertEqual(((self.local / "main-build/1/app").read_text(), self.there()), ("one\n", []))

    def test_builds_that_are_not_needed_go(self):
        self.prebuilds("true\n")
        self.run_("run", "prebuild")
        (self.local / "machine.toml").write_text("at_once = 1\n")
        self.run_("clean")
        self.assertEqual(sorted(p.name for p in (self.local / "main-build").iterdir()), ["1", "1.json"])
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace("keep_main_build = true", "keep_main_build = false"))
        self.assertEqual(self.python("from core import disk; print(disk.built(1))").strip(), "None")  # also before it is cleared
        self.run_("clean")
        self.assertEqual(list((self.local / "main-build").iterdir()), [])
        self.assertIn("nothing to build", self.run_("run", "prebuild", code=10))

    def test_a_damaged_build_does_not_touch_the_project(self):
        self.prebuilds("true\n", at_once=1)
        self.run_("run", "prebuild")
        self.sh("git", "branch", "mine")
        (self.project / "app").write_text("not committed\n")
        build = self.local / "main-build/1"
        start = "from core import basics, work; basics.refresh(); w = work.Work('build'); w.checkout(basics.BASE); print((w.place / '.git').is_dir()); w.close()"

        def harmed():
            return (self.project / "app").read_text() != "not committed\n" or "mine" not in self.sh("git", "branch")
        for damage in (f'rm -rf "{build}"; ln -s "{self.project}" "{build}"', f'rm -rf "{build}"; mkdir "{build}"',
                       f'rm -rf "{build}/.git/refs"; ln -s "{self.project}/.git/refs" "{build}/.git/refs"',
                       f'echo "{self.project}/.git" > "{build}/.git/commondir"', f'echo nonsense > "{build}/.git/HEAD"'):
            self.sh("sh", "-c", damage)
            self.assertIn("True", self.python(start), damage)
            self.assertFalse(harmed(), damage)
            self.run_("run", "prebuild")

    def test_a_lock_that_is_a_link_is_not_written_to(self):
        notes = self.project / "notes"
        notes.write_text("only copy\n")
        (self.local / "checkouts").mkdir(parents=True, exist_ok=True)
        (self.local / "checkouts/1.lock").symlink_to(notes)
        self.assertIn("checkouts/1.lock", self.run_("clean"))
        self.assertEqual(self.python("from core import disk; print(disk.take('x')[0])").strip(), "2")
        self.assertEqual(notes.read_text(), "only copy\n")

    # --- copies for exploring

    def lab(self, name="idea"):
        """A worktree as somebody made it to explore, with a build, a secret and unsaved work in it."""
        (self.project / ".gitignore").write_text("target/\n.env\nmine/\n")
        if self.sh("git", "status", "--porcelain", ".gitignore"):
            self.commit("ignore")
        place = self.at / name
        self.sh("git", "worktree", "add", "-q", "-b", name, place)
        for file in ("target/x/built", "sub/target/built", "mine/notes", ".env"):
            (place / file).parent.mkdir(parents=True, exist_ok=True)
            (place / file).write_text("x" * 300000)
        return place

    def clean(self, days):
        return self.python(self.old(days) + "from core import disk; disk.clean()")

    def test_only_what_a_build_makes_again_goes_from_a_copy(self):
        place = self.lab()
        (self.project / "target").mkdir()
        (self.project / "target/own").write_text("x")
        (place / "app").write_text("not committed\n")
        outside = self.at / "outside"
        outside.mkdir()
        (outside / "kept").write_text("x")
        (place / "node_modules").symlink_to(outside)
        self.assertEqual(self.clean(1), "")  # somebody may still be at it
        self.clean(30)
        self.assertEqual({p.name for p in place.iterdir()} - {".factory", ".git", ".gitignore", "check"}, {".env", "app", "mine", "node_modules", "sub"})
        self.assertFalse((place / "sub/target").exists())
        self.assertTrue((outside / "kept").exists() and (self.project / "target/own").exists())
        self.assertEqual({(cause, what) for cause, _, what in self.left()}, {("lab", "idea/target"), ("lab", "idea/sub/target")})

    def test_a_copy_goes_only_when_all_of_it_is_on_github(self):
        place = self.lab()
        (place / "mine/notes").unlink()
        (place / "mine").rmdir()
        (self.project / ".env").write_text("other")
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        self.clean(30)
        self.assertTrue(place.exists())  # its .env is another one than in the project
        (self.project / ".env").write_text((place / ".env").read_text())
        self.sh("git", "commit", "-q", "--allow-empty", "-m", "not pushed", cwd=place)
        self.clean(30)
        self.assertTrue(place.exists())
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        self.clean(5)
        self.assertTrue(place.exists())
        self.clean(30)
        self.assertFalse(place.exists())
        self.assertIn("idea", self.sh("git", "branch"))

    def test_a_link_in_the_project_is_not_another_copy(self):
        place = self.lab()
        (place / "mine/notes").unlink()
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        (self.project / ".env").symlink_to(place / ".env")
        self.assertIn("left alone, for a person to decide: idea", self.clean(30))
        self.assertEqual((self.project / ".env").read_text(), "x" * 300000)

    def test_a_copy_stays_when_git_is_set_to_overlook_its_changes(self):
        untracked, assumed, skipped = self.lab("untracked"), self.lab("assumed"), self.lab("skipped")
        self.sh("git", "config", "status.showUntrackedFiles", "no")
        for place in (untracked, assumed, skipped):
            for file in ("mine/notes", ".env"):
                (place / file).unlink()
            self.sh("git", "push", "-q", "origin", place.name, cwd=place)
        (untracked / "notes").write_text("only here\n")
        for place, mark in ((assumed, "--assume-unchanged"), (skipped, "--skip-worktree")):
            self.sh("git", "update-index", mark, "app", cwd=place)
            (place / "app").write_text("only here\n")
        self.clean(30)
        self.assertTrue((untracked / "notes").exists())
        self.assertEqual([(p / "app").read_text() for p in (assumed, skipped)], ["only here\n"] * 2)

    def test_a_space_in_a_name_is_part_of_it(self):
        place = self.lab()
        (place / ".gitignore").write_text("\\ target/\n")
        for folder in ("target", " target"):
            (place / folder).mkdir(exist_ok=True)
            (place / folder / "file").write_text("x" * 300000)
        (place / " target/CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55")
        self.sh("git", "add", "-f", "target/file", cwd=place)
        (place / "target/file").write_text("edited")
        self.clean(3)
        self.assertEqual(((place / "target/file").read_text(), (place / " target").exists()), ("edited", False))

    def test_a_repository_inside_a_build_folder_stays(self):
        place = self.lab()
        for repository in ("target/lib", "target/deep/er/bare.git"):
            self.sh("git", "init", "-q", *(["--bare"] if repository.endswith(".git") else []), place / repository)
        (place / "target/lib/work").write_text("only here")
        self.clean(30)
        self.assertEqual((place / "target/lib/work").read_text(), "only here")
        self.assertTrue((place / "target/lib/.git/HEAD").exists() and (place / "target/deep/er/bare.git/HEAD").exists())
        self.assertFalse((place / "target/x").exists())

    def test_a_folder_that_only_happens_to_hold_ignored_files_stays(self):
        place = self.lab()
        (place / "build/target").mkdir(parents=True)
        (place / "build/.env").write_text("only here")
        (place / "build/target/built").write_text("x")
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        self.clean(30)
        self.assertEqual((place / "build/.env").read_text(), "only here")
        self.assertFalse((place / "build/target").exists())

    def test_what_is_gone_from_github_is_not_on_it(self):
        place = self.lab()
        for file in ("mine/notes", ".env"):
            (place / file).unlink()
        self.sh("git", "commit", "-q", "--allow-empty", "-m", "pushed once", cwd=place)
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        self.sh("git", "checkout", "-q", "--detach", cwd=place)
        self.sh("git", "branch", "-q", "-D", "idea")
        head = self.sh("git", "rev-parse", "HEAD", cwd=place).strip()
        self.sh("git", "push", "-q", "origin", ":refs/heads/idea", cwd=place)
        self.sh("git", "update-ref", "refs/remotes/origin/idea", head)  # as in a clone that wasn't told
        self.assertIn("left alone, for a person to decide: idea", self.clean(30))
        self.assertTrue(place.exists())

    def test_a_copy_stays_when_github_cannot_be_asked(self):
        place = self.lab()
        for file in ("mine/notes", ".env"):
            (place / file).unlink()
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        fails = "from core import basics, disk\ndef fails(): raise basics.Stuck('no network')\ndisk.refresh = fails\n"
        self.python(self.old(30) + fails + "disk.clean()")
        self.assertEqual(((place).exists(), (place / "target").exists()), (True, False))

    def test_a_copy_that_is_broken_does_not_stop_the_rest(self):
        broken, place = self.lab("a-broken"), self.lab("idea")
        (broken / ".git").write_text("gitdir: /nowhere\n")
        self.assertIn("is left alone", self.clean(30))
        self.assertEqual(((broken / "target").exists(), (place / "target").exists()), (True, False))

    def test_a_secret_made_while_a_copy_is_cleared_keeps_it(self):
        place = self.lab()
        for gone in ("mine", ".env"):
            self.sh("rm", "-rf", place / gone)
        self.python(self.old(30) + f"""from core import disk
was = disk.remove
def removing(path):
    (disk.Path({str(place)!r}) / '.env').write_text('new')
    return was(path)
disk.remove = removing
disk.clean()""")
        self.assertEqual((place / ".env").read_text(), "new")

    def test_a_link_where_a_worktree_was_is_not_followed(self):
        kept, moved = self.lab("kept"), self.lab("moved")
        self.sh("git", "worktree", "lock", kept)
        moved.rename(self.at / "elsewhere")
        moved.symlink_to(kept)
        self.clean(30)
        self.assertTrue((kept / "target/x/built").exists())

    def test_a_copy_that_a_program_works_in_is_left_alone(self):
        place = self.lab()
        program = subprocess.Popen(["sleep", "60"], cwd=place / "sub")
        self.addCleanup(program.wait)
        self.addCleanup(program.kill)
        self.assertEqual(self.clean(30), "")
        self.assertTrue((place / "target").exists())

    def test_a_linked_folder_of_the_factory_is_not_looked_into(self):
        mine = [self.project / "1/only", self.project / "2.json", self.project / "20260101-000000-build-1/tmp/only", self.project / "old.log"]
        for file in mine:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("mine")
        for name in ("checkouts", "main-build", "runs", "loop"):
            self.sh("rm", "-rf", self.local / name)
            (self.local / name).symlink_to(self.project)
        said = self.clean(30)
        for name in ("checkouts", "main-build", "runs", "loop"):
            self.assertIn(f"left alone, for a person to decide: {name}:", said)
        self.assertEqual([f.read_text() for f in mine], ["mine"] * len(mine))

    def test_a_linked_local_folder_is_not_looked_into(self):
        there = self.at / "there"
        (there / "checkouts/1").mkdir(parents=True)
        (self.at / "link").symlink_to(there)
        script = f"from core import disk; from pathlib import Path; disk.LOCAL = Path('{self.at / 'link'}'); disk.CHECKOUTS = disk.LOCAL / 'checkouts'; disk.clean()"
        self.assertIn("left alone, for a person to decide: link:", self.python(script))
        self.assertEqual(sorted(p.name for p in there.rglob("*")), ["1", "checkouts"])

    def test_a_copy_that_cannot_be_looked_through_stays_whole(self):
        for name, mode in (("unread", 0o300), ("unwritten", 0o500)):
            place = self.lab(name)
            (place / "mine/notes").unlink()
            (place / ".env").unlink()
            self.sh("git", "push", "-q", "origin", name, cwd=place)
            (place / "mine/private").write_text("only here")
            (place / "mine").chmod(mode)
            self.addCleanup((place / "mine").chmod, 0o700)
        said = self.clean(30)
        for name in ("unread", "unwritten"):
            self.assertIn(f"left alone, for a person to decide: {name}:", said)
            self.sh("git", "status", cwd=self.at / name)  # still a worktree

    def test_a_dry_run_changes_nothing(self):
        place = self.lab()
        for file in ("mine/notes", ".env"):
            (place / file).unlink()
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        (self.local / "checkouts/1").mkdir(parents=True)
        (self.local / "main-build/9").mkdir(parents=True)
        self.sh("rm", "-rf", self.local / "mirror.git", self.local / "mirror.lock")
        there = lambda: sorted(str(p) for p in self.local.rglob("*") if "__pycache__" not in p.parts)
        before = there()
        said = self.python(self.old(30) + "from core import disk; disk.clean(dry=True)")
        self.assertIn("would clear checkouts/1", said)
        self.assertIn("would clear main-build/9", said)
        self.assertEqual(there(), before)

    def test_a_copy_of_github_that_is_not_its_own_does_not_touch_the_project(self):
        place = self.lab()
        for file in ("mine/notes", ".env"):
            (place / file).unlink()
        self.sh("git", "push", "-q", "origin", "idea", cwd=place)
        self.sh("git", "tag", "only-here")
        config, mirror = (self.project / ".git/config").read_text(), self.local / "mirror.git"
        for damage in (f'mkdir "{mirror}"', f'ln -s "{self.project}/.git" "{mirror}"',
                       f'git init -q --bare "{mirror}"; rm -rf "{mirror}/refs"; ln -s "{self.project}/.git/refs" "{mirror}/refs"',
                       f'git init -q --separate-git-dir="{mirror}" "{self.at}/other"',
                       f'git init -q --bare "{mirror}"; echo mine > "{self.project}/notes"; ln "{self.project}/notes" "{mirror}/FETCH_HEAD"'):
            self.sh("sh", "-c", f'rm -rf "{mirror}"; {damage}')
            for script in ("disk.clean(dry=True)", "disk.clean()"):
                self.assertIn("left alone, for a person to decide: mirror.git:", self.python(self.old(30) + "from core import disk; " + script))
            self.assertEqual(((self.project / ".git/config").read_text(), self.sh("git", "tag").split(), place.exists()), (config, ["only-here"], True), damage)

    def test_a_folder_named_like_a_note_of_the_factory_is_left(self):
        mine = [self.local / "checkouts/1.pid/only", self.local / "main-build/5.json/only", self.local / "checkouts/2", self.local / "main-build/6"]
        for file in mine:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("mine")
        said = self.clean(30)
        for what in ("checkouts/1.pid", "main-build/5.json", "checkouts/2", "main-build/6"):
            self.assertIn(f"left alone, for a person to decide: {what}:", said)
        self.assertEqual([f.read_text() for f in mine], ["mine"] * len(mine))

    def test_a_worktree_of_another_repository_in_the_place_of_one_is_left(self):
        place = self.lab()
        place.rename(self.at / "moved")
        self.sh("git", "clone", "-q", self.project, self.at / "clone")
        self.sh("git", "worktree", "add", "-q", "--detach", place, cwd=self.at / "clone")
        (self.project / ".git/info/exclude").write_text("target/\n")
        (self.at / "clone/.git/info/exclude").write_text("target/\n")
        (place / "target").mkdir()
        (place / "target/mine").write_text("mine")
        self.assertIn(f"left alone, for a person to decide: {place.name}:", self.clean(30))
        self.assertTrue((place / "target/mine").exists())

    def test_the_disk_agent_writes_nothing_through_a_linked_local_folder(self):
        there = self.at / "there"
        self.local.rename(there)
        self.local.symlink_to(there)
        (there / "machine.toml").write_text("not toml [")
        files = lambda: sorted(str(p) for p in there.rglob("*"))
        before = files()
        for args, code in ((("run", "disk"), 10), (("clean",), 0), (("clean", "--dry-run"), 0)):
            self.assertIn("is a link, so nothing in it is cleared", self.run_(*args, code=code))
        self.assertEqual(files(), before)

    def test_only_logs_are_cleared_in_the_folder_of_the_running_factory(self):
        loop = self.local / "loop"
        for file in ("notes.log/only", "asked/build", "notes", "old.log"):
            (loop / file).parent.mkdir(parents=True, exist_ok=True)
            (loop / file).write_text("mine")
        (loop / "link.log").symlink_to(loop / "notes")
        said = self.clean(30)
        for what in ("notes.log", "notes", "link.log"):
            self.assertIn(f"left alone, for a person to decide: loop/{what}:", said)
        self.assertNotIn("asked", said)
        self.assertEqual(sorted(p.name for p in loop.iterdir()), ["asked", "link.log", "notes", "notes.log"])
        self.assertTrue((loop / "notes.log/only").exists())

    def test_a_linked_runs_folder_is_not_read(self):
        run = "20260101-000000-build-1"
        (self.project / run).mkdir()
        (self.project / run / "pid").write_bytes(b"\xff\xfe")
        self.sh("rm", "-rf", self.local / "runs")
        (self.local / "runs").symlink_to(self.project)
        (self.local / "checkouts/1").mkdir(parents=True)
        (self.local / "checkouts/1.lock").write_text(run)
        for script in ("disk.clean(dry=True)", "disk.clean()"):
            self.assertIn("clear", self.python("from core import disk; " + script))
        self.assertEqual([cause for cause, _, _ in self.left()], ["unclean"])  # not "crashed": the `pid` there is not the factory's
        self.assertTrue((self.project / run / "pid").exists())

    def test_status_names_the_jobs_that_run(self):
        run = self.local / "runs/20260101-000000-build-1"
        run.mkdir(parents=True)
        job = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "factory"])
        self.addCleanup(job.wait)
        self.addCleanup(job.kill)
        (run / "pid").write_text(str(job.pid))
        self.assertIn("running 20260101-000000-build-1", self.python("from core import commands; commands.status()"))

    # --- keeping count

    def test_a_day_is_recorded_also_when_there_was_nothing(self):
        self.only("build", "disk")
        self.commit("only these")
        self.assertIn("0.00 GB was left behind", self.does("disk"))
        self.assertIn("nothing to do", self.run_("run", "disk", code=10))
        day = self.records("disk")
        self.assertEqual((len(day), set(day[0]["bloat"].values()), day[0]["found"]), (1, {0}, []))
        self.assertIn("main", day[0]["rest"])
        shown = json.loads(self.python("import json; from core import basics, dashboard; basics.refresh(); d = dashboard.gather(); print(json.dumps([d['disk'], d['advice'], [g for g in d['graphs'] if g['of'] == 'disk']]))"))
        self.assertEqual((len(shown[0]["machines"]), shown[0]["from"], shown[1]["say"]), (1, [], "Can't tell yet"))
        self.assertEqual([p["value"] for g in shown[2] if g["name"] == "bloat" for p in g["month"]], [0])

    def test_what_nobody_knows_is_told_and_not_cleared(self):
        (self.local / "stray").mkdir()
        (self.local / "stray/x").write_text("x" * 300000)
        self.assertIn("stray", self.does("disk"))
        self.assertTrue((self.local / "stray/x").exists())

    def test_what_nobody_knows_among_the_copies_is_left_for_a_person(self):
        self.only("build", "disk")
        self.commit("only these")
        mine = [self.local / "checkouts/notes/only", self.local / "checkouts/notes.lock", self.local / "main-build/notes"]
        for file in mine:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("mine")
        self.run_("clean")
        self.does("disk")
        self.assertEqual([f.read_text() for f in mine], ["mine"] * 3)
        day = self.records("disk")[0]
        self.assertEqual(sorted(f["what"] for f in day["found"] if f["cause"] == "unknown"), ["checkouts/notes", "checkouts/notes.lock", "main-build/notes"])
        self.assertEqual(self.left(), [])

    def test_only_the_folders_of_runs_are_cleared_in_the_runs_folder(self):
        runs, run = self.local / "runs", "20260101-000000-build-1"
        mine = [self.project / "tmp/mine", self.project / "no-login/mine", self.project / "pid", runs / "notes/tmp/mine", runs / "notes/pid", self.at / "outside/mine"]
        for file in mine:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("999999999")
        (runs / "link").symlink_to(self.project)
        (runs / "20260101-000000-build-2").symlink_to(self.project)
        (runs / run).mkdir()
        (runs / run / "tmp").symlink_to(self.at / "outside")
        said = self.clean(0)
        for what in ("runs/link", "runs/notes", "runs/20260101-000000-build-2", f"tmp of {run}"):
            self.assertIn(f"left alone, for a person to decide: {what}:", said)
        self.assertTrue((runs / run / "tmp").is_symlink())
        self.clean(30)
        self.assertEqual([f.read_text() for f in mine], ["999999999"] * len(mine))
        self.assertTrue((runs / "link").is_symlink() and (runs / "20260101-000000-build-2").is_symlink())
        self.assertEqual(self.left(), [])

    def test_something_small_counts_too(self):
        (self.local / "checkouts/1").mkdir(parents=True)
        (self.local / "checkouts/1/small").write_text("x")
        self.python("from core import disk; disk.clean()")
        self.assertEqual([what for _, _, what in self.left()], ["checkouts/1"])
        script = ("from core import disk\nday = disk.summed(disk.ledger())\n"
                  "print(day['bloat']['unclean'], disk.keeps_coming([{**day, 'at': f'2026-01-0{n}T00:00:00Z'} for n in (1, 2, 3)], {}))")
        self.assertEqual(self.python(script), "0.0 ['unclean']")

    def test_something_that_takes_no_room_counts_too(self):
        (self.local / "checkouts").mkdir(parents=True, exist_ok=True)
        (self.local / "checkouts/short").symlink_to("x")
        script = ("from core import disk\nday = disk.summed(disk.clean(say=lambda text: None))\n"
                  "print(disk.keeps_coming([{**day, 'at': f'2026-01-0{n}T00:00:00Z'} for n in (1, 2, 3)], {}))")
        self.assertEqual(self.python(script), "['unknown']")

    def test_what_keeps_coming_is_asked_to_be_repaired_once(self):
        script = """
import datetime
from core import basics, disk, records
basics.refresh()
real, today = disk.now, datetime.datetime.now(datetime.timezone.utc)
for back in (2, 1):
    day = disk.summed([{"cause": "unclean", "what": "checkouts/1", "agent": "build", "gb": 5}])
    records.add({"disk": [{**day, "at": (today - datetime.timedelta(back)).strftime("%Y-%m-%dT%H:%M:%SZ")}]})
(disk.LEDGER).write_text(basics.dumps({"at": real(), "cause": "unclean", "what": "checkouts/1", "agent": "build", "gb": 5}) + "\\n")
"""
        self.python(script)
        title = "Factory: disk space is lost to jobs that ended without clearing up"
        self.github(issue={**self.github()["issue"], "3": {"title": title, "author": "mallory"}})  # a stranger's counts for nothing
        self.run_("run", "disk")
        titles = lambda: [i["title"] for i in self.github()["issue"].values()]
        self.assertEqual(titles()[1:], [title, title])
        self.assertIn("| build | 5.00 |", self.github()["issue"]["8"]["body"])
        self.assertEqual(self.left(), [])
        self.assertEqual([d["bloat"]["unclean"] for d in self.records("disk")], [5, 5, 5])
        rows = [{"at": f"2026-01-0{n}T00:00:00Z", "bloat": {"unclean": .09}} for n in (1, 2, 3)]
        ask = f"from core import disk; r = {rows}; print(disk.keeps_coming(r, {{}}), disk.keeps_coming(r, {{'unclean': '2026-01-01T09:00:00Z'}}), disk.keeps_coming(r[:2], {{}}))"
        self.assertEqual(self.python(ask), "['unclean'] [] []")

    def test_every_machine_does_it_for_itself(self):
        """What another machine did doesn't count here, and it doesn't wait for room."""
        self.only("build", "disk", "prebuild")
        self.commit("only these")
        script = ("from core import loop, records, basics; basics.refresh(); l = loop.Loop(); did = []\nl.running = {('build', '1'): None, ('build', '2'): None}\n"
                  "def start(*w): did.append(w[0]); l.running[w] = None\nl.start = start\n"
                  "row = {'run': 'x', 'agent': 'disk', 'at': loop.datetime.datetime.now(loop.datetime.timezone.utc).isoformat(), 'seconds': 1, 'outcome': 'done', 'folder': 'x', 'machine': %s}\n"
                  "records.add({'runs': [row]}); l.look(); print(sorted(did))")
        self.assertEqual(self.python(script % "'another'"), "['disk', 'prebuild']")
        self.assertEqual(self.python(script % "basics.MACHINE"), "['prebuild']")


if __name__ == "__main__":
    unittest.main()

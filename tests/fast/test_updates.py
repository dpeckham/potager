"""What `potager updates` says, against a potager repository of the test's own."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import Case


class Updates(Case):
    def setUp(self):
        super().setUp()
        self.upstream = self.at / "upstream"
        self.sh("git", "init", "-q", self.upstream, cwd=self.at)
        self.start = self.land("potager/core.py", "The first one")

    def land(self, file, title, tag=None):
        path = self.upstream / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(title)
        self.sh("git", "add", "-A", cwd=self.upstream)
        self.sh("git", "commit", "-qm", title, cwd=self.upstream)
        if tag:
            self.sh("git", "tag", "-a", tag, "-m", tag, cwd=self.upstream)
        return self.sh("git", "rev-parse", "HEAD", cwd=self.upstream)

    def updates(self, commit, follow='follow = "stable"', code=0):
        config = self.project / ".potager/potager.toml"
        text = config.read_text()
        config.write_text(text[:text.index("[upstream]")] + f'[upstream]\nsource = "file://{self.upstream}"\nversion = "0.4.0"\ncommit = "{commit}"\n{follow}\n')
        return self.run_("updates", code=code)

    def test_without_a_release_it_says_so(self):
        self.land("potager/core.py", "Better")
        for follow in ('follow = "stable"', ""):  # a copy from before the setting has none
            self.assertIn("no release of the potager yet", self.updates(self.start, follow))

    def test_stable_tells_of_the_newest_release_only(self):
        self.land("potager/core.py", "Released", "v0.9.0")
        self.land("skills/submit.md", "Released too", "v0.10.0")
        self.land("potager/core.py", "Not released", "v0.11.0-rc1")
        said = self.updates(self.start)
        self.assertIn("newer potager: 0.10.0.", said)
        self.assertIn("- Released\n", said)
        self.assertIn("- Released too\n", said)
        self.assertNotIn("Not released", said)

    def test_a_copy_that_is_past_the_release_has_nothing_to_bring_in(self):
        self.land("potager/core.py", "Released", "v0.5.0")
        self.assertIn("no newer release", self.updates(self.land("potager/core.py", "Later")))

    def test_a_release_from_a_branch_of_its_own_is_not_newer_than_its_own_version(self):
        self.sh("git", "checkout", "-qb", "release", cwd=self.upstream)
        self.land("potager/core.py", "A repair for the release", "v0.4.0")
        self.sh("git", "checkout", "-q", "main", cwd=self.upstream)
        self.assertIn("no newer release", self.updates(self.land("potager/core.py", "Later")))

    def test_a_release_counts_also_when_only_the_instructions_changed(self):
        self.land("INSTALL.md", "Give the app a new permission", "v0.5.0")
        self.assertIn("newer potager: 0.5.0.", self.updates(self.start))

    def test_the_notes_of_a_release_are_all_below_its_first_line(self):
        self.land("potager/core.py", "Released")
        self.sh("git", "tag", "-a", "v0.5.0", "-m", "Release 0.5.0\nGive the app a permission\n\nThen start it", cwd=self.upstream)
        self.land("potager/core.py", "Released again", "v0.6.0")
        said = self.updates(self.start)
        self.assertIn("The notes of 0.5.0:\nGive the app a permission\n\nThen start it", said)
        self.assertNotIn("The notes of 0.6.0", said)

    def test_a_signature_is_not_part_of_the_notes(self):
        self.sh("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.at / "key", cwd=self.at)
        self.land("potager/core.py", "Released")
        self.sh("git", "-c", "gpg.format=ssh", "-c", f"user.signingKey={self.at}/key", "tag", "-s", "v0.5.0", "-m", "Release 0.5.0", "-m", "Give the app a permission", cwd=self.upstream)
        said = self.updates(self.start)
        self.assertIn("Give the app a permission", said)
        self.assertNotIn("SIGNATURE", said)

    def test_how_a_person_likes_lists_shown_makes_no_difference(self):
        self.sh("git", "config", "--global", "column.ui", "always")
        self.land("potager/core.py", "Released", "v0.5.0")
        self.land("potager/core.py", "Released again", "v0.6.0")
        self.assertIn("newer potager: 0.6.0.", self.updates(self.start))

    def test_latest_says_so_when_it_is_a_release(self):
        self.land("potager/core.py", "Released", "v0.5.0")
        self.assertIn("newer potager: 0.5.0.", self.updates(self.start, 'follow = "latest"'))

    def test_latest_sees_what_only_a_merge_changed(self):
        self.sh("git", "checkout", "-qb", "side", cwd=self.upstream)
        self.land("tests/side.py", "Side")
        self.sh("git", "checkout", "-q", "main", cwd=self.upstream)
        self.sh("git", "merge", "-q", "--no-ff", "--no-commit", "side", cwd=self.upstream)
        self.land("potager/core.py", "Merged with a change")
        self.assertIn("There is a newer potager", self.updates(self.start, 'follow = "latest"'))

    def test_latest_tells_of_what_a_project_gets(self):
        self.assertIn("no newer version", self.updates(self.start, 'follow = "latest"'))
        self.land("tests/test_core.py", "Only a test")
        self.assertIn("no newer version", self.updates(self.start, 'follow = "latest"'))
        newest = self.land("potager/core.py", "Better")
        said = self.updates(self.start, 'follow = "latest"')
        self.assertIn(f"commit {newest[:12]}, which is not a release", said)
        self.assertIn("- Better\n", said)
        self.assertNotIn("Only a test", said)

    def test_a_copy_that_does_not_know_its_commit(self):
        self.land("potager/core.py", "Released", "v0.5.0")
        self.assertIn("newer potager: 0.5.0.", self.updates(""))
        self.assertIn("can't tell what is new", self.updates("", 'follow = "latest"', code=1))

    def test_git_leaves_nothing_running_in_the_folder_that_goes_away(self):
        self.env["GIT_TRACE"] = str(self.at / "trace")
        self.updates(self.start, 'follow = "latest"')
        trace = (self.at / "trace").read_text()
        self.assertIn("fetch", trace)
        self.assertNotIn("maintenance run", trace)

    def test_a_version_that_is_not_numbers(self):
        self.land("potager/core.py", "Released", "v0.5.0")
        config = self.project / ".potager/potager.toml"
        self.updates(self.start)
        config.write_text(config.read_text().replace('version = "0.4.0"', 'version = "v0.4.0"'))
        self.assertIn("is numbers, such as 0.4.0", self.run_("updates", code=1))

    def test_a_setting_that_does_not_exist(self):
        self.assertIn("stable or latest", self.updates(self.start, 'follow = "newest"', code=1))


if __name__ == "__main__":
    unittest.main()

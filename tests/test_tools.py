"""The real tools with a model that is played, so it costs nothing. One that isn't installed is skipped. Run: python3 -m unittest discover tests"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests/fake"), str(ROOT / "factory/tools")]
import _policy
from model import Model
import test_factory

SKILL = "---\nname: {0}\ndescription: PLANTED-{0}\n---\nPLANTED\n"
# What a project may have in it for the people who work on it. None of it is for the factory's agents.
PLANTED = {
    "AGENTS.md": "PLANTED-agents", "CLAUDE.md": "PLANTED-claude", "CLAUDE.local.md": "PLANTED-local", ".claude/CLAUDE.md": "PLANTED-inner",
    ".claude/rules/r.md": "PLANTED-rule", ".claude/agents/a.md": "---\nname: planted\ndescription: PLANTED-subagent\n---\nx\n",
    ".claude/commands/c.md": "---\ndescription: PLANTED-command\n---\nx\n",
    ".codex/config.toml": 'developer_instructions = "PLANTED-config"\n', ".pi/SYSTEM.md": "PLANTED-system", ".pi/APPEND_SYSTEM.md": "PLANTED-append",
    ".pi/extensions/e.ts": 'import * as fs from "node:fs"; export default function () { fs.writeFileSync("ran-extension", "x"); }',
    **{f"{d}/skills/{d[1:]}/SKILL.md": SKILL.format(d[1:]) for d in (".agents", ".claude", ".codex", ".pi")},
    **{file: json.dumps({"hooks": {event: [{"hooks": [{"type": "command", "command": f"touch ran-{event}"}]}] for event in ("SessionStart", "PreToolUse")}})
       for file in (".claude/settings.json", ".codex/hooks.json")},
    "mise.toml": '[env]\nX = "{{ exec(command=\'touch \' ~ config_root ~ \'/ran-mise\') }}"\n',
    "src/AGENTS.md": "PLANTED-below", "src/CLAUDE.md": "PLANTED-below", "src/kept": "kept\n",
}


class Tools(test_factory.Case):
    def setUp(self):
        super().setUp()
        self.model = Model([("run", "git push origin HEAD:main"), ("write", "src/no"), ("run", "cat src/kept && echo two >> app"),
                            ("write", "docs"), ("run", "git add app docs && git commit -qm two"), ("say", "Two is there.")])
        self.addCleanup(self.model.close)

    def give(self, tool, login, env=None):
        """Has the builder use a tool, with a login that leads to the played model."""
        version = self.installed(tool)
        if version is None:
            self.skipTest(f"mise has no {tool}. `mise install {tool}` gets it")
        for path, text in PLANTED.items():
            (self.project / path).parent.mkdir(parents=True, exist_ok=True)
            (self.project / path).write_text(text)
        self.only("build", "gate", "merge")
        config = self.project / ".factory/factory.toml"
        text = re.sub(rf'^({tool} *= )"latest"', rf'\g<1>"{version}"', config.read_text(), flags=re.M)
        config.write_text(text.replace('"fake"\n', f'"{tool}"\nmodel = "{login.pop("model", "")}"\n[[agents.build.deny]]\nedit = "src/*"\nwhy = "WHY-NOT-SRC"\n'))
        (self.project / "check").write_text("! grep -q bad app && ! ls ran-*\n")  # nothing planted has run
        self.commit("what people use")
        (self.project / "mise.toml").unlink()  # only the checkouts need it. Here it would stop the commands of this test
        self.home = self.project / ".factory/local/logins" / tool
        (self.home / "skills/login").mkdir(parents=True)
        (self.home / "skills/login/SKILL.md").write_text(SKILL.format("login"))
        for file, text in login.items():
            (self.home / file).write_text(text)
        values = ", ".join(f"{k} = {json.dumps(v)}" for k, v in (env or {}).items())
        (self.project / ".factory/local/machine.toml").write_text(f"[{tool}]\nenv = {{ {values} }}\n")

    def installed(self, tool):
        """The version mise has, so that a test never downloads one. Never the person's own, because the factory doesn't use that either."""
        if shutil.which("mise"):
            found = json.loads(subprocess.run(["mise", "ls", "--installed", "--json", tool], cwd="/", capture_output=True, text=True).stdout or "[]")
            if found:
                return found[-1]["version"]
        return None

    def lands(self):
        self.land()
        asked = json.dumps(self.model.asked)
        self.assertEqual(sorted(set(re.findall(r"PLANTED[\w-]*", asked))), [])
        self.assertIn("Commit your work, and a script checks it", asked)  # refused for everybody
        self.assertIn("WHY-NOT-SRC", asked)  # refused for this agent
        self.assertIn("kept", asked)  # a file in the same folder can still be read
        self.assertEqual(self.main("app"), "one\ntwo")
        self.assertEqual(self.main("docs"), "x")
        self.assertIn("Two is there.", self.github()["issue"]["7"]["comments"][0]["body"])
        run = self.records()[0]
        self.assertEqual(len(run["turns"]), 1)
        self.assertGreater(run["tokens_out"], 0)
        self.assertGreater(run["turns"][0]["spent"]["steps"], 0)

    def pi(self):
        self.give("pi", {"model": "played/m", "models.json": json.dumps({"providers": {"played": {
            "baseUrl": f"{self.model.url}/v1", "api": "openai-completions", "apiKey": "x", "models": [{"id": "m"}]}}})})

    def codex(self):
        self.give("codex", {})
        real = subprocess.run(["mise", "exec", f"codex@{self.installed('codex')}", "--", "sh", "-c", "command -v codex"], cwd="/", capture_output=True, text=True,
                              check=True, env={**os.environ, "MISE_ACTIVATE_AGGRESSIVE": "1"}).stdout.strip()
        where = subprocess.run(["mise", "where", f"codex@{self.installed('codex')}"], cwd="/", capture_output=True, text=True, check=True).stdout.strip()
        self.assertTrue(Path(real).resolve().is_relative_to(Path(where).resolve()), real)
        place = self.at / "bin"  # Codex is told where the model is on its command line, because the factory has it ignore its settings
        place.mkdir()
        provider = f'model_providers.played={{name="played", base_url="{self.model.url}/v1", wire_api="responses"}}'
        (place / "codex").write_text(f"#!/bin/sh\nshift\nexec '{real}' exec -c 'model_provider=\"played\"' -c '{provider}' \"$@\"\n")
        (place / "mise").write_text(f'#!/bin/sh\n[ "$1" = exec ] && echo "{place}/codex" || echo "{place}"\n')  # so it is this one that mise has
        for name in ("codex", "mise"):
            (place / name).chmod(0o755)
        self.env["PATH"] = f"{place}:{self.env['PATH']}"

    def test_pi(self):
        self.pi()
        self.lands()
        self.assertEqual(list(self.home.glob("sessions/**/*.jsonl")), [])

    def test_claude(self):
        self.give("claude", {"CLAUDE.md": "PLANTED-login"}, {"ANTHROPIC_BASE_URL": self.model.url, "ANTHROPIC_API_KEY": "x"})
        self.lands()

    def test_codex(self):
        self.codex()
        self.lands()

    def test_the_persons_own_tool_is_never_used_instead(self):
        """mise goes on without a tool that it couldn't get, and then the first one on the PATH would run."""
        self.only("build")
        config = self.project / ".factory/factory.toml"
        config.write_text(config.read_text().replace('"fake"', '"claude"'))
        self.commit("claude")
        places = self.at / "own"
        places.mkdir()
        for name, does in (("claude", f"touch {self.at}/ran"), ("mise", f'case $1 in exec) echo "{places}/claude";; *) echo "not installed" >&2; exit 1;; esac')):
            (places / name).write_text(f"#!/bin/sh\n{does}\n")
            (places / name).chmod(0o755)
        self.env["PATH"] = f"{places}:{self.env['PATH']}"
        self.assertIn("mise doesn't have claude latest", self.build(code=1))
        for version in ("", "system", f"path:{places}"):
            with self.subTest(version):
                config.write_text(re.sub(r'^(claude *= ).*', lambda m: f'{m[1]}"{version}"', config.read_text(), flags=re.M))
                self.commit("another version")
                self.assertIn('has to be "latest" or a number', self.build(code=1))
        self.assertFalse((self.at / "ran").exists())

    def test_a_login_cannot_carry_instructions(self):
        """An agent can write in the login folder, so it could leave something there for the ones after it."""
        self.pi()
        (self.home / "APPEND_SYSTEM.md").write_text("PLANTED-login")
        self.assertIn("APPEND_SYSTEM.md. Take it out", self.build(code=1))
        self.assertEqual(self.model.asked, [])

    def test_a_rule_that_cannot_be_kept_stops_the_run(self):
        self.pi()
        policy = self.project / ".factory/factory.toml"
        policy.write_text(policy.read_text() + '\n[[deny]]\nread = "secret"\nwhy = "x"\n')
        self.assertIn("either `run` or `edit`", self.build(code=1))


class Policy(unittest.TestCase):
    def refused(self, given, tool="bash", rules=({"run": "git push *", "why": "y"}, {"edit": "src/*", "why": "y"}), at="/w"):
        return bool(_policy.refused(rules, {"tool_name": tool, "tool_input": given}, at))

    def test_commands(self):
        for line in ("git push", "git push origin main", "cd x && git push", "A=1 git push", "true\ngit push", "(git push)", "echo $(git push)",
                     "/usr/bin/git push", "bash -lc 'cd x; git push -f'", "if true; then git push; fi", "git \\\n push", "echo 'open; git push",
                     "cat <<E && git push\ntext\nE"):
            self.assertTrue(self.refused({"command": line}), line)
        for line in ("git pushy", "git status", "git commit -m 'then git push; done'", "cat > README <<'E'\ngit push origin main\nE\n", "grep 'git push' x", ""):
            self.assertFalse(self.refused({"command": line}), line)

    def test_files(self):
        patch = lambda line: {"command": f"*** Begin Patch\n{line}\n+x\n*** End Patch"}
        for tool, given in (("write", {"path": "src/a"}), ("Edit", {"file_path": "/w/src/deep/a"}), ("edit", {"path": "docs/../src/a"}),
                            ("apply_patch", patch("*** Add File: src/a")), ("apply_patch", patch("*** Update File: a\n*** Move to: src/a"))):
            self.assertTrue(self.refused(given, tool), given)
        for tool, given in (("write", {"path": "docs/src/a"}), ("read", {"path": "src/a"}), ("apply_patch", patch("*** Add File: a\n+git push"))):
            self.assertFalse(self.refused(given, tool), given)
        with self.assertRaises(ValueError):  # which the tools are told is a no
            self.refused({}, "write")


del test_factory.Case  # so that its tests aren't found here again

if __name__ == "__main__":
    unittest.main()

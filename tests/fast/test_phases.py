"""Where a run's time went, and what a command is for. Run: python3 -m unittest discover tests/fast"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "potager"))
from core import phases
from core.basics import Stuck

COMMANDS = {
    "testing": [
        "cargo test -p a | tail -5", "cargo +nightly --locked nextest run", "python3 -m unittest discover tests", "uv run --with x pytest -q", "npm run test:unit",
        "npx --yes jest a", "yarn jest", "node --test", "bun test", "go test ./...", "swift test", "zig build test", "make -j 8 check", "mvn -q clean verify",
        "./gradlew :app:testDebugUnitTest", "xcodebuild test -scheme A", "ctest --output-on-failure", "bash scripts/run-tests", "python3 manage.py test -m slow", "python3 -W error -m pytest", "bash -o pipefail -c 'cargo test'", "python3 tests/test_a.py",
        # what stands around a command
        "cd /x && A=1 mise exec node@24 -- npm test", "mise exec -c 'cargo test'", "mise run test", "timeout -k 5 60 cargo test", "time env -u A B=1 cargo test",
        "bash -lc 'cd x; cargo test'", "/bin/zsh -lc \"cargo test\"", "for c in a b; do timeout 60 pytest $c; done", "if cargo test; then echo ok; fi",
        "while ! pytest; do sleep 1; done", "(cd x && cargo test)", "case x in a) cargo test;; esac", "cargo \\\n test", "OUT=$(cargo test 2>&1); echo \"$OUT\"",
        "echo \"it says $(cargo test)\"", "`cargo test`", "T='cargo test'; $T --all", "T='cargo test'; bash -c \"$T\"", "$CARGO test", "eval 'cargo test'",
        # it counts once, and testing comes first
        "cargo build && cargo test", "cargo test | tee log", "cat > a <<E && cargo test\nx\nE", "bash <<'E'\ncargo test\nE"],
    "building": [
        "cargo build", "cargo check", "cargo test --no-run", "make", "make -C test TEST=1", "npm ci", "npm run build", "go build ./test", "xcodebuild -scheme Test build",
        "docker build -t test .", "python3.12 -m pip install pytest", "clang-19 test.c", "./gradlew assembleDebug", "tsc -p .",
        "cargo build > log 2>&1", "cargo build &> log; tail log", "cat > a <<'E'\ntext\nE\ncargo build"],
    "editing": [
        "cat > a <<'E'\ncargo test; it's\nE", "cat <<E > a\ncargo test\nE", "cat > a <<-E\n\tcargo test\n\tE", "cat > a <<'E'\ncargo test", "apply_patch <<'P'\n+cargo test\nP",
        "echo cargo test > a", "grep x a > b", "sed -i s/a/b/ a", "sed -i.bak s/a/b/ a", "sed -Ei s/a/b/ a", "perl -pi -e s/a/b/ a", "find . -name a -exec rm {} +",
        "ls | xargs -n 1 rm", "git mv a b", "> a"],
    "reading": [
        "grep 'cargo test' a", "grep -rn \"cargo test\" . | head", "cat scripts/test.sh", "ls 2>/dev/null", "ls >&2", "# don't run cargo test\nls",
        "ls # it's no cargo test; cargo test", "sed -n 1,5p a", "git -C x diff", "command -v pytest", "[ -f test ] && cat test", "cat 'a", "X=(cargo test); ls"],
    "other": [
        "git commit -m 'cargo test; now'", "git commit -m \"$(cat <<'E'\ndon't cargo test\nE\n)\"", "echo 'open; cargo test", "echo cargo test", "python3 train.py > log",
        "python3 - <<'E'\ncargo test\nE", "npm run dev", "bash deploy.sh -c 'cargo test'", "sleep 5", "cd test", "", "'", "\"", "$(", "((", "<<", "\\", "$(" * 50000]}


class Phases(unittest.TestCase):
    def test_what_a_command_is_for(self):
        for kind, commands in COMMANDS.items():
            for command in commands:
                self.assertEqual(phases.of_command(command), kind, command[:200])

    def test_a_project_has_commands_of_its_own(self):
        mine = phases.own({"phases": {"testing": ["scripts/smoke *", "just try"], "other": ["make docs"]}})
        for command, kind in (("scripts/smoke", "testing"), ("cd x && timeout 9 ./scripts/smoke --all", "testing"), ("bash scripts/smoke", "testing"),
                              ("cat scripts/smoke", "reading"), ("just try", "testing"), ("just try-it", "other"), ("make docs", "other"), ("make", "building")):
            self.assertEqual(phases.of_command(command, mine), kind, command)
        for wrong in ({"tests": ["x"]}, {"testing": "x"}, {"testing": [1]}):
            with self.assertRaises(Stuck):
                phases.own({"phases": wrong})

    def test_tools_say_what_they_do(self):
        for kind, tools in {"reading": "Read Grep Glob LS WebFetch WebSearch web_search read find", "editing": "Edit Write NotebookEdit file_change apply_patch write",
                            "ai": "Task Agent", "other": "Bash command_execution mcp_tool_call"}.items():
            for tool in tools.split():
                self.assertEqual(phases.of_step(tool, "", {}), kind, tool)
        self.assertEqual(phases.of_step("command_execution", "cargo test", {}), "testing")

    def turn(self, *lines, began=100, ended=110):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as file:
            file.write("\n".join(line if isinstance(line, str) else json.dumps(line) for line in lines))
            file.flush()
            return phases.of_turn(Path(file.name), began, ended, {})

    def test_a_moment_counts_once(self):
        start = lambda key, at, tool, what="": {"at": at, "step": key, "tool": tool, "what": what}
        end = lambda key, at: {"at": at, "step": key}
        self.assertEqual(self.turn(), {"ai": 10})
        self.assertEqual(self.turn(  # tests with a search beside them, then the search alone
            start("a", 101, "Bash", "cargo test"), start("b", 102, "Grep"), end("a", 104), end("b", 105)), {"ai": 6, "reading": 1, "testing": 3})
        self.assertEqual(self.turn(  # another agent thinks, builds and thinks
            start("a", 101, "Agent"), start("b", 103, "Bash", "make"), end("b", 105), end("a", 109)), {"ai": 8, "building": 2})
        self.assertEqual(self.turn(start("a", 99, "Read"), end("a", 101), start("b", 108, "Bash", "make")), {"ai": 7, "reading": 1, "building": 2})  # stopped meanwhile

    def test_a_broken_record_is_no_problem(self):
        good = [{"at": 101, "step": "a", "tool": "Read", "what": None}, {"at": 102, "step": "a", "seconds": 1.0}]
        for bad in ('{"at": 10', "[]", "1", "null", "", '{"at": 103}', '{"at": "x", "step": "b", "tool": "Read"}', '{"at": NaN, "step": "b", "tool": "Read"}',
                    '{"at": 103, "step": "a", "seconds": "x"}', '{"at": 103, "step": ["b"], "seconds": 2}'):
            self.assertEqual(self.turn(*good, bad), {"ai": 9, "reading": 1}, bad)
        self.assertEqual(phases.of_turn(Path("/nowhere"), 0, 5, {}), {"ai": 5})

    def test_a_run_adds_up(self):
        turns = [{"phases": {"ai": 60, "building": 10}}, {"phases": {"ai": 30}}]
        spent = phases.of_run(120, turns, [{"seconds": 4, "passed": False}, {"seconds": 3, "passed": True}], 2)
        self.assertEqual(spent, {"ai": 90, "building": 10, "check": 7, "landing": 2, "rest": 11})
        self.assertEqual(phases.told(spent), "AI 1.5m (75%), programs 0.5m (25%): rest 0.2m, building 0.2m, check 0.1m, landing 0.0m")


if __name__ == "__main__":
    unittest.main()

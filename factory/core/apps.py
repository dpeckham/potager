"""Makes the factory's GitHub Apps: a person presses the buttons, and nothing is typed or downloaded.

GitHub has no way to make an app without a browser. It does take one that is described for it, and then sends the browser back here with a code,
which is worth the new app's key, once. Everything is saved as soon as it is there, so what was cut short goes on where it was.
"""
import contextlib
import fcntl
import functools
import html
from http.server import BaseHTTPRequestHandler
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
import webbrowser

from .basics import APPS, HERE, LOCAL, Stuck, key_of, lock, needs, repository, settings, with_setting
from .github import SERVER, App, Missing, Refused, ask
from .server import Server

LONGEST = 34  # GitHub takes no longer name for an app
PATIENCE = 3600  # seconds. A code from GitHub is good for as long
LOOK = 3  # seconds between looks at whether an app is installed


class Making:
    """One of the two apps, and how far it is: to make, to install, or done."""

    def __init__(self, who, extra):
        self.who, self.needs = who, {**needs(who), **extra}
        self.given = LOCAL / f"new-{who}.json"  # what GitHub said about the new app, until all of it is where it belongs
        self.state, self.code, self.slug, self.wrong, self.installed, self.done = secrets.token_urlsafe(24), "", "", "", False, False
        self.busy, self.pause, self.again = threading.Lock(), LOOK, 0
        if self.given.is_file():
            self.go_on()
        elif self.client_id() and not self.key.is_file():
            raise Stuck(f"factory.toml names the {who} already, but its private key isn't at {self.key}. Generate one on the app's page on GitHub, and put it there")
        elif not self.client_id() and self.key.exists():
            raise Stuck(f"{self.key} is there already, and factory.toml doesn't name the {who} it belongs to. Fill in `{APPS[who]}` under [github], or move the key away")
        elif self.client_id():
            try:
                self.slug = self.app().ask("/app", self.app().proof())["slug"]
            except Refused as refused:
                raise Stuck(f"the {who}: {refused}")

    @property
    def key(self):
        return key_of(self.who)

    def client_id(self):
        return settings().get("github", {}).get(APPS[self.who], "")

    def app(self):
        return App(self.client_id(), self.key, repository())

    @functools.cached_property
    def place(self):
        """Where the apps of the repository's owner are on GitHub. An organization has its own page for them, and what is made on a person's belongs to the person."""
        owner = repository().split("/")[0]
        kind = ask(f"/users/{urllib.parse.quote(owner)}", why={404: f"GitHub doesn't know {owner}, whose repository this is"})["type"]
        return f"{SERVER}/organizations/{urllib.parse.quote(owner)}/settings/apps" if kind == "Organization" else f"{SERVER}/settings/apps"

    def described(self, back):
        called = f"factory-{self.who}-{repository().split('/')[0]}"[:LONGEST].rstrip("-")  # not the project's name: the same apps can serve several
        return {"name": called, "url": f"{SERVER}/{repository()}", "redirect_url": back, "public": False, "default_events": [], "default_permissions": self.needs}

    def make(self, code):
        with self.busy:
            if not self.slug and not self.given.is_file() and re.fullmatch(r"[\w-]+", code):
                self.code, self.pause, self.again = code, LOOK, 0
        self.go_on()

    def go_on(self):
        """Gets the app and its key for the code, and puts them in place. What fails is tried again at the next look: by now the app is on GitHub."""
        with self.busy:
            if self.slug or not self.made() or self.code and time.time() < self.again:
                return
            try:
                if not self.given.is_file():
                    self.trade()
                self.settle()
            except (Refused, Stuck, OSError) as error:
                self.wrong = str(error)
                self.pause, self.again = min(2 * self.pause, 300), time.time() + self.pause  # GitHub answers only so many questions an hour from somebody it doesn't know

    def made(self):
        return bool(self.slug or self.code or self.given.is_file())

    def trade(self):
        """GitHub gives the app and its key once, so they are saved together before anything else can go wrong."""
        try:
            made = ask(f"/app-manifests/{self.code}/conversions", body={}, why={404: "GitHub doesn't know this code any more. If the app is there, delete it, and press the button again"})
        except Missing:
            self.code = ""
            raise
        owner = repository().split("/")[0]
        if made["owner"]["login"].lower() != owner.lower():
            self.code = ""
            raise Refused(f"the app belongs to {made['owner']['login']}, so it can't be installed on {repository()}. Delete it, sign in to GitHub as {owner}, and press the button again. "
                          f"If {owner} is an old name, change the remote `origin` first, and run this again")
        private(self.given, json.dumps({part: made[part] for part in ("client_id", "slug", "pem")}))
        self.code = ""

    def settle(self):
        """Puts the key and the client ID where they belong. It can be done again after it was cut short."""
        made = json.loads(self.given.read_text())
        try:
            if not self.key.exists():
                self.key.parent.mkdir(parents=True, exist_ok=True)
                private(self.key, made["pem"])
            elif self.key.read_text() != made["pem"]:
                raise Stuck(f"another key is at {self.key}. Move it away")
            with lock("apps"):  # the other app's name goes in the same file
                path = HERE / "factory.toml"
                path.write_text(with_setting(path.read_text(), "github", APPS[self.who], made["client_id"]))
        except (Stuck, OSError) as error:
            raise Stuck(f"the {self.who} is made, but not all of it could be put in place: {error}. Nothing is lost: it is in {self.given}. This is tried again until it works")
        self.given.unlink()
        self.slug, self.wrong = made["slug"], ""

    def look(self):
        """Is it installed by now, with what it needs?"""
        self.go_on()
        if self.slug and not self.done:
            try:
                missing = self.app().lacks(self.needs)
                self.installed, self.done = True, not missing
                self.wrong = f"It lacks permissions: {', '.join(missing)}. Add them, and then accept them where it is installed." if missing else ""
            except Missing:
                self.wrong = ""  # not installed yet
            except Refused as refused:
                self.wrong = str(refused)
        return self.done

    def shown(self, back):
        say = f"<h2>The {self.who}</h2><p>{ABOUT[self.who]}</p>" + (f"<p class=wrong>{html.escape(self.wrong)}</p>" if self.wrong else "")
        if self.done:
            return say + "<p>✓ Made and installed.</p>"
        if self.installed:
            return say + f'<a class=button target=_blank href="{html.escape(f"{self.place}/{urllib.parse.quote(self.slug)}/permissions")}">Change its permissions</a>'
        if self.made() and not self.slug:
            return say + "<p>It is on GitHub. Its key is still to be put in place.</p>"
        if self.slug:
            there = f"{SERVER}/apps/{urllib.parse.quote(self.slug)}/installations/new"
            return say + f'<p>✓ Made.</p><a class=button target=_blank href="{html.escape(there)}">Install it</a><p>Choose <b>Only select repositories</b>, and then <b>{html.escape(repository())}</b>.</p>'
        manifest = html.escape(json.dumps(self.described(back)))
        return say + (f'<form method=post action="{html.escape(self.place)}/new?state={self.state}"><input type=hidden name=manifest value="{manifest}">'
                      "<button class=button>Make it on GitHub</button></form><p>GitHub shows its name, which you can change, and asks you to confirm.</p>")


def private(path, text):
    """Writes a file that only this person can read. It is there whole, or not at all."""
    part = path.with_name(path.name + ".part")
    part.unlink(missing_ok=True)
    try:
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
            file.write(text)
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)  # no half of a key stays behind


ABOUT = {"builder": "It writes: branches, pull requests and comments.",
         "approver": "It judges: results of checks, approvals and merges. It is an app of its own, because GitHub lets nobody approve their own work."}
PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>The factory's GitHub Apps</title>
<style>:root{color-scheme:light dark}body{font:16px/1.5 system-ui;max-width:38rem;margin:3rem auto;padding:0 1rem}
.button{font:inherit;display:inline-block;padding:.5rem 1rem;border:0;border-radius:.4rem;background:#1f6feb;color:#fff;text-decoration:none;cursor:pointer}.wrong{color:#d1242f}</style>
<h1>The factory's GitHub Apps</h1><p>Everything the factory does on GitHub, it does as these two, and never as you.</p>%s
<script>const was = %s
setInterval(async () => {
  const now = await fetch("/far").then(r => r.json()).catch(() => null)
  if (now && JSON.stringify(now) !== JSON.stringify(was)) location.replace("/")
}, 2000)</script>"""


def make_apps(*args):
    if set(args) - {"--quiet", "--workflows"}:
        raise Stuck("`factory apps` takes --workflows, if agents may change what is in .github/workflows, and --quiet, to open no browser")
    LOCAL.mkdir(exist_ok=True)
    with open(LOCAL / "making-apps.lock", "w") as alone:
        try:
            fcntl.flock(alone, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stuck("`factory apps` runs already. Go on in the page that it opened, or stop it first")
        return serve(args)


def serve(args):
    makings = [Making(who, {"workflows": "write"} if "--workflows" in args else {}) for who in APPS]
    seen = threading.Event()  # the person's browser has the last page

    def far():
        """How far each is. The page asks, and shows itself again when this changes."""
        return [[m.made(), bool(m.slug), m.done, m.wrong] for m in makings]

    def ready():
        return all([m.look() for m in makings])

    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") not in (f"localhost:{port}", f"127.0.0.1:{port}"):  # so that a page somewhere else can't read it through your browser
                return self.send_error(403)
            path, _, query = self.path.partition("?")
            if path == "/made":
                return self.made(dict(urllib.parse.parse_qsl(query)))
            if path not in ("/", "/far"):
                return self.send_error(404)
            now = far()
            if path == "/far":
                return self.give("application/json", json.dumps(now))
            over = all(done for _, _, done, _ in now)
            end = "<p><b>Both are ready.</b> You can close this page.</p>" if over else ""
            self.give("text/html", PAGE % ("".join(m.shown(f"http://localhost:{port}/made") for m in makings) + end, json.dumps(now).replace("<", "\\u003c")))
            if over:
                seen.set()

        def made(self, said):
            making = next((m for m in makings if m.state == said.get("state")), None)
            if not making:  # it wasn't this page that asked for it
                return self.send_error(403)
            making.make(said.get("code", ""))
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def give(self, kind, text):
            body = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    if not ready():
        try:
            for making in makings:
                making.place  # before a page is shown that needs it
        except Refused as refused:
            raise Stuck(str(refused))
        server = Server(("127.0.0.1", 0), Page)
        port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://localhost:{port}/"
        print(f"make the factory's apps at {address}", flush=True)
        if "--quiet" not in args:
            threading.Thread(target=webbrowser.open, args=(address,), daemon=True).start()  # one in the terminal returns only when it is closed
        with contextlib.suppress(KeyboardInterrupt):
            until = time.time() + PATIENCE
            while not ready() and time.time() < until:
                time.sleep(LOOK)
            if ready():
                seen.wait(3 * LOOK)
        server.shutdown()
        for making in makings:
            with making.busy:  # a key that is on its way is saved first
                pass
    if not all(m.done for m in makings):
        why = "".join(f"\nThe {m.who}: {m.wrong}" for m in makings if m.wrong)
        why += "".join(f"\nThe {m.who} is on GitHub, but its key never got here. Delete it there first" for m in makings if m.code)
        raise Stuck(f"the apps aren't ready yet. What was made is saved: run `.factory/factory apps` again to go on{why}")
    print("Both apps are made and installed. Commit .factory/factory.toml, which names them. Their keys stay on this machine.\n"
          "`.factory/factory check` says whether they can do what they need to.")
    return 0

"""GitHub, as far as an app signs in to it. It checks the signature, and gives out one token."""
import atexit
import base64
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time

APPROVER = "Iv-approver"  # the other app. It has the same key here, which the real one hasn't
CLIENT, TOKEN, WHO = "Iv-test", "app-token", "demo-factory[bot] <42+demo-factory[bot]@users.noreply.github.com>"
INSTALLED = ("remote", "my.fork")  # the repositories it is on
ORGANIZATIONS = set()  # the owners of repositories that are one
OWNER = {"login": "dana", "type": "User"}  # whose apps they are
PRIVATE = set()  # apps that GitHub shows only to their owner
TROUBLE = []  # what goes wrong when a code is traded: "502", or seconds that it takes
CODES = {}  # what a code is worth, once: {code: the app that was made}
FOLDER = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, FOLDER)
KEY = FOLDER / "key.pem"
MAY = {"contents": "write", "issues": "write", "pull_requests": "write", "checks": "read", "actions": "read", "statuses": "write", "metadata": "read"}
subprocess.run(["openssl", "genrsa", "-out", str(KEY), "2048"], check=True, capture_output=True)
subprocess.run(["openssl", "rsa", "-in", str(KEY), "-pubout", "-out", str(FOLDER / "public.pem")], check=True, capture_output=True)


def signed(proof):
    head, claim, signature = proof.split(".")
    decode = lambda part: base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
    with tempfile.NamedTemporaryFile(dir=FOLDER) as file:
        file.write(decode(signature))
        file.flush()
        right = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(FOLDER / "public.pem"), "-signature", file.name],
                               input=f"{head}.{claim}".encode(), capture_output=True).returncode == 0
    who = json.loads(decode(claim))["iss"]
    return who if right and who in (CLIENT, APPROVER) else ""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        login = self.headers.get("Authorization", "").removeprefix("Bearer ")
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        who = signed(login) if login.count(".") == 2 else ""
        parts = self.path.split("/")
        if parts[1] == "app-manifests" and parts[3:] == ["conversions"] and self.command == "POST":
            trouble = TROUBLE.pop() if TROUBLE else 0
            made = CODES.pop(parts[2], None) if trouble != "502" else None
            code, answer = (201, {"pem": KEY.read_text(), **made}) if made else (502 if trouble == "502" else 404, {})
            time.sleep(0 if trouble == "502" else trouble)
        elif self.path == "/users/demo-approver%5Bbot%5D":
            code, answer = (200, {"id": 43}) if login == "approver-token" else (401, {})
        elif self.path == "/users/demo-factory%5Bbot%5D":
            code, answer = (200, {"id": 42}) if login == TOKEN else (401, {})
        elif parts[1] == "users" and "%5B" not in self.path:  # anybody can ask what an account is
            code, answer = 200, {"login": parts[2], "type": "Organization" if parts[2] in ORGANIZATIONS else "User"}
        elif parts[1] == "apps":
            code, answer = (404, {}) if parts[2] in PRIVATE else (200, {"slug": parts[2]})
        elif not who:
            code, answer = 401, {}
        elif self.path == "/app":
            code, answer = 200, {"slug": "demo-factory" if who == CLIENT else "demo-approver", "owner": OWNER}
        elif self.path.split("/")[-2:] in ([name, "installation"] for name in INSTALLED):
            code, answer = 200, {"id": 5}
        elif self.path == "/app/installations/5/access_tokens" and body in ({"repositories": [name]} for name in INSTALLED):
            until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)
            code, answer = 201, {"token": TOKEN if who == CLIENT else "approver-token", "expires_at": until.strftime("%Y-%m-%dT%H:%M:%SZ"), "permissions": MAY}
        else:
            code, answer = 404, {}
        data = json.dumps(answer).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_POST = do_GET


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}"

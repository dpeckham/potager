"""Where everything is on its way from "I want this" to `main`, and what it needs next.

It is worked out from GitHub each time and kept nowhere else, so any machine can go on where another one stopped. Only people who can write to the
repository and the potager's own apps are listened to. Whatever anybody else opens or says is as if it weren't there, because on a public repository anybody can.

  an issue           is asked for while the last word on it is a person's, or when the potager filed it as work. It waits while an open issue
                     blocks it or its status on GitHub is "Draft". Issues and pull requests each have their own labels for starting or waiting
  refs/potager-claims/<name>   who has the job, and which locks it holds
  potager/<name>     finished work from which a pull request is opened
  a commit status    `potager/<agent>` on the newest commit of a pull request: what that agent made of exactly this version
  a comment          says why. One with WAITING in it is a question, and nothing happens until a person answers
"""
from concurrent.futures import ThreadPoolExecutor
import dataclasses
import datetime
import fnmatch
import functools
import json
import re
import time

from . import asking, records
from .basics import BASE, MACHINE, OURS, Stuck, agents, app, as_app, base, builder, gh, hidden, last, machine, mirror, needs, not_here, settings, sha, working

WAITING = "<!-- potager: waits for a person -->"
FIXED, TIDIED = "<!-- potager: fixed -->", "<!-- potager: fixed by the reviewer -->"  # each time work on a pull request was sent back, and by whom it was fixed
BUILT = "<!-- potager: built -->"
FOUND = re.compile(r"<!-- potager: found (\d+) -->")  # how many reviews in a row led to this
WORK, URGENT, HOLD, BUG = "potager:work", "potager:urgent", "potager:hold", "bug"  # labels. The first is on what the potager asks of itself. The others are for people too
NEEDS_HUMAN = "potager:needs-human"  # for finding questions, never for controlling the scheduler
FOR = re.compile(rf"<!-- potager: for ([\w-]+) -->{re.escape(OURS)}\s*\Z")  # on work that the potager asks of itself: who asked for what led to it. Only at the end, where no agent writes
EDITS = """query($ids: [ID!]!) {nodes(ids: $ids) {
  ... on Comment {lastEditedAt editor {__typename login}}
  ... on Issue {timelineItems(last: 1, itemTypes: RENAMED_TITLE_EVENT) {nodes {... on RenamedTitleEvent {actor {__typename login}}}}}
  ... on PullRequest {timelineItems(last: 1, itemTypes: RENAMED_TITLE_EVENT) {nodes {... on RenamedTitleEvent {actor {__typename login}}}}}}}"""
LEFT_OUT = "(Somebody who isn't listened to changed what was here, so it is left out.)"
FIRST = "-first"  # after a reviewer's name: it looks before merging, not after
CANT_UPDATE = re.compile(r"Couldn't update (?P<name>\S.*?) from (?P<old>\S+) to (?P<new>\S+)")  # the title of an issue about a dependency that breaks the product
LATER = 1800  # seconds before something that went wrong by itself, not because of the work, is tried again
AWAY = 900  # seconds without a word from a machine before it counts as off
UPDATE = re.compile(rf"<!-- potager: update ([0-9a-f]{{40,64}}) -->\s*(?:<!-- potager: for [\w-]+ -->)?{re.escape(OURS)}\s*\Z")  # on the issue that asks for a newer potager: the commit. Only at the end, as FOR
MARKS = re.compile(r"<!-- (?:by the potager|potager:.*?) -->")  # what only the potager's own words may carry
PAGE = 100  # how many comments or reviews a list of them all gives for each. Reading one by itself gives every one
FIELDS = "id,number,title,body,url,author,createdAt,updatedAt,comments,labels"
ISSUE = FIELDS + ",blockedBy"  # only issues have this
DRAFT = "Draft"  # the status of an issue that is still being written. Its category has other statuses too, so only the name counts
STATUSES = """query($owner: String!, $name: String!, $after: String) {repository(owner: $owner, name: $name) {
  issues(states: OPEN, first: 100, after: $after) {pageInfo {hasNextPage endCursor} nodes {number status {name}}}}}"""
UNSEEN = "an issue that the potager can't see"
PULL = FIELDS + ",state,headRefName,headRefOid,baseRefName,isDraft,isCrossRepository,reviews,statusCheckRollup,mergeStateStatus,mergeCommit"


def since(at):
    """Seconds since a time as GitHub writes it."""
    return time.time() - datetime.datetime.fromisoformat(at).timestamp() if at else float("inf")


def pattern(path, patterns):
    return any(fnmatch.fnmatchcase(path, p) for p in patterns)


def bots():
    """The names of the potager's apps, everybody's, as they are on GitHub: `name[bot]`, which no person can be called."""
    return own_bots() | others(int(time.time() // 60))


def own_bots():
    for who in ("builder", "approver"):
        as_app(who)  # signing in tells the name
    return {app(who).name for who in ("builder", "approver")}


ANNOUNCED = "refs/potager-apps/"


def announced():
    """The apps that said they work as the potager here: whoever runs one has a pair. Only who can write to the repository can say so."""
    return {name for name in mirror("for-each-ref", "--format=%(refname:lstrip=2)", ANNOUNCED).split() if re.fullmatch(r"[\w-]+", name)}


def announce():
    """Says which apps work as the potager here, so that everybody else's knows what they write from a stranger's."""
    new = {name.removesuffix("[bot]") for name in own_bots()} - announced()
    if new:
        mirror("push", "-q", "--force", "origin", *(f"{BASE}:{ANNOUNCED}{name}" for name in sorted(new)))
        for name in new:
            mirror("update-ref", ANNOUNCED + name, BASE)


def unrecognised():
    """The apps that say they work as the potager, and that this one doesn't listen to."""
    return sorted(name for name in announced() if f"{name}[bot]" not in bots())


@functools.lru_cache(maxsize=1)
def others(minute):
    return {f"{name}[bot]" for name in announced() if vouched(name)}


def vouched(name):
    """Does this app belong to somebody the potager listens to? It keeps its access to the repository when its owner loses theirs."""
    owner = owner_of(name, int(time.time() // 3600)).lower()
    return bool(owner) and (person(owner) or owner == app().repository.split("/")[0].lower())  # an organization is nobody who can write, but the repository is its own


OWNERS = {}  # {(name of an app, hour): whose it is}


def owner_of(name, hour):
    """Whose app this is. GitHub doesn't tell of a private one, but that can only be installed where its owner is, so it counts as the repository's owner's.
    This isn't remembered, because it can be made public.

    An app that was uninstalled can be made private too, and what it wrote before then counts until the ref that names it is deleted. INSTALL.md says to do that."""
    if (name, hour) in OWNERS:
        return OWNERS[name, hour]
    done = gh("api", f"apps/{name}", check=False)
    if done.returncode:
        if re.search(r"HTTP 40[34]", done.stderr) and "rate limit" not in done.stderr.lower():
            return app().repository.split("/")[0]
        raise Stuck(f"GitHub didn't say whose app {name} is: {last(done.stderr, 300)}")
    OWNERS[name, hour] = (json.loads(done.stdout).get("owner") or {}).get("login") or ""  # an enterprise has none
    return OWNERS[name, hour]


def builds_for():
    """Whose requests this machine builds and repairs: the name of one person, in small letters, or nothing for everybody's.

    That uses the subscription of whoever runs it, so it is only theirs until they say otherwise. An app of an organization or an enterprise is nobody's own."""
    said = machine().get("builds_for", "me")
    if said not in ("me", "anyone"):
        raise Stuck('`builds_for` in .potager/local/machine.toml is "me" or "anyone"')
    as_app()  # signing in tells whose it is
    owner = app().owner
    return "" if said == "anyone" or owner.get("type") == "Organization" else owner.get("login", "").lower()  # an enterprise has no login


def every(address):
    """All of a list on GitHub, which gives it in pages."""
    found, page, more = [], 1, True
    while more:
        got = json.loads(gh("api", f"repos/{app().repository}/{address}{'&' if '?' in address else '?'}per_page={PAGE}&page={page}"))
        found, page, more = found + got, page + 1, len(got) == PAGE
    return found


def people():
    """The names, in small letters, of everybody who can write to the repository. Who loses that isn't listened to any more, a minute later at most."""
    return writers(int(time.time() // 60))


@functools.lru_cache(maxsize=1)
def writers(minute):
    return {one["login"].lower() for one in every("collaborators?permission=push") if one.get("type") == "User" and (one.get("permissions") or {}).get("push") is True}


def person(login):
    """Is this somebody the potager listens to? An app's name has to come with what tells it from a person's: `app/name` or `name[bot]`."""
    return (login or "").lower() in people()


@functools.cache
def app_called(login):
    """Is there an app with the name of this person?"""
    done = gh("api", f"users/{login}[bot]", check=False)
    if done.returncode and "HTTP 404" not in done.stderr:  # not an answer, so it isn't remembered as one
        raise Stuck(f"GitHub didn't say whether there is an app called {login}: {last(done.stderr, 300)}")
    return not done.returncode


EDITORS = {}  # {(id, *version): what `editors` gives}


def editors(id, *version):
    """Who changed the text of something on GitHub last, and who its title: (kind, name) for each, or nothing if nobody did. `version` is anything that is
    different after a change, so that it is looked up again."""
    look_up_editors([(id, *version)])
    return EDITORS[id, *version]


def look_up_editors(asked):
    """Asks GitHub about many at once, as `look_up_authors` does. `asked` has (id, *version) for each."""
    asked = [key for key in asked if key not in EDITORS]
    name = lambda one: (one["__typename"], one["login"]) if one else ("", "")
    for at in range(0, len(asked), PAGE):
        some = asked[at:at + PAGE]
        found = json.loads(gh("api", "graphql", "-f", f"query={EDITS}", *(part for key in some for part in ("-f", f"ids[]={key[0]}"))))["data"]["nodes"]
        for key, one in zip(some, found):
            renamed = (one.get("timelineItems") or {}).get("nodes")
            EDITORS[key] = name(one.get("editor")) if one.get("lastEditedAt") else None, name(renamed[-1].get("actor")) if renamed else None


def altered(id, *version):
    """Which parts of this, "text" and "title", were changed last by somebody the potager doesn't listen to. In an organization, a moderator can change what
    others wrote without being able to write to the repository."""
    ours = lambda kind, name: person(name) if kind == "User" else kind == "Bot" and f"{name}[bot]" in bots()
    return [part for part, who in zip(("text", "title"), editors(id, *version)) if who and not ours(*who)]


def renamed(issue):
    """Does the title of an issue, as GitHub lists it, come from somebody the potager doesn't listen to? Then no agent is told of it."""
    return "title" in altered(issue["id"], issue["updatedAt"], issue["title"])


def said_by_person(said):
    """Is this comment or review by somebody the potager listens to? gh gives only the bare name of an app here. GitHub says of people who belong to the
    repository that they do, but not of a member who keeps that private, so then it counts only if no app has that name."""
    login = (said.get("author") or {}).get("login")
    return person(login) and (said.get("authorAssociation") in ("OWNER", "MEMBER", "COLLABORATOR") or not app_called(login))


def lacking(again=False):
    """The apps that lack a permission that the potager needs, or nothing. `again` asks GitHub anew, also when this signed in a moment ago."""
    alone = app("approver") is app()
    found = []
    for who in ("builder",) if alone else ("builder", "approver"):
        one = app(who)
        missing = one.lacks(needs(who, alone), again)
        if not missing:
            continue
        people = lambda account: f"whoever manages the apps of {account.get('login')}" if account.get("type") == "Organization" else account.get("login")
        found.append({"who": who, "app": one.name, "missing": missing, "add": one.permissions_page(), "accept": one.installed_at,
                      "owner": people(one.owner) or "whoever owns the app", "installer": people(one.account) or "whoever installed it"})
    return found


def lacking_as_text(found):
    """The warning about what `lacking` found, for a terminal and for `notify`."""
    said = []
    for one in found:
        several = len(one["missing"]) > 1
        it = "them" if several else "it"
        said.append(f"{one['app']}, the {one['who']}, lacks {'permissions' if several else 'a permission'} on GitHub: {', '.join(one['missing'])}. The potager can't add {it} itself.\n"
                    f"  1. The app's owner, {one['owner']}, adds {it} on the app's page: {one['add']}\n"
                    f"  2. Then {one['installer']} accepts {it} on the installation's page: {one['accept']}")
    return "\n".join(said)


def signs_in():
    """What is wrong with the potager's apps on GitHub. Better known now than in the middle of a job. A permission that one lacks is for `lacking`."""
    alone = app("approver") is app()
    for who in ("builder",) if alone else ("builder", "approver"):
        as_app(who)
    builds_for(), not_here()  # these stop if a setting is wrong
    try:
        gh("issue", "list", "--limit", "1", "--json", "blockedBy")  # and this if gh is too old
    except TooOld:
        raise
    except Stuck:
        if not lacking():  # otherwise that can be why, and it is only warned about
            raise
    if not alone and app().name == app("approver").name:
        return "`client_id` and `approver` under [github] are the same app, and GitHub lets none approve its own work"
    return ""


BY_APP = {}  # {id of a comment: did an app say it?}. That never changes


def named_as_potager(said):
    """Has who said this the name of one of the potager's apps? gh gives only the bare name, which can be a person's too."""
    return f"{(said.get('author') or {}).get('login')}[bot]" in bots()


def look_up_authors(comments):
    """Asks GitHub about many comments at once, because each question takes time and some of its quota."""
    ids = [c["id"] for c in comments if not c.get("viewerDidAuthor") and c.get("id") not in BY_APP and named_as_potager(c)]
    for at in range(0, len(ids), PAGE):
        found = json.loads(gh("api", "graphql", "-f", "query=query($ids: [ID!]!) {nodes(ids: $ids) {id ... on Comment {author {__typename}}}}",
                              *(part for id in ids[at:at + PAGE] for part in ("-f", f"ids[]={id}"))))["data"]["nodes"]
        BY_APP.update({one["id"]: (one.get("author") or {}).get("__typename") == "Bot" for one in found if one})


def said_by_potager(said):
    """Is this comment by one of the potager's apps, whoever runs it? A name or a mark in the text could be anybody's."""
    if said.get("viewerDidAuthor"):
        return True
    look_up_authors([said])
    return named_as_potager(said) and BY_APP.get(said["id"], False)


def trusted(data):
    """Did a person who can write to the repository, or the potager, open this issue or pull request? gh writes an app as `app/name`, and no person can be called that."""
    author = data.get("author") or {}
    if author.get("is_bot"):
        return author.get("login") in {f"app/{name.removesuffix('[bot]')}" for name in bots()}
    return person(author.get("login"))


def persons(text):
    """A person's words. A mark of the potager's in them, such as in a quote, doesn't make them the potager's."""
    return MARKS.sub("", text or "")


class Pickup:
    """Which labels a project uses to choose work. Only issues have a hold label by default."""

    def __init__(self, section):
        setup = settings().get(section, {})
        if not isinstance(setup, dict):
            raise Stuck(f"[{section}] in potager.toml must be a table")
        for key, value in setup.items():
            if key not in ("require_label", "hold_label"):
                raise Stuck(f"[{section}] in potager.toml takes require_label and hold_label, not {key}")
            if not isinstance(value, str) or not value or value != value.strip():
                raise Stuck(f"[{section}] in potager.toml: {key} needs a label name")
        self.required = setup.get("require_label", "")
        self.hold = setup.get("hold_label", HOLD if section == "issues" else "")
        if self.required and self.required.casefold() == self.hold.casefold():
            raise Stuck(f"[{section}] in potager.toml: require_label and hold_label must be different")


class Item:
    """An issue, with what people and the potager said about it. Strangers are left out."""

    section = "issues"

    @classmethod
    def many(cls, rows):
        """Read the project's label settings once for the whole list."""
        pickup = Pickup(cls.section)
        return (cls(row, pickup) for row in rows)

    def __init__(self, data, pickup=None):
        self.data = data
        self.number, self.title, self.url = data["number"], data["title"], data["url"]
        self.body = data["body"] or "" if (data.get("author") or {}).get("is_bot") else persons(data["body"])
        labels = data.get("labels") or []
        if len(labels) >= PAGE:  # a hold can be beyond the first page, also on a pull request
            labels = every(f"issues/{self.number}/labels")
        self.labels = {label["name"] for label in labels}
        pickup = pickup or Pickup(self.section)
        names = {name.casefold() for name in self.labels}
        self.held = pickup.hold if pickup.hold.casefold() in names else ""
        self.missing = pickup.required if pickup.required.casefold() not in names else ""
        said, self.lost = [], []  # lost: where a person said something that somebody else changed
        changed = lambda c: c.get("includesCreatedEdit") and altered(c["id"], data.get("updatedAt"), c["body"])
        for c in data["comments"]:
            if said_by_potager(c):
                text = LEFT_OUT if changed(c) else c["body"]
                text = text if OURS in text else f"{text}\n\n{OURS}"
            elif said_by_person(c):
                if changed(c):
                    self.lost.append(c.get("url") or "")
                    continue
                text = persons(c["body"])
            else:
                continue
            said.append((c.get("createdAt") or "", (c.get("author") or {}).get("login", "somebody"), text))
        self.said = sorted(said, key=lambda s: s[0])

    @property
    def asker(self):
        """The person who asked for it, or for what led to it, if one did who still can."""
        return reachable(self.asked_by)

    @property
    def asked_by(self):
        author = self.data.get("author") or {}
        led = FOR.search(self.body) if author.get("is_bot") else None
        return led[1] if led else author.get("login")

    @functools.cached_property
    def requested_by(self):
        """Whose request it is, in small letters: who asked for it or for what led to it, or else who answered the potager last. Nothing if nobody did
        who still can. Unlike `asker`, it stops when GitHub doesn't say who can: nobody's request would be built at anybody's cost."""
        answered = (who for _, who, text in reversed(self.said) if OURS not in text)
        return next((who.lower() for who in (self.asked_by, *answered) if person(who)), "")

    @property
    def version(self):
        """What `editors` is asked about its text and title, or nothing for what GitHub gave no id."""
        return (self.data["id"], self.data.get("updatedAt"), self.title, self.body) if self.data.get("id") else None

    def parts(self):
        """Which of its text and title somebody changed who isn't listened to."""
        return altered(*self.version) if self.version else []

    @property
    def altered(self):
        """Why it can't go on as it is now, or nothing: what a person asked for isn't what it says any more."""
        return self.waits([f"the {part} of #{self.number}" for part in self.parts()])

    def waits(self, parts):
        parts = [*parts, *(f"what a person said on #{self.number} ({url})" for url in self.lost)]
        return f"Somebody who can't write to the repository was the last to change {' and '.join(parts)}. If it is right now, change something in just that yourself and save it" if parts else ""

    @property
    def words(self):
        """Its title and its text, as an agent may be told. Many apps write something into a pull request, so that is no reason to stop."""
        parts = self.parts()
        return f"Number {self.number}" if "title" in parts else self.title, LEFT_OUT if "text" in parts else self.body

    @property
    def last(self):
        return self.said[-1][2] if self.said else self.body

    @property
    def needs(self):
        """What a machine has to be for this, from labels such as `on:intel`."""
        return {name[3:] for name in self.labels if name.startswith("on:")}

    @property
    def wanted(self):
        """Is it for the potager to do? What the potager said last is waiting for an answer, unless it is work that it filed for itself. A label alone
        doesn't make work of a question: whoever can triage can set one."""
        return OURS not in self.last or WORK in self.labels and WAITING not in self.body and not self.said

    @property
    def pause(self):
        """Why no new work starts on this item, regardless of the labels on any related issue or pull request."""
        if self.held:
            if self.missing:
                return f"On hold. Add {self.missing} and take the label {self.held} off to start work"
            return f"On hold. Take the label {self.held} off to go on with it"
        if self.missing:
            return f"Waiting for opt-in. Add the label {self.missing} to start work"
        return ""

    @property
    def blockers(self):
        """The open issues that GitHub says block this one, as [(how it is named, its number if it is in this repository)]. Only GitHub's own links count."""
        links = self.data.get("blockedBy") or {}
        nodes, here, found = [n for n in links.get("nodes") or [] if n], self.url.rsplit("/", 1)[0], []
        for one in nodes:
            if one["state"].upper() != "CLOSED":
                there = one["url"].rsplit("/", 1)[0]
                found.append((f"#{one['number']}", one["number"]) if there == here else (f"{'/'.join(there.split('/')[-3:-1])}#{one['number']}", None))
        # One that isn't shown may be open, so it counts
        return found + [(UNSEEN, None)] * ((links.get("totalCount") or 0) > len(nodes))


class Pull(Item):
    section = "pull_requests"

    def __init__(self, data, pickup=None):
        super().__init__(data, pickup)
        self.sha, self.branch, self.state = data["headRefOid"], data["headRefName"], data.get("state", "OPEN")
        self.elsewhere, self.draft = data.get("isCrossRepository"), data.get("isDraft") or data["baseRefName"] != base()
        self.merged = (data.get("mergeCommit") or {}).get("oid", "")
        self.blocked = data.get("mergeStateStatus") in ("BLOCKED", "UNKNOWN")  # by GitHub's rules for the base branch. Unknown is while GitHub works it out
        # Only human reviews count as replies.
        for word in (r for r in data.get("reviews") or [] if (r["body"] or r["state"] == "CHANGES_REQUESTED") and said_by_person(r)):
            self.said.append((word.get("submittedAt") or "", (word.get("author") or {}).get("login", "somebody"), persons(word["body"]) or "See what is written beside the code."))
        self.said.sort(key=lambda s: s[0])
        self.results, self.others = {}, {}
        for one in data.get("statusCheckRollup") or []:
            name = one.get("context") or one.get("name") or ""
            if name.startswith("potager/"):
                self.results[name.removeprefix("potager/")] = (one["state"].lower(), one.get("startedAt") or "")
            else:
                state = (one.get("state") or one.get("conclusion") or "pending").lower()
                self.others[name] = "pending" if state in ("pending", "expected", "") else "success" if state in ("success", "neutral", "skipped") else "failure"

    @property
    def altered(self):
        """Only what people said on it counts here. Apps write into its text and title, and that is left out by itself."""
        return self.waits([])

    @property
    def issue(self):
        """The issue it was built for."""
        found = re.fullmatch(r"potager/issue-(\d+)", self.branch)
        return int(found[1]) if found else None

    @property
    def agent(self):
        """The agent that made it by itself, on its schedule."""
        name = self.branch.removeprefix("potager/")
        if not self.issue:
            return name if name != self.branch and name in agents() else ""
        # Not from the issue's label, which can have changed since
        return next((r["agent"] for r in reversed(records.runs()) if r.get("pull") == self.number and r["outcome"] == "proposed" and not r.get("trial")), builder())

    def result(self, name):
        """What an agent made of this version, or nothing if it is to look (again)."""
        state, at = self.results.get(name, ("", ""))
        return "" if state in ("error", "pending") and since(at) > LATER else state

    def touched(self):
        """The files it changes. Nothing is known about a version that hasn't been fetched yet."""
        if not sha(self.sha):
            return []
        return mirror("diff", "--name-status", "--no-renames", "-z", f"{BASE}...{self.sha}").split("\0")[1::2]

    def count(self, mark):
        """How often something happened to it since a person last said something."""
        times = 0
        for _, _, text in self.said:
            times = 0 if OURS not in text else times + (mark in text)
        return times


@dataclasses.dataclass
class Now:
    """All that is open, at one moment."""
    issues: dict
    pulls: list
    merged: list
    claims: dict
    unknown: dict  # {branch of the potager: address of an open pull request for it that isn't by anybody the potager knows}
    drafts: set = dataclasses.field(default_factory=set)  # the numbers of the issues that are drafts
    unread: str = ""  # why it isn't known which are drafts. Then no issue is started


def listed(kind, state, fields, *more):
    """The issues or pull requests that aren't by strangers, each with all that was said. `fields` has to name `author`."""
    return without_strangers(kind, fields, everybodys(kind, state, fields, *more))


def everybodys(kind, state, fields, *more):
    return json.loads(gh(kind, "list", "--state", state, "--json", fields, *more))


def without_strangers(kind, fields, found):
    found = [d for d in found if trusted(d)]
    # A list stops after a page, and then comments by strangers could push what counts out of sight.
    found = [json.loads(gh(kind, "view", str(d["number"]), "--json", fields)) if any(len(d.get(k) or []) >= PAGE for k in ("comments", "reviews")) else d for d in found]
    look_up_authors([c for d in found for c in d.get("comments") or []])
    return found


def now(together=False):
    """Issues are read first, and what is at work last. So whatever is finished meanwhile is seen as done, or as still going, and not as new.

    With `together`, what was merged is asked for beside the rest, which is quicker. A merge in between can then be missing until the next look, so it is only
    for showing, and not for deciding what to start."""
    bots(), people()  # signed in, and known, before two ask at once
    with ThreadPoolExecutor(2) as pool:
        past = pool.submit(merged) if together and reviewers() else None
        issues = {i.number: i for i in Item.many(listed("issue", "open", ISSUE, "--limit", "100000"))}
        drafting = pool.submit(drafts)  # only after the issues, so that a new draft can't be among them and not be known as one
        found = everybodys("pr", "open", PULL, "--limit", "1000")
        pulls = list(Pull.many(without_strangers("pr", PULL, found)))
    try:
        drafted, unread = drafting.result(), ""
    except Stuck as stuck:  # what is under way goes on all the same
        drafted, unread = set(), str(stuck)
    look_up_editors([item.version for item in issues.values() if item.version])
    known, branches_ = {p.number for p in pulls}, proposed(found)
    for item in (*issues.values(), *pulls):
        item.requested_by  # looked up here, so that who has all this needs nothing more from GitHub
    unknown = {branch: p["url"] for branch, p in branches_.items() if branch.startswith("potager/") and p["number"] not in known}
    done = past.result() if past else merged() if reviewers() else []
    return Now(issues, sorted(pulls, key=lambda p: p.number), done, claims(branches_), unknown, drafted, unread)


def drafts():
    """The numbers of the open issues whose status is "Draft". GraphQL is asked, because it says so when GitHub no longer has statuses as they are now,
    which are a preview. Stops when it can't be told: a draft must not be built."""
    owner, name = app().repository.split("/")
    found, after = set(), []
    while True:
        done = gh("api", "graphql", "-f", f"query={STATUSES}", "-f", f"owner={owner}", "-f", f"name={name}", *after, check=False)
        try:
            if done.returncode:
                raise ValueError(last(done.stderr or done.stdout, 300))
            page = json.loads(done.stdout)["data"]["repository"]["issues"]
            found |= {one["number"] for one in page["nodes"] if (one["status"] or {}).get("name") == DRAFT}
            if not page["pageInfo"]["hasNextPage"]:
                return found
            after = ["-f", f"after={page['pageInfo']['endCursor']}"]
        except (ValueError, KeyError, TypeError) as error:
            raise Stuck(f"GitHub didn't say which issues are drafts, so no issue is started: {error}")


def proposed(found):
    """{branch: pull request} for those from a branch of this repository. Whoever opened one, its branch isn't free. A fork's branch only has the same name."""
    return {p["headRefName"]: p for p in found if not p.get("isCrossRepository")}


def merged():
    """What was merged lately and went through the potager. GitHub knows nothing about its older ones to review, and they are left alone."""
    found = Pull.many(listed("pr", "merged", PULL, "--search", "sort:updated-desc", "--limit", "100"))
    return [p for p in found if p.results and not p.draft]


def landed_as(commit):
    """The pull request that was merged as this commit, of which the start is enough, or nothing if it isn't among the last ones."""
    found = listed("pr", "merged", PULL, "--search", "sort:updated-desc", "--limit", "100")
    return next((Pull(p) for p in found if ((p.get("mergeCommit") or {}).get("oid") or "").startswith(commit)), None)


def one(number):
    """A pull request, or nothing if it is a stranger's."""
    data = json.loads(gh("pr", "view", str(number), "--json", PULL))
    return Pull(data) if trusted(data) else None


def beside(number):
    """What people and the potager wrote beside the code of a pull request, newest last. Strangers are left out."""
    who = lambda c: (c.get("user") or {}).get("login")
    return [c for c in every(f"pulls/{number}/comments?sort=created&direction=asc") if person(who(c)) or who(c) in bots()]


# --- who is at work

CLAIMS = "refs/potager-claims/"
VERSION = "refs/potager-locks/version"


@dataclasses.dataclass(frozen=True)
class Job:
    name: str
    resource: str = ""
    mode: str = ""
    named: str = ""

    def conflicts(self, other):
        return (self.name == other.name or bool(self.named and self.named == other.named)
                or bool(self.resource and self.resource == other.resource and "write" in (self.mode, other.mode)))


def job(what):
    """A job has its own identity even when it shares a lock with other jobs."""
    name, setup = what[0], agents()[what[0]]
    kind = setup["when"]
    numbered = kind in ("issue", "pull", "failed", "ready", "merged")
    default = "merge" if kind == "ready" else ""
    named = setup.get("named_lock", default if numbered else "caretaking")
    if "named_lock" in setup and (not isinstance(named, str) or not named.strip()):
        raise Stuck(f"[agents.{name}] in potager.toml: named_lock needs a nonempty name")
    mode = setup.get("lock", "write")
    if mode not in ("read", "write") or "lock" in setup and not numbered:
        raise Stuck(f"[agents.{name}] in potager.toml: lock is read or write for an issue or pull request")
    if not numbered:
        return Job(name, named=named)
    resource = f"issue-{what[1]}" if kind == "issue" else f"pr-{what[1]}"
    key = resource if kind == "issue" and mode == "write" else f"{name}-{what[1]}"
    return Job(key, resource, mode, named)


def lock(what):
    return job(what).name


def for_issue(number):
    return f"issue-{number}"


def branches(prefix="refs/remotes/origin/potager/"):
    """{name: (commit, seconds old, first line)} below a ref prefix."""
    form = f"%(refname:lstrip={prefix.count('/')})%00%(objectname)%00%(committerdate:unix)%00%(contents:subject)"
    rows = [line.split("\0") for line in mirror("for-each-ref", f"--format={form}", prefix).splitlines()]
    return {name: (commit, time.time() - int(at), subject) for name, commit, at, subject in rows}


class Claims(dict):
    """Owners by job, including branches reserved for pull requests. Only live claims hold locks."""
    def __init__(self):
        super().__init__()
        self.locks = {}

    def blocker(self, wanted):
        if wanted.name in self:
            return wanted.name
        if wanted.resource.startswith("issue-") and wanted.resource in self:
            return wanted.resource
        return next((name for name, held in self.locks.items() if wanted.conflicts(held)), None)


def claims(open_, hidden=None, heads=None):
    """`open_` has the branches that a pull request is open for."""
    found = Claims()
    for name, (_, old, subject) in (branches() if heads is None else heads).items():
        by = subject.split()
        if by[:2] == ["potager", "claim"] and len(by) >= 4:
            if by[2] != MACHINE or working(by[3]):
                found[name] = by[2]
                if name in agents() and agents()[name]["when"] == "ready":
                    found.locks[name] = Job(name, named="merge")
        elif f"potager/{name}" in open_ or old < 600:
            found[name] = ""
    for name, (_, _, subject) in (branches(CLAIMS) if hidden is None else hidden).items():
        by = subject.split(maxsplit=5)
        if len(by) < 4 or by[:2] != ["potager", "claim"]:
            found[name] = "unknown"
        elif by[2] != MACHINE or working(by[3]):
            found[name] = by[2]
            try:
                found.locks[name] = Job(name, **json.loads(by[5])) if len(by) == 6 else Job(name)
            except (ValueError, TypeError) as error:
                raise Stuck(f"can't read the locks in {CLAIMS}{name}: {error}")
    return found


# --- the gates

def reviewers():
    return {name: setup for name, setup in agents().items() if setup["when"] == "merged"}


def gates(pull):
    """What has to say yes before this can be merged: {name of its result: agent}."""
    found = {name: name for name, setup in agents().items() if setup["when"] == "pull"}
    early = {name: setup.get("before_merge", []) for name, setup in reviewers().items()}
    if early:
        touched = pull.touched()
        potager = any(t.startswith(".potager/") for t in touched)  # a change to the potager is always one that can't wait
        found.update({name + FIRST: name for name, patterns in early.items() if potager or any(pattern(t, patterns) for t in touched)})
    return found


def command(name, project):
    """The command that a gate runs."""
    return agents()[name].get("check") or project.get("check", "")


@dataclasses.dataclass
class Stage:
    group: str  # you, moving or waiting
    say: str
    jobs: list = dataclasses.field(default_factory=list)  # the agents that can go on with it


def runs_on(setup, am):
    """May this agent run on a machine that is `am`? One without `on` runs anywhere."""
    return not setup.get("on") or setup["on"] in am


def of_kind(when):
    return [name for name, setup in agents().items() if setup["when"] == when]


def builders(issue):
    """The agents that may build this. One with a `label` is for the issues that have it, and the others are for the rest. If there is none for an issue, all are,
    so that turning on only one of them leaves nothing undone."""
    label = {name: agents()[name].get("label") for name in of_kind("issue")}
    return [n for n in label if label[n] in issue.labels] or [n for n in label if not label[n]] or [*label]


def stage(pull, issues):
    """What an open pull request needs next."""
    issue = issues.get(pull.issue)
    if pull.draft:
        return Stage("you", "It is a draft, or meant for another branch. The potager leaves it alone")
    if pull.pause:
        return Stage("waiting", pull.pause)
    if pull.issue and not issue:
        return Stage("you", f"Issue #{pull.issue}, which asked for it, was closed, or whoever asked can't write to the repository any more. Close this too, or open that again, or ask for it yourself")
    changed = issue and issue.altered or pull.altered
    if changed:
        return Stage("you", changed)
    if not sha(pull.sha):
        return Stage("moving", "It just changed")
    spoke = bool(pull.said and OURS not in pull.last or issue and issue.said and OURS not in issue.last)
    if pull.said and WAITING in pull.last and not spoke:
        return Stage("you", question(pull.last))
    need = gates(pull)
    results = {name: pull.result(name) for name in [*need, *of_kind("ready")]}
    bad = [name for name, state in results.items() if state == "failure"]
    if spoke or bad:
        why = "Somebody asked for something more" if spoke else f"Sent back by {names(bad)}, and being fixed"
        return Stage("moving", why, of_kind("failed")) if of_kind("failed") else Stage("you", f"Sent back by {names(bad)}, and no agent fixes what is sent back")
    todo = [name for name in need if not results[name]]
    if todo:
        return Stage("moving", f"Waiting for {names(todo)}", [need[name] for name in todo])
    troubled = [name for name, state in results.items() if state == "error" or state == "pending" and name in need]  # a gate has to say yes
    if troubled:
        return Stage("waiting", f"{names(troubled)} couldn't go on, and will be tried again")
    slow = [name for name, state in pull.others.items() if state == "pending"]
    if slow:
        return Stage("waiting", f"Waiting for {', '.join(slow)} on GitHub")
    refused = [name for name, state in results.items() if state == "pending"]
    if refused and pull.blocked and "failure" not in pull.others.values():  # the next try sends back what failed
        return Stage("waiting", f"GitHub doesn't merge it yet. {names(refused)} tries again once nothing blocks it there, or else within {LATER // 60} minutes")
    if not reviewers() and any(t.startswith(".potager/") for t in pull.touched()):
        return Stage("you", "This changes the potager and needs review before merging. No review agent is configured")
    return Stage("moving", "Ready to be merged", of_kind("ready")) if of_kind("ready") else Stage("you", "Ready. No agent merges, so that is up to you")


def listing(things):
    """As a sentence names them: a, b and c."""
    return " and ".join(filter(None, (", ".join(things[:-1]), *things[-1:])))


def circles(issues):
    """The issues that block each other in a circle, so that none of them can ever start: {number: the numbers of its circle}. `issues` are those not under way."""
    after = {number: {n for _, n in issue.blockers if n in issues} for number, issue in issues.items()}

    def reached(start):
        found, todo = set(), [*after[start]]
        while todo:
            number = todo.pop()
            if number not in found:
                found.add(number)
                todo += after[number]
        return found
    reach = {number: reached(number) for number, blocked in after.items() if blocked}
    return {number: sorted(n for n in found if number in reach.get(n, ())) for number, found in reach.items() if number in found}


def names(results):
    return ", ".join(r.removesuffix(FIRST) for r in results)


def question(text):
    """The first thing the potager said, without the small print."""
    plain = [line.strip("*# ") for line in re.sub(r"<!--.*?-->|<details>.*?</details>", "", text, flags=re.S).splitlines()]
    return next((line for line in plain if line and not asking.HEADING.fullmatch(line)), "")[:300]


def for_us(item, whose):
    """Is this for a machine that builds for `whose`, as `builds_for` gives it? What nobody asked for is for whoever is there."""
    return not whose or item.requested_by in ("", whose)


def jobs(state, am):
    """Everything about issues and pull requests that this machine can start now, the most pressing first: [(job, what it depends on)].

    What is almost done goes first, because it takes the least and somebody is waiting. A job isn't started twice for the same reason."""
    setups, found, whose, idle = agents(), [], builds_for(), not_here()
    order = {"ready": 0, "pull": 1, "merged": 1, "failed": 2}
    for pull in state.pulls:
        why = (pull.sha, tuple(sorted(pull.results.items())), len(pull.said))
        on_github = (tuple(sorted(pull.others.items())), pull.blocked)  # only merging depends on it
        for name in stage(pull, state.issues).jobs:
            when = setups[name]["when"]
            if when == "failed" and not for_us(state.issues.get(pull.issue) or pull, whose):
                continue
            found.append((order[when], pull.number, (name, str(pull.number)), why + on_github if when == "ready" else why))
    for issue in () if state.unread else state.issues.values():
        if issue.wanted and not issue.pause and not issue.blockers and issue.number not in state.drafts and issue.needs <= am and not issue.altered and for_us(issue, whose):
            found += [(3 if URGENT in issue.labels else 4, issue.number, (name, str(issue.number)), len(issue.said)) for name in builders(issue)]
    return [(what, why) for _, _, what, why in sorted(found, key=lambda f: f[:3]) if what[0] not in idle and runs_on(setups[what[0]], am) and state.claims.blocker(job(what)) is None]


def unreviewed(state, am):
    """What was merged and not looked at yet: like `jobs`, oldest first."""
    idle = not_here()
    found = [((name, str(p.number)), (p.sha, tuple(sorted(p.results.items())))) for p in sorted(state.merged, key=lambda p: p.number) if not p.pause
             for name, setup in reviewers().items() if name not in idle and not p.result(name) and runs_on(setup, am)]
    return [(what, why) for what, why in found if state.claims.blocker(job(what)) is None]


# --- saying things on GitHub

def mark(commit, name, state, why=""):
    """Says what an agent made of a version: success, failure, pending, or error for what isn't the work's fault."""
    gh("api", f"repos/{app().repository}/statuses/{commit}", "-f", f"state={state}", "-f", f"context=potager/{name}",
       "-f", f"description={hidden(why).splitlines()[0][:140] if why else state}", who="approver")


def comment(kind, number, text, *more, check=True):
    return gh(kind, "comment", str(number), "--body", f"{hidden(text)}\n\n{OURS}", *more, check=check)


def number_in(address):
    return int(address.rstrip("/").rsplit("/", 1)[1])


def opt_in(section, labels=()):
    """Add the label at creation, without changing a project's existing label or adding it again later."""
    name = Pickup(section).required
    if not name or name.casefold() in {label.casefold() for label in labels}:
        return []
    gh("label", "create", name, check=False)  # it may already exist. Creation of the issue or pull request fails if it doesn't
    return ["--label", name]


def propose(branch, title, text):
    return number_in(gh("pr", "create", "--head", branch, "--base", base(), "--title", hidden(title), "--body", f"{hidden(text)}\n\n{OURS}",
                        *opt_in(Pull.section)).splitlines()[-1])


def reachable(login):
    """The name of somebody who can be given a question, or nothing. Not being able to find out is no reason to lose the question."""
    try:
        return login if person(login) else ""
    except Stuck:
        return ""


def assign(number, login):
    """Gives a question to a person. It is there also when GitHub can't assign it."""
    if login:
        gh("api", "-X", "POST", f"repos/{app().repository}/issues/{number}/assignees", "-f", f"assignees[]={login}", check=False)


def flag_question(item, waiting):
    """Only change our own label. The question and reply still work without label permissions."""
    if not waiting and NEEDS_HUMAN not in item.labels:
        return
    path = f"repos/{app().repository}/issues/{item.number}/labels"
    if waiting:
        gh("label", "create", NEEDS_HUMAN, "--color", "FBCA04", "--description", "Potager is waiting for a human reply", check=False)
        gh("api", "-X", "POST", path, "-f", f"labels[]={NEEDS_HUMAN}", check=False)
    else:
        gh("api", "-X", "DELETE", f"{path}/{NEEDS_HUMAN}", check=False)


def ask(title, text, labels=(), who="", update=""):
    """Files an issue. With WORK among the labels the potager does it, and remembers that it is for `who`. Without it a person is being asked: `who`, or else
    the repository's owner. An organization is nobody who can answer, so there it is assigned to nobody. `update` is the version of the potager that it asks to bring in."""
    text = re.sub(r"<!--(?=\s*potager: update)", "&lt;!--", text)  # an agent can have written it, and only `update` may ask for a version
    about = {WORK: "Filed by the potager, for the potager to do", URGENT: "Goes before everything else"}
    for name in labels:
        own = ["--force", "--description", about.get(name, "Used by the potager")] if name != BUG else []  # that one is the project's
        gh("label", "create", name, *own, check=False)
    mark = WAITING if WORK not in labels else f"<!-- potager: for {who} -->" if who else ""
    mark = f"<!-- potager: update {update} -->{mark}" if update else mark
    extra = opt_in(Item.section, labels) if WORK in labels else []
    url = gh("issue", "create", "--title", hidden(title)[:200], "--body", f"{hidden(text)}\n\n{mark}{OURS}", *(a for name in labels for a in ("--label", name)), *extra).splitlines()[-1]
    if WORK not in labels:
        assign(number_in(url), who or reachable(app().repository.split("/")[0]))
    return url


def titled(start, state="all"):
    """The issues whose title starts like this, newest first."""
    found = listed("issue", state, "id,number,title,author,state,updatedAt", "--search", f'in:title "{start}"', "--limit", "100")
    return sorted((i for i in found if i["title"].startswith(start)), key=lambda i: -i["number"])


def publish_review(pull, notes, wrong="", repaired=""):
    """Leave advice on the reviewed commit without granting approval or blocking a manual merge."""
    recommendation = "Request changes" if wrong else "Merge"
    if repaired:
        recommendation = f"Merge after checks pass on repair `{repaired[:12]}`"
    body = f"**Recommendation — {recommendation}**\n\n{notes}"
    if wrong:
        body += f"\n\n**Changes requested**\n\n{wrong}"
    gh("api", f"repos/{app().repository}/pulls/{pull.number}/reviews", "-f", "event=COMMENT", "-f", f"commit_id={pull.sha}",
       "-f", f"body={hidden(body)}\n\n{OURS}", who="approver")


def approve(pull):
    """Says yes as the approver, once for each version. The builder can't: it is who made it."""
    if app("approver") is app():
        return
    seen = json.loads(gh("api", f"repos/{app().repository}/pulls/{pull.number}/reviews?per_page=100", who="approver"))
    if any(r["commit_id"] == pull.sha and r["state"] == "APPROVED" and (r.get("user") or {}).get("login") == app("approver").name for r in seen):
        return
    gh("api", f"repos/{app().repository}/pulls/{pull.number}/reviews", "-f", "event=APPROVE", "-f", f"commit_id={pull.sha}",
       "-f", f"body=Every check passed.\n\n{OURS}", who="approver")


def merge(pull, title, text):
    """One commit on the base branch, so that one `git revert` takes out exactly this. Returns it, or why GitHub didn't want to."""
    how = "squash" if settings()["project"].get("merge") == "squash" else "merge"
    if how == "squash":  # the messages of its commits go, but what was taken out is counted by them
        undone = re.findall(r"reverts commit [0-9a-f]{40}", mirror("log", "--format=%b", f"{BASE}..{pull.sha}"))
        text = "\n\n".join([text, *(f"This {said}." for said in dict.fromkeys(undone) if said not in text)]).strip()
    done = gh("api", "-X", "PUT", f"repos/{app().repository}/pulls/{pull.number}/merge", "-f", f"sha={pull.sha}", "-f", f"merge_method={how}",
              "-f", f"commit_title={title}", "-f", f"commit_message={text}", who="approver", check=False)
    if done.returncode:
        return "", last(done.stderr or done.stdout, 600)
    return json.loads(done.stdout)["sha"], ""


# --- the machines

def this_one():
    """What the others are told that this machine does."""
    return {"is": machine().get("is", []), "for": builds_for(), "off": sorted(not_here())}


def report(running, number):
    """Says that this machine is there, and what it does. It is a ref of its own that is replaced each time, so nothing piles up."""
    mine, ref = {"id": number, **this_one(), "running": sorted(running)}, f"refs/potager-hosts/{MACHINE}"
    was = hosts().get(MACHINE)
    if was and was["id"] != number and was["old"] < AWAY:
        raise Stuck(f"another machine is called {MACHINE} too, and they would take over each other's work. Give one of them a `name` in .potager/local/machine.toml. "
                    f"(If it was this one, set up again, this passes in {AWAY // 60} minutes.)")
    if was and {k: was.get(k) for k in mine} == mine and was["old"] < AWAY / 3:
        return
    commit = mirror("commit-tree", mirror("mktree", feed=""), "-m", json.dumps(mine))
    mirror("push", "-q", "--force", "origin", f"{commit}:{ref}")
    mirror("update-ref", ref, commit)


def hosts():
    found = {}
    for line in mirror("for-each-ref", "--format=%(refname:lstrip=2)%00%(committerdate:unix)%00%(contents:subject)", "refs/potager-hosts/").splitlines():
        name, at, told = line.split("\0")
        found[name] = {**json.loads(told), "old": time.time() - int(at)}
    return found

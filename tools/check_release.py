"""Check outgoing objects, including every ancestor and annotated tag. No network."""
import argparse
import os
import re
import subprocess
import sys

ROOT = "3968452f099462e57bbe40589f075b1c1638cea6"
REPO = "yyybww/ElectroLab.git"
REMOTES = {"https://github.com/" + REPO, "git" + "@github.com:" + REPO,
           "ssh://git" + "@ssh.github.com:443/" + REPO}
DENY = re.compile(
    r"(?i)(?:^|/)(?:\.runtime|\.venv|circuits|\.ssh|__pycache__|\.idea|\.vscode|"
    r"\.env(?:\..*)?|secrets\.toml|\.DS_Store|AGENTS\.md|PROGRESS\.md|"
    r"[^/]*\.(?:bundle|zip|log|key|pem|pfx|p12|pyc|plist|sqlite|docx|xlsx|json))(?:/|$)")
PRIVATE = re.compile(
    rb"(?i)(?:[a-z]:[\\/]users[\\/]|/(?:users|home|volumes|private/var)/[^/ \n]+/|"
    rb"-----BEGIN [A-Z ]*PRIVATE KEY|(?:github_pat_|gh[pousr]_|sk-proj-|AKIA|ASIA|"
    rb"glpat-|xox[baprs]-)[a-z0-9_-]{12,}|https?://[^\s/:]+:[^\s/]+@|"
    rb"(?:password|api_key|access_token|client_secret)\s*[:=]\s*['\"][^'\"\s]{8,})")
EMAIL = re.compile(rb"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")
ENV = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data, env=ENV)


def check_text(data, oid):
    if PRIVATE.search(data):
        sys.exit("Check private paths or credentials in " + oid)
    for email in EMAIL.findall(data):
        if not (email.endswith(b"@users.noreply.github.com") or email in
                (b"contributors@electrolab.invalid", b"noreply@github.com", b"web-flow@github.com")):
            sys.exit("Review email in " + oid)


def check_png(data, oid):
    pos = 8
    while pos + 12 <= len(data):
        kind = data[pos+4:pos+8]
        if kind not in (b"IHDR", b"IDAT", b"IEND"):
            sys.exit("Unexpected PNG metadata in " + oid)
        pos += 12 + int.from_bytes(data[pos:pos+4], "big")
        if kind == b"IEND" and pos == len(data):
            return
    sys.exit("Invalid PNG in " + oid)


def inspect(tips):
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        sys.exit("Full history required")
    for tip in tips:
        if git("rev-list", "--max-parents=0", tip).decode().splitlines() != [ROOT]:
            sys.exit("Unexpected repository ancestry")
    commits = git("rev-list", *tips).decode().splitlines()
    for commit in commits:
        for entry in git("ls-tree", "-rz", commit).split(b"\0")[:-1]:
            meta, name = entry.split(b"\t", 1)
            if not meta.startswith((b"100644 blob ", b"100755 blob ")) or DENY.search(name.decode()):
                sys.exit("Review file list in " + commit)
            check_text(name, commit)
    ids = git("rev-list", "--objects", "--no-object-names", *tips)
    raw = git("cat-file", "--batch", data=ids)
    pos = 0
    while pos < len(raw):
        end = raw.index(b"\n", pos)
        oid, typ, size = raw[pos:end].decode().split()
        pos = end + 1
        data = raw[pos:pos+int(size)]
        pos += int(size) + 1
        if typ == "tree":
            continue
        if typ == "tag":
            if data.splitlines()[1] != b"type commit":
                sys.exit("Expected a commit tag")
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            check_png(data, oid)
        else:
            data.decode("utf-8")
            check_text(data, oid)
    print(f"Checked {len(commits)} commits and {len(ids.splitlines())} Git objects.")


def outgoing(remote):
    if remote not in REMOTES:
        sys.exit("Unexpected push destination")
    tips = []
    for line in sys.stdin:
        local, oid, dest, old = line.split()
        if not re.fullmatch(r"refs/(?:heads/main|tags/v\d+\.\d+\.\d+)", dest):
            sys.exit("Only main and explicit version tags may be pushed")
        if local != dest or not oid.strip("0"):
            sys.exit("Use matching local and remote refs without deletion")
        if old.strip("0"):
            if dest.startswith("refs/tags/"):
                sys.exit("Do not replace a published tag")
            git("merge-base", "--is-ancestor", old, oid)
        tips.append(oid)
    return tips


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pre-push")
    args = parser.parse_args()
    refs = outgoing(args.pre_push) if args.pre_push else ["HEAD", *git("tag").decode().splitlines()]
    if refs:
        inspect(refs)

#!/usr/bin/env python3
"""Install the reviewed third-party skills listed in third-party/manifest.json.

Nothing from those projects is stored in this repository. Each skill is fetched from its own repository at one exact
commit, copied with the small documented edits (exclude / replace), and its content hash is compared with the hash that was
recorded when a person reviewed it. A mismatch aborts before anything is written to the destination.

    python third-party/install.py list
    python third-party/install.py install [--dest DIR] [--only NAME ...] [--force]
    python third-party/install.py verify  [--dest DIR]          (offline: checks what is installed against the manifest)
    python third-party/install.py hash DIR                        (prints the content hash of a directory)

Standard library only. The only network use is `git fetch` of the pinned commits, and only in `install`.
Environment: KW_GIT (git executable), KW_THIRD_PARTY_BASE (URL or folder prefix instead of https://github.com/, used by tests).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "manifest.json"
NAME_RX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SHA_RX = re.compile(r"^[0-9a-f]{40}$")
IGNORED_DIRS = {"__pycache__", ".git"}
IGNORED_SUFFIXES = {".pyc"}


class InstallError(Exception):
    pass


def default_dest() -> Path:
    return Path(os.environ.get("CLAUDE_SKILLS_DIR") or Path.home() / ".claude" / "skills")


def load_manifest(path: Path = MANIFEST) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_manifest(data)
    return data


def validate_manifest(data: dict) -> None:
    if data.get("schema") != 1:
        raise InstallError("unsupported manifest schema")
    sources = {}
    for s in data["sources"]:
        if not SHA_RX.match(s["commit"]):
            raise InstallError(f"source {s['id']}: commit must be a full 40-character SHA")
        if not re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", s["repo"]):
            raise InstallError(f"source {s['id']}: bad repo name")
        sources[s["id"]] = s
    seen = set()
    for k in data["skills"]:
        if not NAME_RX.match(k["name"]) or k["name"] in seen:
            raise InstallError(f"bad or duplicate skill name: {k['name']}")
        seen.add(k["name"])
        if k["source"] not in sources:
            raise InstallError(f"{k['name']}: unknown source {k['source']}")
        raw = k["path"]
        parts = re.split(r"[\\/]", raw)
        if raw.startswith(("/", "\\")) or ":" in raw or ".." in parts or not raw.strip():
            raise InstallError(f"{k['name']}: path must stay inside the repository")
        if not re.match(r"^[0-9a-f]{64}$", k["sha256"]):
            raise InstallError(f"{k['name']}: sha256 must be 64 hex characters")


def _file_digest(path: Path) -> str:
    raw = path.read_bytes()
    if b"\0" not in raw[:8192]:  # text: ignore CRLF vs LF so Windows and Linux agree
        raw = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def tree_hash(root: Path) -> str:
    """Hash of file paths and contents (line endings normalised), ignoring caches. Symlinks are refused."""
    rows = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if set(rel.parts) & IGNORED_DIRS or p.suffix in IGNORED_SUFFIXES:
            continue
        if p.is_symlink():
            raise InstallError(f"refusing symlink: {rel}")
        if p.is_file():
            rows.append(f"{rel.as_posix()}\0{_file_digest(p)}\n")
    return hashlib.sha256("".join(rows).encode("utf-8")).hexdigest()


def _git() -> str:
    return os.environ.get("KW_GIT") or shutil.which("git") or ""


def _run(args: list[str], cwd: Path) -> None:
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise InstallError(f"{' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[:300]}")


def fetch_source(source: dict, into: Path) -> Path:
    git = _git()
    if not git:
        raise InstallError("git not found: put it on PATH or set KW_GIT")
    base = os.environ.get("KW_THIRD_PARTY_BASE", "https://github.com/")
    url = base + source["repo"] + (".git" if base.startswith("http") else "")
    work = into / source["id"]
    work.mkdir(parents=True)
    _run([git, "init", "-q"], work)
    _run([git, "-c", "core.autocrlf=false", "fetch", "-q", "--depth", "1", url, source["commit"]], work)
    _run([git, "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD"], work)
    return work


def _excluded(rel: Path, patterns: list[str]) -> bool:
    posix = rel.as_posix()
    return any(posix == p or posix.startswith(p.rstrip("/") + "/") for p in patterns)


def stage_skill(skill: dict, work: Path, out: Path) -> Path:
    src = work / skill["path"]
    if not src.is_dir():
        raise InstallError(f"{skill['name']}: {skill['path']} not found at the pinned commit")
    dst = out / skill["name"]
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if p.is_symlink():
            raise InstallError(f"{skill['name']}: refusing symlink {rel}")
        if _excluded(rel, skill.get("exclude", [])) or set(rel.parts) & IGNORED_DIRS:
            continue
        target = dst / rel
        if p.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            data = p.read_bytes()
            if p.suffix == ".md" and skill.get("replace"):
                text = data.decode("utf-8")
                for old, new in skill["replace"]:
                    text = text.replace(old, new)
                data = text.encode("utf-8")
            target.write_bytes(data)
    return dst


def cmd_list(data: dict, _a) -> int:
    src = {s["id"]: s for s in data["sources"]}
    for k in data["skills"]:
        s = src[k["source"]]
        print(f"{k['name']:28} {s['license']:11} {s['repo']}@{s['commit'][:9]}")
    return 0


def cmd_install(data: dict, a) -> int:
    dest = Path(a.dest) if a.dest else default_dest()
    wanted = [k for k in data["skills"] if not a.only or k["name"] in a.only]
    unknown = set(a.only or []) - {k["name"] for k in data["skills"]}
    if unknown:
        raise InstallError("unknown skill(s): " + ", ".join(sorted(unknown)))
    todo = [k for k in wanted if a.force or not (dest / k["name"]).exists()]
    for k in wanted:
        if k not in todo:
            print(f"skip   {k['name']} (already in {dest}; use --force to replace)")
    if not todo:
        return 0
    src_by_id = {s["id"]: s for s in data["sources"]}
    with tempfile.TemporaryDirectory(prefix="kw-third-party-") as tmp:
        tmp_p = Path(tmp)
        fetched: dict[str, Path] = {}
        staged: list[tuple[dict, Path]] = []
        for k in todo:
            if k["source"] not in fetched:
                fetched[k["source"]] = fetch_source(src_by_id[k["source"]], tmp_p / "src")
            out = tmp_p / "stage"
            out.mkdir(exist_ok=True)
            d = stage_skill(k, fetched[k["source"]], out)
            got = tree_hash(d)
            if got != k["sha256"]:
                raise InstallError(f"{k['name']}: content differs from the reviewed version (got {got[:12]}, expected {k['sha256'][:12]}). Nothing was installed.")
            staged.append((k, d))
        dest.mkdir(parents=True, exist_ok=True)
        for k, d in staged:
            target = dest / k["name"]
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(d, target)
            print(f"ok     {k['name']} -> {target}")
    return 0


def cmd_verify(data: dict, a) -> int:
    dest = Path(a.dest) if a.dest else default_dest()
    bad = 0
    for k in data["skills"]:
        d = dest / k["name"]
        if not d.is_dir():
            print(f"MISSING {k['name']}")
            bad += 1
        elif tree_hash(d) != k["sha256"]:
            print(f"DIFFERS {k['name']} (edited, or a different version than the reviewed one)")
            bad += 1
        else:
            print(f"ok      {k['name']}")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    i = sub.add_parser("install")
    i.add_argument("--dest")
    i.add_argument("--only", nargs="+")
    i.add_argument("--force", action="store_true")
    v = sub.add_parser("verify")
    v.add_argument("--dest")
    h = sub.add_parser("hash")
    h.add_argument("dir")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "hash":
            print(tree_hash(Path(a.dir)))
            return 0
        data = load_manifest(MANIFEST)
        return {"list": cmd_list, "install": cmd_install, "verify": cmd_verify}[a.cmd](data, a)
    except InstallError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

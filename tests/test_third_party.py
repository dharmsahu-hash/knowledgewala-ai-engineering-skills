"""third-party/install.py: manifest rules and a hermetic install test (a local git repository stands in for GitHub)."""
import importlib.util
import json
import os
import shutil
import subprocess

import pytest


@pytest.fixture()
def inst(repo_root):
    spec = importlib.util.spec_from_file_location("kw_third_party_install", repo_root / "third-party" / "install.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git():
    return os.environ.get("KW_GIT") or shutil.which("git")


needs_git = pytest.mark.skipif(not _git(), reason="git not available")


def test_real_manifest_is_valid_and_pinned(inst, repo_root):
    data = inst.load_manifest(repo_root / "third-party" / "manifest.json")
    assert len(data["skills"]) == 17
    for s in data["sources"]:
        assert s["license"] in {"MIT", "Apache-2.0"}, s["id"]
    # AccessLint skills must never run an unpinned npx package
    pins = [k for k in data["skills"] if k["source"] == "accesslint"]
    assert len(pins) == 6
    for k in pins:
        assert any(new.startswith("@accesslint/") and "@latest" not in new for _, new in k["replace"]), k["name"]


def test_manifest_rejects_unsafe_entries(inst):
    base = {"schema": 1, "sources": [{"id": "s", "repo": "a/b", "commit": "a" * 40, "license": "MIT"}],
            "skills": [{"name": "x", "source": "s", "path": "skills/x", "sha256": "b" * 64}]}
    inst.validate_manifest(base)
    for change in ({"path": "../etc"}, {"path": "/abs"}, {"name": "Bad_Name"}, {"sha256": "zz"}, {"source": "nope"}):
        bad = json.loads(json.dumps(base))
        bad["skills"][0].update(change)
        with pytest.raises(inst.InstallError):
            inst.validate_manifest(bad)
    bad = json.loads(json.dumps(base))
    bad["sources"][0]["commit"] = "main"
    with pytest.raises(inst.InstallError):
        inst.validate_manifest(bad)


def test_tree_hash_ignores_line_endings_and_caches(inst, tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        (d / "__pycache__").mkdir(parents=True)
    (a / "f.md").write_bytes(b"one\ntwo\n")
    (b / "f.md").write_bytes(b"one\r\ntwo\r\n")
    (b / "__pycache__" / "x.pyc").write_bytes(b"junk")
    assert inst.tree_hash(a) == inst.tree_hash(b)
    (b / "f.md").write_bytes(b"one\r\nTWO\r\n")
    assert inst.tree_hash(a) != inst.tree_hash(b)


@needs_git
def test_install_verify_and_refusals_with_a_local_repo(inst, tmp_path, monkeypatch, capsys):
    git = _git()
    monkeypatch.setenv("KW_GIT", git)
    origin = tmp_path / "base" / "acme" / "skills"
    (origin / "skills" / "demo" / "scripts" / "tests").mkdir(parents=True)
    (origin / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\n---\nrun npx tool@latest\n", encoding="utf-8")
    (origin / "skills" / "demo" / "scripts" / "run.py").write_text("print('hi')\n", encoding="utf-8")
    (origin / "skills" / "demo" / "scripts" / "tests" / "t.py").write_text("x\n", encoding="utf-8")
    run = lambda *a: subprocess.run([git, *a], cwd=origin, check=True, capture_output=True, text=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "t@example.invalid")
    run("config", "user.name", "t")
    run("add", "-A")
    run("commit", "-q", "-m", "x")
    run("config", "uploadpack.allowAnySHA1InWant", "true")
    sha = run("rev-parse", "HEAD").stdout.strip()
    monkeypatch.setenv("KW_THIRD_PARTY_BASE", str(tmp_path / "base") + os.sep)

    # build the expected result the same way the installer will, then record its hash
    expected = tmp_path / "expected" / "demo"
    (expected / "scripts").mkdir(parents=True)
    (expected / "SKILL.md").write_text("---\nname: demo\n---\nrun npx tool@1.2.3\n", encoding="utf-8")
    (expected / "scripts" / "run.py").write_text("print('hi')\n", encoding="utf-8")
    skill = {"name": "demo", "source": "acme", "path": "skills/demo", "exclude": ["scripts/tests"],
             "replace": [["tool@latest", "tool@1.2.3"]], "sha256": inst.tree_hash(expected)}
    manifest = {"schema": 1, "sources": [{"id": "acme", "repo": "acme/skills", "commit": sha, "license": "MIT"}], "skills": [skill]}
    mpath = tmp_path / "manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(inst, "MANIFEST", mpath)
    dest = tmp_path / "dest"

    assert inst.main(["install", "--dest", str(dest)]) == 0
    assert (dest / "demo" / "SKILL.md").read_text(encoding="utf-8").endswith("tool@1.2.3\n")
    assert not (dest / "demo" / "scripts" / "tests").exists()
    assert inst.main(["verify", "--dest", str(dest)]) == 0

    # an existing skill is left alone without --force
    (dest / "demo" / "SKILL.md").write_text("edited\n", encoding="utf-8")
    assert inst.main(["install", "--dest", str(dest)]) == 0
    assert (dest / "demo" / "SKILL.md").read_text(encoding="utf-8") == "edited\n"
    assert inst.main(["verify", "--dest", str(dest)]) == 1
    assert inst.main(["install", "--dest", str(dest), "--force"]) == 0
    assert inst.main(["verify", "--dest", str(dest)]) == 0

    # a hash that does not match aborts before anything is written
    skill["sha256"] = "0" * 64
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    empty = tmp_path / "empty"
    assert inst.main(["install", "--dest", str(empty)]) == 1
    assert not empty.exists() or not any(empty.iterdir())
    assert "differs from the reviewed version" in capsys.readouterr().err

import json
from datetime import datetime

import pytest

from mini_vcs import repository as module
from mini_vcs.repository import Repository, file_manifest
from mini_vcs.storage import VCSError, canonical, digest


def install_manifest(repository, value):
    raw = canonical(value)
    commit_id = digest(raw)
    (repository.metadata / "commits" / commit_id).write_bytes(raw)
    (repository.metadata / "HEAD").write_text(commit_id + "\n")
    return commit_id


def test_empty_init_and_initial_commit(repository):
    assert repository.history() == []
    assert repository.status() == {"added": [], "modified": [], "deleted": []}
    commit_id = repository.commit(" Empty initial snapshot ")
    value = repository.show(commit_id)
    assert value["files"] == {}
    assert value["message"] == "Empty initial snapshot"
    assert value["parent"] is None
    assert value["timestamp"] == "2026-12-01T12:00:00.000000Z"


def test_snapshot_status_history_and_working_file_preservation(repository, root):
    (root / "notes.txt").write_text("first\n")
    (root / "remove.txt").write_bytes(b"remove")
    before = {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
    assert repository.status()["added"] == ["notes.txt", "remove.txt"]
    first = repository.commit("First")
    assert before == {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
    assert not any(repository.status().values())
    (root / "notes.txt").write_text("second\n")
    (root / "remove.txt").unlink()
    (root / "added.bin").write_bytes(b"\x00\xff")
    assert repository.status() == {
        "added": ["added.bin"],
        "modified": ["notes.txt"],
        "deleted": ["remove.txt"],
    }
    second = repository.commit("Second")
    assert [x["id"] for x in repository.history()] == [second, first]
    assert repository.show(second)["parent"] == first
    assert repository.show(first)["files"]["notes.txt"]["sha256"] == digest(b"first\n")
    assert (root / "notes.txt").read_text() == "second\n"
    assert not (root / "remove.txt").exists()
    assert (root / "added.bin").read_bytes() == b"\x00\xff"


def test_deduplicates_content_and_reuses_unchanged_objects(repository, root):
    (root / "a").write_bytes(b"same")
    (root / "b").write_bytes(b"same")
    repository.commit("Two paths one object")
    objects = repository.metadata / "objects"
    assert [p.name for p in objects.iterdir()] == [digest(b"same")]
    (root / "c").write_bytes(b"new")
    repository.commit("Reuse old content")
    assert sorted(p.name for p in objects.iterdir()) == sorted(
        [digest(b"same"), digest(b"new")]
    )


def test_canonical_manifest_is_deterministic(repository, tmp_path, root):
    (root / "z").write_text("last")
    (root / "a").write_text("first")
    other = tmp_path / "other"
    other.mkdir()
    (other / "a").write_text("first")
    (other / "z").write_text("last")
    second = Repository(other, clock=repository.clock)
    second.init()
    assert repository.commit("Same inputs") == second.commit("Same inputs")
    assert canonical({"b": 2, "a": 1}) == b'{"a":1,"b":2}\n'


def test_no_change_commit_preserves_head(repository):
    repository.commit("Empty")
    head = (repository.metadata / "HEAD").read_bytes()
    with pytest.raises(VCSError, match="No changes"):
        repository.commit("No change")
    assert (repository.metadata / "HEAD").read_bytes() == head


def test_init_existing_metadata_never_overwrites(repository):
    before = (repository.metadata / "format").read_bytes()
    with pytest.raises(VCSError, match="already exists"):
        repository.init()
    assert (repository.metadata / "format").read_bytes() == before


@pytest.mark.parametrize("message", ["", "  ", "\n", "a" * 501, "escape\x1b", None, 1])
def test_invalid_messages(repository, message):
    with pytest.raises(VCSError, match="message"):
        repository.commit(message)
    assert (repository.metadata / "HEAD").read_bytes() == b""


def test_naive_clock_rejected(repository):
    repository.clock = lambda: datetime(2026, 1, 1)
    with pytest.raises(VCSError, match="UTC"):
        repository.commit("test")


@pytest.mark.parametrize(
    "head", [b"garbage\n", b"a" * 64, b"\xff", b"A" * 64 + b"\n", b"x" * 70]
)
def test_corrupt_head(repository, head):
    (repository.metadata / "HEAD").write_bytes(head)
    with pytest.raises(VCSError):
        repository.history()


def test_unrecognized_format(repository):
    (repository.metadata / "format").write_bytes(b"not mini-vcs\n")
    with pytest.raises(VCSError, match="Unrecognized"):
        repository.status()


def test_missing_commit(repository):
    (repository.metadata / "HEAD").write_text("a" * 64 + "\n")
    with pytest.raises(FileNotFoundError):
        repository.history()


def test_commit_hash_mismatch(repository):
    commit_id = repository.commit("Initial")
    (repository.metadata / "commits" / commit_id).write_bytes(b"{}\n")
    with pytest.raises(VCSError, match="hash mismatch"):
        repository.show(commit_id)


@pytest.mark.parametrize("replacement", [None, b"corrupt", b"longer content"])
def test_missing_or_corrupt_objects(repository, root, replacement):
    (root / "file").write_bytes(b"valid")
    repository.commit("Initial")
    path = repository.metadata / "objects" / digest(b"valid")
    if replacement is None:
        path.unlink()
    else:
        path.write_bytes(replacement)
    with pytest.raises((VCSError, FileNotFoundError)):
        repository.status()


@pytest.mark.parametrize(
    "patch",
    [
        {"version": True},
        {"version": 2},
        {"extra": 1},
        {"parent": "../bad"},
        {"timestamp": "2026-02-30T12:00:00.000000Z"},
        {"timestamp": "2026-12-01"},
        {"message": " padded "},
        {"files": []},
        {"files": {"../escape": {}}},
        {"files": {"file": {"sha256": "z" * 64, "size": 0}}},
        {"files": {"file": {"sha256": "a" * 64, "size": True}}},
        {"files": {"file": {"sha256": "a" * 64, "size": -1}}},
        {"files": {"file": {"sha256": "a" * 64}}},
    ],
)
def test_invalid_manifest_contract(repository, patch):
    first = repository.commit("Initial")
    value = json.loads((repository.metadata / "commits" / first).read_text())
    value.update(patch)
    install_manifest(repository, value)
    with pytest.raises(VCSError):
        repository.history()


def test_history_cycle_detected_even_under_injected_loader(repository, monkeypatch):
    commit_id = repository.commit("Initial")
    value = repository.show(commit_id)
    value["parent"] = commit_id
    monkeypatch.setattr(repository, "_read_commit", lambda *_: value)
    with pytest.raises(VCSError, match="Cyclic"):
        repository.history()


def test_history_bound(repository, root, monkeypatch):
    repository.commit("One")
    (root / "new").write_text("content")
    repository.commit("Two")
    monkeypatch.setattr(module, "MAX_HISTORY", 1)
    with pytest.raises(VCSError, match="commit-count"):
        repository.history()


def test_history_capacity_prevents_unreadable_new_commit(repository, root, monkeypatch):
    first = repository.commit("One")
    (root / "new").write_text("content")
    monkeypatch.setattr(module, "MAX_HISTORY", 1)
    with pytest.raises(VCSError, match="commit-count"):
        repository.commit("Cannot create second")
    assert repository.history()[0]["id"] == first


def test_file_directory_conflict_rejected(repository, root):
    (root / "a").write_text("content")
    first = repository.commit("One")
    value = json.loads((repository.metadata / "commits" / first).read_text())
    value["files"]["a/child"] = value["files"]["a"]
    install_manifest(repository, value)
    with pytest.raises(VCSError, match="Conflicting"):
        repository.history()


def test_corrupt_manifest_cannot_track_the_root_directory(repository, root):
    (root / "a").write_text("preserved content")
    first = repository.commit("Valid snapshot")
    value = json.loads((repository.metadata / "commits" / first).read_text())
    value["files"] = {".": value["files"]["a"]}
    install_manifest(repository, value)
    with pytest.raises(VCSError, match="Unsafe or excluded path"):
        repository.history()
    assert (root / "a").read_text() == "preserved content"


def test_failed_head_write_preserves_previous_snapshot(repository, root, monkeypatch):
    first = repository.commit("One")
    (root / "new").write_text("content")

    def fail(*args):
        raise OSError("synthetic disk error")

    monkeypatch.setattr(module, "replace_head", fail)
    with pytest.raises(OSError):
        repository.commit("Two")
    assert repository.history()[0]["id"] == first
    assert (root / "new").read_text() == "content"
    assert repository.status()["added"] == ["new"]


def test_failed_object_storage_preserves_head(repository, root, monkeypatch):
    first = repository.commit("One")
    (root / "new").write_text("content")

    def fail(*args):
        raise OSError("synthetic disk error")

    monkeypatch.setattr(module, "publish_immutable", fail)
    with pytest.raises(OSError):
        repository.commit("Two")
    assert repository.history()[0]["id"] == first


def test_file_manifest_hashes_empty_and_binary():
    result = file_manifest({"a": b"", "b": b"\x00\xff"})
    assert result["a"] == {"sha256": digest(b""), "size": 0}
    assert result["b"]["size"] == 2

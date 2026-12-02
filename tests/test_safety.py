import os
from dataclasses import replace
from pathlib import Path

import pytest

from mini_vcs.repository import Repository
from mini_vcs.storage import (
    VCSError,
    parse_canonical,
    publish_immutable,
    read_regular,
    replace_head,
    scratch_root,
)
from mini_vcs.worktree import Limits, snapshot, valid_name


@pytest.mark.parametrize("path", [Path("/"), Path.home()])
def test_forbidden_roots(path):
    with pytest.raises(VCSError):
        scratch_root(path)


def test_missing_root(root):
    with pytest.raises(FileNotFoundError):
        scratch_root(root / "missing")


def test_parent_traversal_rejected(root):
    with pytest.raises(VCSError, match="traversal"):
        scratch_root(root / ".." / "scratch")


def test_symlink_root_and_parent_rejected(root, tmp_path):
    link = tmp_path / "alias"
    link.symlink_to(root, target_is_directory=True)
    (root / "child").mkdir()
    for path in [link, link / "child"]:
        with pytest.raises(VCSError, match="directory"):
            scratch_root(path)


@pytest.mark.parametrize("nested", [False, True])
def test_git_roots_refused_without_modifying_git(root, nested):
    target = root / "nested" if nested else root
    target.mkdir(exist_ok=True)
    (target / ".git").mkdir()
    (target / ".git" / "sentinel").write_text("preserve")
    with pytest.raises(VCSError, match="Git"):
        Repository(root).init()
    assert (target / ".git" / "sentinel").read_text() == "preserve"
    assert not (root / ".mini-vcs").exists()


def test_git_file_and_broken_symlink_refused(root):
    path = root / ".git"
    path.write_text("gitdir: elsewhere")
    with pytest.raises(VCSError, match="Git"):
        Repository(root)
    path.unlink()
    path.symlink_to(root / "missing")
    with pytest.raises(VCSError, match="Git"):
        Repository(root)


def test_ancestor_git_does_not_block_explicit_scratch(root, tmp_path):
    (tmp_path / ".git").mkdir()
    repo = Repository(root)
    repo.init()
    assert repo.history() == []


def test_skip_hidden_generated_links_and_special_files(root):
    (root / "visible").write_text("tracked")
    (root / ".hidden").write_text("untracked")
    (root / "build").mkdir()
    (root / "build" / "generated").write_text("skip")
    (root / "node_modules").mkdir()
    (root / "link").symlink_to(root / "visible")
    (root / "dirlink").symlink_to(root / "build", target_is_directory=True)
    (root / "one").write_text("hardlinked")
    os.link(root / "one", root / "two")
    os.mkfifo(root / "fifo")
    assert snapshot(root) == {"visible": b"tracked"}


@pytest.mark.parametrize(
    "name",
    [
        "../x",
        ".",
        "/x",
        ".hidden",
        "a/../x",
        "a//b",
        "a\\b",
        "a\nx",
        "node_modules/x",
        "a/.b",
        "",
        "a" * 251,
        None,
    ],
)
def test_invalid_snapshot_paths(name):
    with pytest.raises(VCSError):
        valid_name(name)


def test_unicode_names_and_contents(root):
    (root / "naïve.txt").write_text("Nairobi ☀")
    assert snapshot(root) == {"naïve.txt": "Nairobi ☀".encode()}


@pytest.mark.parametrize(
    "field,value,match",
    [
        ("max_files", 1, "file-count"),
        ("max_file_bytes", 3, "size limit"),
        ("max_total_bytes", 7, "aggregate"),
        ("max_entries", 1, "directory-entry"),
    ],
)
def test_snapshot_limits(root, field, value, match):
    (root / "a").write_bytes(b"four")
    (root / "b").write_bytes(b"four")
    with pytest.raises(VCSError, match=match):
        snapshot(root, replace(Limits(), **{field: value}))


def test_depth_bound(root):
    (root / "a" / "b").mkdir(parents=True)
    with pytest.raises(VCSError, match="depth"):
        snapshot(root, replace(Limits(), max_depth=1))


def test_exact_size_boundary(root):
    (root / "a").write_bytes(b"four")
    assert snapshot(
        root, replace(Limits(), max_total_bytes=4, max_file_bytes=4, max_files=1)
    ) == {"a": b"four"}


@pytest.mark.parametrize(
    "raw",
    [b"{}", b"[]\n", b'{"a":1,"a":1}\n', b'{"a":NaN}\n', b"\xff", b"{malformed}\n"],
)
def test_canonical_json_rejects_corruption(raw):
    with pytest.raises(VCSError):
        parse_canonical(raw)


def test_metadata_symlink_or_hardlink_refused(repository, root):
    head = repository.metadata / "HEAD"
    head.unlink()
    target = root / "untouched"
    target.write_text("sentinel")
    head.symlink_to(target)
    with pytest.raises(VCSError, match="Unsafe"):
        repository.status()
    assert target.read_text() == "sentinel"
    head.unlink()
    os.link(target, head)
    with pytest.raises(VCSError, match="Unsafe"):
        repository.status()


def test_metadata_directory_symlink_refused(repository, root):
    objects = repository.metadata / "objects"
    objects.rmdir()
    target = root / "other"
    target.mkdir()
    objects.symlink_to(target, target_is_directory=True)
    with pytest.raises(VCSError, match="directory"):
        repository.history()


def test_immutable_publication_does_not_clobber(root):
    path = root / "object"
    publish_immutable(path, b"same")
    publish_immutable(path, b"same")
    with pytest.raises(VCSError, match="differs"):
        publish_immutable(path, b"evil")
    assert path.read_bytes() == b"same"
    assert path.stat().st_nlink == 1


def test_failed_immutable_publication_cleans_only_own_temp(root, monkeypatch):
    sentinel = root / ".write-existing"
    sentinel.write_bytes(b"unrelated")

    def fail(*args):
        raise OSError("synthetic unsupported link")

    monkeypatch.setattr(os, "link", fail)
    with pytest.raises(OSError):
        publish_immutable(root / "object", b"content")
    assert list(root.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b"unrelated"


def test_failed_head_replace_preserves_old_head(root, monkeypatch):
    path = root / "HEAD"
    path.write_bytes(b"old")

    def fail(*args):
        raise OSError("synthetic replace failure")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError):
        replace_head(path, b"old", b"new")
    assert path.read_bytes() == b"old"
    assert list(root.iterdir()) == [path]


def test_head_expected_state_prevents_overwrite(root):
    path = root / "HEAD"
    path.write_bytes(b"newer")
    with pytest.raises(VCSError, match="HEAD changed"):
        replace_head(path, b"old", b"replacement")
    assert path.read_bytes() == b"newer"


def test_bounded_regular_read(root):
    path = root / "large"
    path.write_bytes(b"12345")
    with pytest.raises(VCSError, match="size limit"):
        read_regular(path, 4)

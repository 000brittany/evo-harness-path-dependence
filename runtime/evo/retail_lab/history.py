"""Append-only evidence. Ordered input roles support n-ary events without a network ontology."""

import hashlib
import json
import sqlite3
import time
import uuid
import zlib
from pathlib import Path


def encode(v):
    return json.dumps(
        v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(v):
    return hashlib.sha256(encode(v)).hexdigest()


class History:
    def __init__(self, path, new=False, phase="engineering"):
        if phase not in ("engineering", "discovery", "causal-probe", "calibration"):
            raise ValueError("unknown phase")
        path = Path(path)
        if new:
            path.mkdir(parents=True, exist_ok=False)
        self.path = path
        self.db = sqlite3.connect(path / "history.sqlite", check_same_thread=False)
        if new:
            self.db.executescript(
                "CREATE TABLE blobs(id TEXT PRIMARY KEY, data BLOB); CREATE TABLE events(seq INTEGER PRIMARY KEY,id TEXT UNIQUE,body TEXT);"
            )
            self.add("root", run=str(uuid.uuid4()), phase=phase)
        self.phase = next(self.events())[1]["data"]["phase"]
        self.run = next(self.events())[1]["data"]["run"]

    def put(self, v):
        raw = encode(v)
        key = hashlib.sha256(raw).hexdigest()
        if not self.db.execute("SELECT 1 FROM blobs WHERE id=?", (key,)).fetchone():
            self.db.execute("INSERT INTO blobs VALUES (?,?)", (key, zlib.compress(raw, 3)))
        return key

    def get(self, key):
        raw = zlib.decompress(
            self.db.execute("SELECT data FROM blobs WHERE id=?", (key,)).fetchone()[0]
        )
        if hashlib.sha256(raw).hexdigest() != key:
            raise ValueError("object checksum")
        return json.loads(raw)

    def add(self, kind, inputs=None, **data):
        with self.db:
            previous = self.db.execute(
                "SELECT seq,id FROM events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            seq, parent = (previous[0] + 1, previous[1]) if previous else (0, None)
            event = dict(
                seq=seq,
                previous=parent,
                time_ns=time.time_ns(),
                kind=kind,
                inputs=inputs or {},
                data=data,
            )
            key = digest(event)
            self.db.execute(
                "INSERT INTO events VALUES (?,?,?)",
                (seq, key, json.dumps(event, ensure_ascii=False)),
            )
        return key

    def events(self, kind=None):
        parent = None
        for seq, key, body in self.db.execute("SELECT * FROM events ORDER BY seq"):
            event = json.loads(body)
            if event["previous"] != parent or event["seq"] != seq or digest(event) != key:
                raise ValueError("event chain")
            parent = key
            if kind is None or event["kind"] == kind:
                yield key, event

    def library(self):
        return {
            p.relative_to(self.path).as_posix(): p.read_text()
            for p in sorted((self.path / "skills").rglob("*.md"))
        }

    def verify_completed(self):
        completed = {
            key
            for key, e in self.events("checkpoint")
            if e["data"]["stage"] == "after" and "private_order_version" in e["data"]["manifest"]
        }
        sealed = {p.stem for p in self.path.glob("*.seal") if p.read_text() == p.stem + "\n"}
        if completed != sealed or len(sealed) != len(list(self.path.glob("*.seal"))):
            raise ValueError("journal checkpoint seal mismatch")
        existing = {row[0] for row in self.db.execute("SELECT id FROM blobs")}
        for _, event in self.events("checkpoint"):
            if not existing.issuperset(event["data"].get("objects", ())):
                raise ValueError("missing checkpoint object")
        for key in existing:
            self.get(key)

    def fork(self, boundary, target, edits=None, empty=False, versions=None, remove=(), phase=None):
        self.verify_completed()
        record = dict(self.events("checkpoint"))[boundary]
        phase = phase or (
            "causal-probe"
            if self.phase == "discovery" and (edits or empty or versions or remove)
            else self.phase
        )
        if phase == "discovery" and (
            self.phase != "discovery" or edits or empty or versions or remove
        ):
            raise ValueError("inadmissible discovery ancestry")
        if phase == "causal-probe" and self.phase not in ("discovery", "causal-probe"):
            raise ValueError("inadmissible probe ancestry")
        child = History(target, new=True, phase=phase)
        files = self.get(record["data"]["files"]).copy()
        if empty:
            files = {}
        for path, version in (versions or {}).items():
            entry = dict(self.events("artifact"))[version]["data"]
            if entry["path"] != path or entry["after"] is None:
                raise ValueError("invalid historical version")
            files[path] = entry["after"]
        for path in remove:
            del files[path]
        for name, (old, new) in (edits or {}).items():
            if not old or files[name].count(old) != 1:
                raise ValueError("nonunique clause")
            files[name] = files[name].replace(old, new, 1)
        for name, content in files.items():
            path = child.path / name
            path.resolve().relative_to((child.path / "skills").resolve())
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        if (empty or edits or versions or remove) and "skills/SKILL_TREE.md" in self.get(
            record["data"]["files"]
        ):
            from .native import evo

            (child.path / "skills").mkdir(exist_ok=True)
            evo.update_skill_tree(child.path)
        child.add(
            "fork",
            {"parent_checkpoint": boundary},
            next_stage=(
                int(record["data"]["batch"].split("-")[-1]) - (record["data"]["stage"] == "before")
            )
            if self.phase == "discovery"
            else 0,
            configuration=record["data"]["manifest"].get("configuration"),
            parent_phase=self.phase,
            extension_anchor=record["data"]["manifest"].get("extension_anchor"),
            intervention_origin="researcher-authored" if edits else None,
            parent_stage=record["data"]["stage"],
            parent_batch=record["data"]["batch"],
            parent_arm=record["data"]["manifest"]["arm"],
            parent_models=record["data"]["manifest"]["models"],
            parent_root=self.run,
            targets=edits or {},
            empty=empty,
            removed=list(remove),
            substitutions=versions or {},
            inherited_versions={**record["data"]["versions"], **(versions or {})},
            materialized=child.put(child.library()),
        )
        return child


def restore_state(history, reference):
    state = history.get(reference)
    data = history.get(state["base"])
    for table, rows in state["delta"].items():
        for key, value in rows.items():
            if value is None:
                del data[table][key]
            else:
                data[table][key] = value
    return data

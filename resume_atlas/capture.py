"""Read a fixed capture format as data. Never traverse cache/work directories."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import stat
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 100_000
MAX_ENTRIES = 1024
KINDS = {"session", "process", "script", "input", "container", "environment", "hash-entry"}
STATUSES = {"NEW", "SUBMITTED", "RUNNING", "COMPLETED", "FAILED", "ABORTED",
            "CACHED", "STORED", "PENDING", "UNKNOWN"}
EXECUTED = {"COMPLETED", "FAILED"}
HEX = re.compile(r"[0-9a-fA-F]{32}\Z")
SHORT = re.compile(r"(?:[0-9a-fA-F]{2}/[0-9a-fA-F]{6,30}|[0-9a-fA-F]{32})\Z")
# Keep logger prefixes unrestricted; brackets within tags are resolved below.
HEADER = re.compile(r"^(?P<header>(?:[^\r\n]*?\s- )?\[(?P<name>[^\r\n]+?)\]) cache hash: "
                    r"(?P<base>[0-9a-fA-F]{32}); mode: (?P<mode>[\w-]+); entries:[ \t]*", re.M)
UNITS = {"d":86400000, "h":3600000, "m":60000, "s":1000, "ms":1}


class CaptureError(ValueError):
    """Input or delivery problem; safe diagnostic without payload values."""


def contents(root, name, *, optional=False):
    p = root / name
    try:
        info = p.lstat()
    except FileNotFoundError:
        if optional:
            return None
        raise CaptureError(f"Missing required {name}.") from None
    if (not stat.S_ISREG(info.st_mode) or p.is_symlink()
            or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise CaptureError(f"{name} must be a regular, non-linked file.")
    with p.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise CaptureError(f"{name} must be regular.")
        raw = fh.read(MAX_BYTES+1)
    if len(raw) > MAX_BYTES:
        raise CaptureError(f"{name} exceeds the 64 MiB cap.")
    try:
        result = raw.decode("utf-8-sig")
    except UnicodeError:
        raise CaptureError(f"{name} must be UTF-8.") from None
    if "\0" in result:
        raise CaptureError(f"{name} contains a NUL byte.")
    return result


def table(root, name, required, *, optional=False):
    raw = contents(root, name, optional=optional)
    if raw is None:
        return []
    reader = csv.DictReader(io.StringIO(raw, newline=""), delimiter="\t", strict=True)
    try:
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers) or not set(required) <= set(headers) or "" in headers:
            raise CaptureError(f"{name}: headers must be unique and include " + ", ".join(required) + ".")
        records = []
        for i, values in enumerate(reader, 1):
            if i > MAX_ROWS:
                raise CaptureError(f"{name}: too many rows (limit {MAX_ROWS}).")
            if None in values or None in values.values() or any(not values[k].strip() for k in required):
                raise CaptureError(f"{name}: missing or extra fields at record {i}.")
            records.append(values)
        return records
    except csv.Error:
        raise CaptureError(f"{name}: invalid TSV or field exceeds parser limit.") from None


def milliseconds(s):
    s = s.strip()
    if re.fullmatch(r"[0-9]{1,15}", s):
        return int(s)
    chunks = re.findall(r"([0-9]{1,12}(?:\.[0-9]{1,6})?)\s*(ms|[dhms])", s)
    if not chunks or "".join(n+u for n,u in chunks) != "".join(s.split()):
        return None
    total = sum(Decimal(n)*UNITS[u] for n,u in chunks)
    return int(total) if total <= 10**15 else None


@dataclass(frozen=True)
class Dump:
    base: str
    mode: str
    entries: tuple  # tuple of (JVM class, entry digest); values are discarded


@dataclass
class Task:
    tid: str
    name: str
    process: str
    tag: str
    status: str
    hash: str
    duration_ms: int | None
    retry: bool
    key: str | None = None
    dump: Dump | None = None
    dump_name: str = ""
    explicit_link: bool = False
    slots: dict = field(default_factory=dict)

    def view(self):
        return dict(task_id=self.tid, name=self.name, status=self.status,
                    hash=self.hash, base_hash=self.dump.base if self.dump else "",
                    duration_ms=self.duration_ms)


def _dump_name(header, fallback):
    """Find the final outer bracket pair without mistaking a tag for a prefix."""
    depth = 0
    for pos in range(len(header) - 1, -1, -1):
        if header[pos] == "]":
            depth += 1
        elif header[pos] == "[":
            depth -= 1
            if depth == 0:
                if pos == 0 or re.search(r"\s- \Z", header[:pos]):
                    return header[pos + 1:-1]
                break
    # Preserve the original prefix parser for tags with unmatched brackets.
    return fallback


def read_dumps(raw):
    """Accept native multiline JSON dumps (not the plaintext -dump-hashes form)."""
    records = defaultdict(list)
    decoder = json.JSONDecoder()
    offset = 0
    count = 0
    while True:
        m = HEADER.search(raw, offset)
        if m is None:
            break
        pos = m.end()
        while pos < len(raw) and raw[pos].isspace():
            pos += 1
        try:
            entries, offset = decoder.raw_decode(raw, pos)
        except (ValueError, RecursionError):
            raise CaptureError("hashes.log: invalid entries; use -dump-hashes json, not the text mode.") from None
        if not isinstance(entries, list) or not 0 < len(entries) <= MAX_ENTRIES:
            raise CaptureError("hashes.log: expected a nonempty, bounded array of entry objects.")
        clean = []
        for entry in entries:
            if (not isinstance(entry, dict) or not isinstance(entry.get("hash"), str)
                    or not HEX.fullmatch(entry["hash"])
                    or "type" not in entry or not isinstance(entry["type"], (type(None), str))):
                raise CaptureError("hashes.log: invalid entry digest or type.")
            clean.append((entry.get("type"), entry["hash"].lower()))
        name = _dump_name(m["header"], m["name"])
        records[name].append(Dump(m["base"].lower(), m["mode"], tuple(clean)))
        count += 1
        if count > MAX_ROWS:
            raise CaptureError("hashes.log: too many records.")
    return records


def check_edges(tasks, edges):
    incoming = dict.fromkeys(tasks, 0)
    children = defaultdict(list)
    for a,b in edges:
        incoming[b] += 1
        children[a].append(b)
    queue = deque(k for k,v in incoming.items() if v == 0)
    visited = 0
    while queue:
        a = queue.popleft()
        visited += 1
        for b in children[a]:
            incoming[b] -= 1
            if incoming[b] == 0:
                queue.append(b)
    if visited != len(tasks):
        raise CaptureError("edges.tsv: dependency edges must form an acyclic graph.")


@dataclass
class Capture:
    tasks: dict
    edges: set
    warnings: list


def load_capture(path):
    root = Path(path)
    if (not root.is_dir() or root.is_symlink() or getattr(root.lstat(), "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise CaptureError("Expected a capture directory (not a file or symbolic link).")
    tasks = {}
    warns = set()
    for r in table(root, "trace.tsv", ("task_id","hash","name","status")):
        tid = r["task_id"].strip()
        if tid in tasks:
            raise CaptureError("trace.tsv: duplicate task_id; combine only one run per capture.")
        name = r["name"].strip()
        parsed = re.fullmatch(r"([^\s()]+)(?: \((.*)\))?", name)
        proc = r.get("process", "").strip()
        if proc in {"","-"}:
            proc = parsed[1] if parsed else name
        tag = (parsed[2] or "") if parsed and parsed[1] == proc else ""
        status = r["status"].strip().upper()
        if status not in STATUSES:
            status = "UNKNOWN"
            warns.add("Unrecognized trace status was retained as UNKNOWN.")
        trace_hash = r["hash"].strip().lower()
        if not SHORT.fullmatch(trace_hash):
            trace_hash = ""
            warns.add("One or more trace hash prefixes were absent or invalid.")
        attempt = r.get("attempt", "").strip()
        if attempt in {"","-"}:
            retry = False
        elif re.fullmatch(r"[1-9][0-9]{0,8}", attempt):
            retry = int(attempt) > 1
        else:
            raise CaptureError("trace.tsv: invalid attempt; expected a positive integer or '-'.")
        tasks[tid] = Task(tid,name,proc,tag,status,trace_hash,
                          milliseconds(r.get("duration","")),retry)
    for r in table(root,"identities.tsv",("task_id","key"),optional=True):
        t = tasks.get(r["task_id"])
        if not t or t.key is not None:
            raise CaptureError("identities.tsv: unknown or repeated task_id.")
        t.key = r["key"]
    links = table(root,"dump-links.tsv",("task_id","dump_name"),optional=True)
    raw = contents(root,"hashes.log",optional=True)
    if links and raw is None:
        raise CaptureError("dump-links.tsv: links require hashes.log.")
    if raw is not None:
        dumps = read_dumps(raw)
        names = Counter(t.name for t in tasks.values())
        reserved = set()
        for link in links:
            t = tasks.get(link["task_id"])
            name = link["dump_name"]
            if (t is None or t.explicit_link or name in reserved or len(dumps.get(name, ())) != 1
                    or not (name == t.process or (name.startswith(t.process+" (") and name.endswith(")")))):
                raise CaptureError("dump-links.tsv: each link must join a unique task to a unique dump in the same process.")
            t.dump = dumps[name][0]
            t.dump_name, t.explicit_link = name, True
            reserved.add(name)
        for t in tasks.values():
            # Lazy dump names can be ordinals when a trace tag uses the same digits.
            # Only an explicit verified producer link may resolve such a name.
            if (t.dump is None and t.name not in reserved and not re.search(r" \(\d+\)$",t.name)
                    and names[t.name] == 1 and len(dumps.get(t.name, ())) == 1):
                t.dump, t.dump_name = dumps[t.name][0], t.name
        if not dumps:
            warns.add("No supported JSON cache-hash records were found in hashes.log.")
        if any(t.dump is None for t in tasks.values()):
            warns.add("Some trace names lacked a unique matching hash record.")
    else:
        warns.add("No hashes.log supplied; hash components are unavailable.")
    for r in table(root,"slots.tsv",("task_id","slot","kind"),optional=True):
        t = tasks.get(r["task_id"])
        s = r["slot"]
        if (not t or not re.fullmatch(r"(?:0|[1-9][0-9]{0,3})",s)
                or int(s) >= MAX_ENTRIES or r["kind"] not in KINDS or int(s) in t.slots):
            raise CaptureError("slots.tsv: invalid task, duplicate/out-of-range slot, or unsupported kind.")
        if t.dump and int(s) >= len(t.dump.entries):
            raise CaptureError("slots.tsv: slot does not exist in the matching hash record.")
        t.slots[int(s)] = r["kind"]
    edges = set()
    for r in table(root,"edges.tsv",("upstream_id","downstream_id"),optional=True):
        edge = (r["upstream_id"],r["downstream_id"])
        if edge[0] not in tasks or edge[1] not in tasks or edge[0] == edge[1] or edge in edges:
            raise CaptureError("edges.tsv: invalid, duplicate, or self-referential edge.")
        edges.add(edge)
    check_edges(tasks,edges)
    return Capture(tasks,edges,sorted(warns))

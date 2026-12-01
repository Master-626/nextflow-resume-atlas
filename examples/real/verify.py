"""Independent oracle for ONLY the bundled demonstration. Never opens Nextflow work paths."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

CASES = ("base", "resumed", "reordered", "input-change", "script-change", "missing-output", "recovered")
KEYS = {(p, k) for p in ("SORT_WORDS", "COUNT_LINES") for k in ("amber", "teal")}
HEADER = re.compile(r"^\[([^\]\n]+)\] cache hash: ([a-f0-9]{32}); mode: ([A-Z]+); entries: ", re.M)
DIGEST = re.compile(r"[a-f0-9]{32}")
OWNED_INPUTS = {"amber": ["plum", "apple", "plum"], "teal": ["lime", "pear"]}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def tsv(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def blocks(text):
    at = 0
    for head in HEADER.finditer(text):
        need(not text[at:head.start()].strip(), "unrecognized content in hash dump")
        entries, end = json.JSONDecoder().raw_decode(text[head.end():])
        at = head.end() + end
        yield head.group(1), head.group(2), head.group(3), entries
    need(not text[at:].strip(), "trailing content in hash dump")


def check_case(root, case):
    d = root / case
    tasks = tsv(d / "trace.tsv")
    by_key = {(r["process"], r["tag"]): r for r in tasks}
    need(len(tasks) == 4 and set(by_key) == KEYS, "wrong trace labels")
    need(len({r["task_id"] for r in tasks}) == 4, "duplicate trace IDs")
    ids = {(r["task_id"], r["tag"]) for r in tasks}
    need({(r["task_id"], r["key"]) for r in tsv(d/"identities.tsv")} == ids, "identity mismatch")
    slots = tsv(d/"slots.tsv")
    need(len(slots) == 8 and {(r["task_id"], r["slot"], r["kind"]) for r in slots} ==
         {(tid, n, k) for tid, _ in ids for n, k in (("2", "script"), ("6", "input"))}, "slot map mismatch")
    expected_edges = {(by_key["SORT_WORDS", key]["task_id"], by_key["COUNT_LINES", key]["task_id"])
                      for key in OWNED_INPUTS}
    edges = tsv(d/"edges.tsv")
    need(len(edges) == 2 and {(r["upstream_id"], r["downstream_id"]) for r in edges} == expected_edges,
         "wrong edge table")
    emitted = (d/"channel-order.txt").read_text().strip()
    need(emitted == ("teal,amber" if case == "reordered" else "amber,teal"), "wrong channel order")
    outputs = tsv(d/"outputs.tsv")
    need(len(outputs) == 2 and {r["tag"] for r in outputs} == set(OWNED_INPUTS), "wrong output tags")
    for r in outputs:
        tag = r["tag"]
        words = OWNED_INPUTS[tag] + (["kiwi"] if case == "input-change" and tag == "amber" else [])
        s = "\n".join(sorted(words, reverse=case == "script-change")) + "\n"
        need(int(r["count"]) == len(words) and r["sorted_sha256"] == hashlib.sha256(s.encode()).hexdigest(),
             "independent output bytes/count mismatch")
    links = tsv(d/"dump-links.tsv")
    link = {r["dump_name"]: r["task_id"] for r in links}
    need(len(links) == len(link) == 4 and set(link.values()) == {r["task_id"] for r in tasks},
         "missing or nonunique hash links")
    native = {}
    for name, base, mode, entries in blocks((d/"hashes.log").read_text(encoding="utf8")):
        # Check slot names/types AND stable val(label) independently of the producer's join.awk.
        p, tag = (entries[i]["value"] for i in (1, 4))
        key = (p, tag)
        need(key in by_key and key not in native and name in link and
             link[name] == by_key[key]["task_id"], "native header linked to wrong task")
        need(entries[0]["type"] == "java.util.UUID" and entries[2]["type"] == "java.lang.String" and
             entries[3]["value"] == "label" and entries[5]["value"] == ("words" if p == "SORT_WORDS" else "sorted")
             and entries[6]["type"] == "nextflow.util.ArrayBag" and name.startswith(p + " ("),
             "unexpected layout for pinned demo")
        need(all(DIGEST.fullmatch(entry["hash"]) for entry in entries), "invalid native entry digest")
        native[key] = (base, tuple(x["hash"] for x in entries))
        executed = (case in ("base", "script-change") or
                    (case == "input-change" and tag == "amber") or
                    (case == "missing-output" and key == ("COUNT_LINES", "amber")))
        need(by_key[key]["status"] == ("COMPLETED" if executed else "CACHED") and
             by_key[key]["exit"] == "0", "unexpected Nextflow outcome")
    need(set(native) == KEYS, "missing native task dump")
    return native, by_key


def verify(root):
    need("version 25.10.2 build 10555" in (root/"runtime.txt").read_text(), "wrong runtime")
    all_cases = {}
    for case in CASES:
        try:
            all_cases[case] = check_case(root, case)
        except (KeyError, ValueError, IndexError) as e:
            raise ValueError(f"{case}: {e}") from e
    baseline, tasks = all_cases["base"]
    for case, (native, _) in all_cases.items():
        for key in KEYS:
            p, tag = key
            old_hash, old_entries = baseline[key]
            new_hash, new_entries = native[key]
            need(len(old_entries) == len(new_entries), f"{case}: changed layout")
            changed = {i for i, (a, b) in enumerate(zip(old_entries, new_entries)) if a != b}
            expected = ({6} if case == "input-change" and tag == "amber" else
                        {2 if p == "SORT_WORDS" else 6} if case == "script-change" else set())
            need(changed == expected and (old_hash != new_hash) == bool(expected),
                 f"{case}: unexpected component changes for {key}")
    k = ("COUNT_LINES", "amber")
    digest, path = (root/"removed-output.txt").read_text().strip().split(maxsplit=1)
    need(digest == hashlib.sha256(b"3\n").hexdigest() and path == tasks[k]["workdir"] + "/count.txt",
         "removal receipt does not identify owned baseline leaf")
    need(all_cases["missing-output"][1][k]["workdir"] != tasks[k]["workdir"],
         "replacement should have a fresh work directory")
    return len(CASES)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parent)
    try:
        n = verify(cli.parse_args().root)
    except (OSError, ValueError, KeyError, IndexError) as e:
        cli.exit(1, f"FAIL: {e}\n")
    print(f"PASS: {n} real runs / {4*n} trace records; expected outputs, native hash deltas, links, cache and recovery.")

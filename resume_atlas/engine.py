"""Deterministic run-wide matching and evidence classification."""
from __future__ import annotations

from collections import defaultdict

from .capture import EXECUTED, HEX, load_capture

DETAILS = {
    "cached": "The after trace records CACHED. This confirms reuse, not which earlier run supplied it.",
    "components": "The linked dumps show a changed base hash and changed entry digests. This confirms a difference, not the exclusive reason for execution.",
    "layout": "The linked dumps have different lengths or entry types. A changed layout is observed; individual slots cannot be aligned safely.",
    "mode": "The dumps report different hashing modes. Entry digests are not interpreted across modes.",
    "downstream": "Only declared input entries changed; a changed upstream task has the same supplied dependency edge in both runs. Propagation is plausible, not proven.",
    "same-base": "The base hash matches but this task executed. The captures do not establish why cache recovery did not occur.",
    "work-hash": "Work-directory hashes are trace observations, often abbreviated. Without both uniquely linked dumps, they do not identify a cause.",
    "inconsistent": "Base and entry digest evidence disagree. No explanation is assigned.",
    "no-status": "The after trace does not establish completed execution or cache reuse.",
    "unpaired": "There is no verified counterpart in the other capture. This is not proof that a task was created or removed.",
    "identity": "No stable cross-run identity was established. Trace order, task numbers and default numeric tags are not identity keys.",
    "ambiguous": "Multiple candidates or a retry prevent a one-to-one evidence comparison. No attempt was selected.",
}

def grouping(a,b,trust_tags):
    """Use unique declared keys first, identical base/full hashes second. Never pair ordinals."""
    buckets = defaultdict(lambda: [[],[]])
    leftovers = defaultdict(lambda: [[],[]])
    for side,cap in enumerate((a,b)):
        for t in cap.tasks.values():
            if t.key is not None:
                buckets[(t.process,"key",t.key)][side].append(t)
            elif trust_tags and t.tag and not t.tag.isdecimal():
                buckets[(t.process,"tag",t.tag)][side].append(t)
            else:
                leftovers[t.process][side].append(t)
    for proc,sides in leftovers.items():
        hashes = defaultdict(lambda: [[],[]])
        for side,tasks in enumerate(sides):
            for t in tasks:
                h = ("base", t.dump.base) if t.dump else ("full", t.hash.replace("/",""))
                if HEX.fullmatch(h[1]):
                    hashes[h][side].append(t)
        matched = set()
        for (method,key), pair in hashes.items():
            if all(pair):
                buckets[(proc,method,key)] = pair
                matched.update((s,t.tid) for s,ts in enumerate(pair) for t in ts)
        rest = [[t for t in ts if (s,t.tid) not in matched] for s,ts in enumerate(sides)]
        if any(rest):
            buckets[(proc,"none","")] = rest
    return sorted(buckets.items())


def _outcome(tasks):
    if not tasks:
        return "not-observed"
    types = {"executed" if t.status in EXECUTED else "cached" if t.status=="CACHED"
             else "other" for t in tasks}
    return next(iter(types)) if len(types)==1 else "mixed"


def _classify(match, before, after):
    changes, signatures = [], []
    level, reason = "unknown", "unpaired"
    if match == "ambiguous":
        return level, "ambiguous", changes, signatures
    if match == "unresolved":
        return level, "identity", changes, signatures
    if match != "paired":
        return level, reason, changes, signatures
    x,y = before[0],after[0]
    d,e = x.dump,y.dump
    if y.status == "CACHED":
        return "confirmed","cached",changes,signatures
    if y.status not in EXECUTED:
        return level,"no-status",changes,signatures
    if not d or not e:
        return level,"work-hash",changes,signatures
    if d.mode != e.mode:
        return "confirmed","mode",changes,signatures
    layout_d = tuple(t for t,_ in d.entries)
    layout_e = tuple(t for t,_ in e.entries)
    if d.base == e.base:
        reason = "same-base" if d.entries == e.entries else "inconsistent"
        return level,reason,changes,signatures
    if layout_d != layout_e:
        return "confirmed","layout",changes,signatures
    for i,(v,w) in enumerate(zip(d.entries,e.entries)):
        if v != w:
            kind = x.slots.get(i,"hash-entry")
            if kind != y.slots.get(i,"hash-entry"):
                kind = "hash-entry"
            changes.append({"component":kind,"slot":i,"before_digest":v[1],"after_digest":w[1]})
            signatures.append((x.process,kind,i,v[1],w[1]))
    if changes:
        return "confirmed","components",changes,signatures
    return level,"inconsistent",changes,signatures


def compare(before, after, *, share=False, trust_tags=False):
    """Compare two capture directories. Pure read of known files; no network or subprocesses."""
    a,b = load_capture(before),load_capture(after)
    rows, pairing, locations, signatures = [], {}, [{},{}],defaultdict(list)
    for i,((proc,method,key),sides) in enumerate(grouping(a,b,trust_tags),1):
        x,y = (sorted(ts,key=lambda t:t.tid) for ts in sides)
        if max(len(x),len(y)) > 1 or any(t.retry for t in x+y):
            match = "ambiguous"
        elif method == "none":
            match = "unresolved"
        else:
            match = "paired" if x and y else ("before-only" if x else "after-only")
        rid = f"R{i:03d}"
        level,reason,changes,sigs = _classify(match,x,y)
        refs = []
        for side,tasks in enumerate((x,y)):
            label = ("Before","After")[side]
            for t in tasks:
                locations[side][t.tid]=rid
                refs.append(f"{label} · trace.tsv · task_id={t.tid}")
                if t.dump:
                    refs.append(f"{label} · hashes.log · [{t.dump_name}]")
                if t.explicit_link:
                    refs.append(f"{label} · dump-links.tsv · task_id={t.tid}")
                if t.key is not None:
                    refs.append(f"{label} · identities.tsv · task_id={t.tid}")
                if t.slots and t.dump:
                    refs.append(f"{label} · slots.tsv · task_id={t.tid}")
        row = dict(id=rid, process=proc, key=key or "—", basis=method, match=match,
                   outcome=_outcome(y),level=level,reason=reason,detail=DETAILS[reason],
                   before=[t.view() for t in x],after=[t.view() for t in y],
                   changes=changes,refs=refs,parents=[])
        rows.append(row)
        pairing[rid] = row
        for sig in sigs:
            signatures[sig].append(rid)
    # Intersect actual supplied edges, never infer DAGs from names, ordering or timestamps.
    paired = {r["id"] for r in rows if r["match"]=="paired"}
    both = []
    for side,cap in enumerate((a,b)):
        loc = locations[side]
        both.append({(loc[x],loc[y]) for x,y in cap.edges if loc[x] in paired and loc[y] in paired})
    for p,c in sorted(both[0] & both[1]):
        pairing[c]["parents"].append(p)
        for side,tag in (("before","Before"),("after","After")):
            tid1,tid2 = (pairing[k][side][0]["task_id"] for k in (p,c))
            pairing[c]["refs"].append(f"{tag} · edges.tsv · {tid1} → {tid2}")
    changed = {r["id"] for r in rows if r["reason"] in {"components","mode","layout"}}
    for r in rows:
        if (r["reason"]=="components" and all(c["component"]=="input" for c in r["changes"])
                and changed.intersection(r["parents"])):
            r.update(level="inferred",reason="downstream",detail=DETAILS["downstream"])
    groups = []
    for sig,ids in sorted(signatures.items()):
        members = [rid for rid in ids if pairing[rid]["reason"]=="components"]
        if members:
            groups.append(dict(id=f"G{len(groups)+1:03d}",component=sig[1],slot=sig[2],rows=members))
    measured = [t.duration_ms for t in b.tasks.values() if t.status in EXECUTED and t.duration_ms is not None]
    summary = dict(before_tasks=len(a.tasks),after_tasks=len(b.tasks),
                   executed=sum(t.status in EXECUTED for t in b.tasks.values()),
                   cached=sum(t.status=="CACHED" for t in b.tasks.values()),
                   after_runtime_ms=sum(measured) if measured else None,timed_tasks=len(measured),
                   ambiguous=sum(r["match"]=="ambiguous" for r in rows))
    for level in ("confirmed","inferred","unknown"):
        summary[level] = sum(r["level"] == level for r in rows)
    warnings = ([f"Before: {w}" for w in a.warnings] +
                [f"After: {w}" for w in b.warnings])
    if rows and not paired:
        warnings.append("No one-to-one pairs. For the same logical tasks, supply task_id/key in both identities.tsv files. Only use --trust-tags if nonnumeric task tags are stable across runs. Keep retries and duplicate keys unresolved.")
    result = dict(schema=1,sharing="local",summary=summary,rows=rows,groups=groups,warnings=warnings)
    return share_report(result) if share else result


def share_report(report):
    """Build the sharing projection of an engine-produced report. No raw fields copied."""
    rows,procs = [],{}
    keys,ids,aliases = {},{},{}
    for row in report["rows"]:
        rid = f"R{len(rows)+1:03d}"
        ids[row["id"]] = rid
        proc = procs.setdefault(row["process"], f"Process {len(procs)+1:02d}")
        k = (row["process"],row["basis"],row["key"])
        key = keys.setdefault(k, f"Key {len(keys)+1:03d}") if row["basis"]!="none" else "—"
        reason = row["reason"]
        out = dict(id=rid,process=proc,key=key,basis=row["basis"],match=row["match"],
                   outcome=row["outcome"],level=row["level"],reason=reason,detail=DETAILS[reason],
                   before=[],after=[],changes=[],refs=[],parents=[])
        for side in ("before","after"):
            for t in row[side]:
                alias = f"{side[0].upper()}{len(aliases)+1:03d}"
                aliases[(side,t["task_id"])] = alias
                out[side].append(dict(task_id=alias,name="",hash="",duration_ms=None,status=t["status"]))
        for ref in row["refs"]:
            # Only fixed evidence types survive. Do not substring-search the user-controlled suffix.
            chunks = ref.split(" · ",2)
            clean = chunks[0]+" · "+chunks[1]
            if clean not in out["refs"]:
                out["refs"].append(clean)
        out["changes"] = [dict(component=c["component"],slot=c["slot"]) for c in row["changes"]]
        rows.append(out)
    for x,y in zip(rows,report["rows"]):
        x["parents"] = [ids[p] for p in y["parents"]]
    groups = [dict(id=f"G{i:03d}",component=g["component"],slot=g["slot"],rows=[ids[r] for r in g["rows"]])
              for i,g in enumerate(report["groups"],1)]
    summary = {key:report["summary"][key] for key in
               ("before_tasks","after_tasks","executed","cached","confirmed","inferred","unknown","ambiguous")}
    summary.update(after_runtime_ms=None,timed_tasks=0)
    return dict(schema=1,sharing="redacted",summary=summary,rows=rows,groups=groups,
                warnings=["Timing and source locators are withheld. Counts, evidence categories and dependency structure remain visible."])

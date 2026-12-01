#!/usr/bin/env python3
"""Summarize a SQL Server showplan XML (.sqlplan / .xml) into compact tables.

Works on estimated and actual plans, UTF-8 or UTF-16, pretty-printed or one-line.
Python 3.9+, standard library only.

Usage
  plan_summary.py PLAN                       per-statement table + significant nodes
  plan_summary.py PLAN --stmt 2              one statement, all its nodes
  plan_summary.py PLAN --stmt 2 --node 15    one node: attributes, predicates, per-thread rows
  plan_summary.py PLAN --nodes-all           every node of every statement
  plan_summary.py PLAN --min-ms 500          node filter threshold (default: 100 ms or 5% of the statement)
  plan_summary.py NEW --compare BASELINE     per-statement elapsed/CPU side by side

"Significant" nodes: touch a table, or max elapsed >= --min-ms, or carry a warning,
or estimate vs actual off by 10x or more.
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET

NS = "http://schemas.microsoft.com/sqlserver/2004/07/showplan"
P = "{%s}" % NS


def load(path):
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        txt = raw.decode("utf-16")
    elif raw[:3] == b"\xef\xbb\xbf":
        txt = raw[3:].decode("utf-8", "replace")
    else:
        txt = raw.decode("utf-8", "replace")
    txt = re.sub(r"^\s*<\?xml[^>]*\?>", "", txt)
    return ET.fromstring(txt)


def tag(el):
    return el.tag.replace(P, "")


def snippet(s, n=70):
    return re.sub(r"\s+", " ", s or "").strip()[:n]


def num(s, default=0.0):
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def fmt_rows(v):
    if v is None:
        return "-"
    v = float(v)
    if v >= 1e6:
        return "%.2fM" % (v / 1e6)
    if v >= 1e3:
        return "%.1fK" % (v / 1e3)
    if v == int(v):
        return str(int(v))
    return "%.2f" % v


def fmt_ms(v):
    if v is None:
        return "-"
    v = float(v)
    return "%.1fs" % (v / 1000) if v >= 1000 else "%dms" % int(v)


def fmt_kb(v):
    if v is None:
        return "-"
    v = float(v)
    if v >= 1024 * 1024:
        return "%.1fGB" % (v / 1024 / 1024)
    if v >= 1024:
        return "%.0fMB" % (v / 1024)
    return "%dKB" % int(v)


def table(headers, rows):
    if not rows:
        return "  (none)\n"
    rows = [[str(c) for c in r] for r in rows]
    w = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            w[i] = max(w[i], len(c))
    line = lambda r: "  " + " | ".join(c.ljust(w[i]) for i, c in enumerate(r)).rstrip() + "\n"
    out = line(headers) + "  " + "-+-".join("-" * x for x in w) + "\n"
    for r in rows:
        out += line(r)
    return out


# --------------------------------------------------------------------------- statements

def statements(root):
    out = []
    for el in root.iter():
        if not el.tag.startswith(P + "Stmt"):
            continue
        qp = el.find(P + "QueryPlan")
        if qp is None:
            continue
        out.append((el, qp))
    return out


def stmt_info(st, qp):
    qt = qp.find(P + "QueryTimeStats")
    mg = qp.find(P + "MemoryGrantInfo")
    info = {
        "id": st.get("StatementId"),
        "text": snippet(st.get("StatementText")),
        "type": st.get("StatementType"),
        "dop": qp.get("DegreeOfParallelism"),
        "npr": qp.get("NonParallelPlanReason"),
        "cost": num(st.get("StatementSubTreeCost")),
        "elapsed": num(qt.get("ElapsedTime")) if qt is not None else None,
        "cpu": num(qt.get("CpuTime")) if qt is not None else None,
        "grant_req": num(mg.get("RequestedMemory")) if mg is not None else None,
        "grant": num(mg.get("GrantedMemory")) if mg is not None else None,
        "grant_used": num(mg.get("MaxUsedMemory")) if mg is not None else None,
        "grant_wait": num(mg.get("GrantWaitTime")) if mg is not None else None,
        "abort": st.get("StatementOptmEarlyAbortReason"),
        "warnings": [],
        "waits": [],
        "params": [],
        "missing": [],
        "stats": {},
        "actual": qp.find(".//" + P + "RunTimeInformation") is not None,
    }
    w = qp.find(P + "Warnings")
    if w is not None:
        for c in w:
            info["warnings"].append(tag(c) + " " + " ".join("%s=%s" % kv for kv in c.attrib.items()))
    ws = qp.find(P + "WaitStats")
    if ws is not None:
        waits = sorted(ws, key=lambda x: -num(x.get("WaitTimeMs")))
        info["waits"] = [(x.get("WaitType"), num(x.get("WaitTimeMs")), x.get("WaitCount")) for x in waits[:5]]
    pl = qp.find(P + "ParameterList")
    if pl is not None:
        for c in pl:
            info["params"].append((c.get("Column"), c.get("ParameterCompiledValue"), c.get("ParameterRuntimeValue")))
    mi = qp.find(P + "MissingIndexes")
    if mi is not None:
        for grp in mi.findall(P + "MissingIndexGroup"):
            for m in grp.findall(P + "MissingIndex"):
                cols = {"EQUALITY": [], "INEQUALITY": [], "INCLUDE": []}
                for cg in m.findall(P + "ColumnGroup"):
                    cols[cg.get("Usage")] = [(c.get("Name") or c.get("Column") or "?") for c in cg]
                info["missing"].append((grp.get("Impact"), m.get("Schema", "") + "." + m.get("Table", ""), cols))
    su = qp.find(P + "OptimizerStatsUsage")
    if su is not None:
        for s in su:
            t = s.get("Table")
            d = info["stats"].setdefault(t, {"n": 0, "oldest": None, "maxmod": 0, "minsample": None})
            d["n"] += 1
            lu = s.get("LastUpdate")
            d["oldest"] = lu if d["oldest"] is None or (lu and lu < d["oldest"]) else d["oldest"]
            d["maxmod"] = max(d["maxmod"], int(num(s.get("ModificationCount"))))
            sp = num(s.get("SamplingPercent"), 100)
            d["minsample"] = sp if d["minsample"] is None else min(d["minsample"], sp)
    return info


# --------------------------------------------------------------------------- nodes

def node_object(rel):
    for ch in rel:
        o = ch.find(P + "Object")
        if o is not None:
            return o
    return None


def node_access(rel):
    """seek / seek+residual / scan+pred / scan / '' for non-access operators."""
    for ch in rel:
        if tag(ch) in ("IndexScan", "TableScan"):
            seek = ch.find(P + "SeekPredicates") is not None or ch.find(P + "SeekPredicateNew") is not None
            pred = ch.find(P + "Predicate") is not None
            if seek:
                return "seek+residual" if pred else "seek"
            return "scan+pred" if pred else "scan"
    return ""


def node_info(rel):
    rt = rel.find(P + "RunTimeInformation")
    threads = list(rt) if rt is not None else []
    obj = node_object(rel)
    act_rows = sum(num(t.get("ActualRows")) for t in threads) if threads else None
    act_read = sum(num(t.get("ActualRowsRead")) for t in threads) if threads else None
    execs = sum(num(t.get("ActualExecutions")) for t in threads) if threads else None
    elapsed = max((num(t.get("ActualElapsedms")) for t in threads), default=None) if threads else None
    cpu = sum(num(t.get("ActualCPUms")) for t in threads) if threads else None
    est_rows = num(rel.get("EstimateRows"))
    est_execs = 1 + num(rel.get("EstimateRebinds")) + num(rel.get("EstimateRewinds"))
    est_total = est_rows * est_execs
    skew = None
    if act_rows is not None and est_total > 0:
        skew = act_rows / est_total if act_rows > 0 else 0.0
    warns = []
    w = rel.find(P + "Warnings")
    if w is not None:
        for c in w:
            warns.append(tag(c) + ("(" + ",".join("%s=%s" % kv for kv in c.attrib.items()) + ")" if c.attrib else ""))
    return {
        "id": int(rel.get("NodeId")),
        "phys": rel.get("PhysicalOp"),
        "logic": rel.get("LogicalOp"),
        "par": rel.get("Parallel") == "true",
        "table": (obj.get("Table") or "") if obj is not None else "",
        "index": (obj.get("Index") or "") if obj is not None else "",
        "db": (obj.get("Database") or "") if obj is not None else "",
        "access": node_access(rel),
        "est_rows": est_rows,
        "est_execs": est_execs,
        "est_read": rel.get("EstimatedRowsRead"),
        "cost": num(rel.get("EstimatedTotalSubtreeCost")),
        "act_rows": act_rows,
        "act_read": act_read,
        "execs": execs,
        "elapsed": elapsed,
        "cpu": cpu,
        "skew": skew,
        "warns": warns,
        "threads": threads,
        "el": rel,
    }


def significant(n, min_ms):
    if n["table"]:
        return True
    if n["warns"]:
        return True
    if n["elapsed"] is not None and n["elapsed"] >= min_ms:
        return True
    if n["skew"] is not None and n["act_rows"] and (n["skew"] >= 10 or n["skew"] <= 0.1) and n["act_rows"] >= 1000:
        return True
    return False


def node_rows(nodes, actual):
    rows = []
    for n in nodes:
        obj = n["table"]
        if n["index"]:
            obj += " " + n["index"]
        if n["access"]:
            obj += " [" + n["access"] + "]"
        est = fmt_rows(n["est_rows"]) + ("x" + fmt_rows(n["est_execs"]) if n["est_execs"] > 1.5 else "")
        r = [n["id"], n["phys"] + ("" if n["phys"] == n["logic"] else "/" + n["logic"]), "P" if n["par"] else "",
             obj, est]
        if actual:
            skew = ""
            if n["skew"] is not None and n["act_rows"]:
                skew = "%.0fx" % n["skew"] if n["skew"] >= 1 else "1/%.0f" % (1 / n["skew"]) if n["skew"] > 0 else ""
            r += [fmt_rows(n["act_rows"]), fmt_rows(n["act_read"]) if n["act_read"] else "", fmt_rows(n["execs"]),
                  skew, fmt_ms(n["elapsed"]), fmt_ms(n["cpu"])]
        else:
            r += ["%.1f" % n["cost"]]
        r += [" ".join(n["warns"])]
        rows.append(r)
    return rows


NODE_HDR_ACT = ["node", "operator", "par", "object [access]", "est rows", "act rows", "rows read", "execs", "act/est",
                "max elapsed", "cpu sum", "warnings"]
NODE_HDR_EST = ["node", "operator", "par", "object [access]", "est rows", "subtree cost", "warnings"]


# --------------------------------------------------------------------------- printing

def print_statement(st, qp, info, args):
    print("=" * 100)
    print("Statement %s  %s" % (info["id"], info["text"]))
    bits = ["DOP %s" % (info["dop"] or "?")]
    if info["npr"]:
        bits.append("serial because %s" % info["npr"])
    if info["elapsed"] is not None:
        bits.append("elapsed %s" % fmt_ms(info["elapsed"]))
        bits.append("cpu %s" % fmt_ms(info["cpu"]))
    bits.append("cost %.0f" % info["cost"])
    if info["grant"] is not None:
        g = "grant %s" % fmt_kb(info["grant"])
        if info["grant_used"] is not None:
            g += " used %s" % fmt_kb(info["grant_used"])
        if info["grant_wait"]:
            g += " waited %s" % fmt_ms(info["grant_wait"])
        bits.append(g)
    if info["abort"]:
        bits.append("OPTIMIZER %s" % info["abort"])
    print("  " + " | ".join(bits))
    if not info["actual"]:
        print("  ESTIMATED PLAN ONLY: no runtime counters")
    for w in info["warnings"]:
        print("  warning: " + w)
    if info["waits"]:
        print("  waits: " + ", ".join("%s %s (%s)" % (t, fmt_ms(ms), c) for t, ms, c in info["waits"]))
    if info["params"]:
        print("  parameters (compiled -> runtime):")
        for c, cv, rv in info["params"]:
            print("    %s: %s -> %s" % (c, cv, rv if rv is not None else "(n/a)"))
    if info["missing"]:
        print("  missing index hints (evaluate critically):")
        for imp, t, cols in info["missing"]:
            print("    impact %s%% %s  EQ(%s) INEQ(%s) INCL(%s)" % (
                imp, t, ",".join(cols["EQUALITY"]), ",".join(cols["INEQUALITY"]), ",".join(cols["INCLUDE"])))
    if info["stats"]:
        print("  statistics used at compile (per table: count, oldest update, max modifications, min sample %):")
        for t, d in sorted(info["stats"].items()):
            print("    %s: %d stats, oldest %s, maxmod %d, sample %.1f%%" % (
                t, d["n"], (d["oldest"] or "?")[:19], d["maxmod"], d["minsample"] if d["minsample"] is not None else 100))

    nodes = [node_info(r) for r in qp.iter(P + "RelOp")]
    # how many times each table is read in this statement (seeks, scans, lookups; not inserts)
    reads = {}
    for n in nodes:
        if n["table"] and n["access"]:
            reads.setdefault(n["table"], []).append(n["id"])
    if reads:
        parts = []
        for t, ids in sorted(reads.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            parts.append("%s %dx (nodes %s)%s" % (t, len(ids), ", ".join(str(i) for i in sorted(ids)),
                                                  "  <-- read more than once" if len(ids) > 1 else ""))
        print("  table reads:")
        for ptxt in parts:
            print("    " + ptxt)
    if args.node is not None:
        target = [n for n in nodes if n["id"] == args.node]
        if not target:
            print("  node %d not in this statement" % args.node)
            return
        print_node_detail(target[0], info["actual"])
        return
    # default threshold: 100 ms or 5% of the statement's elapsed time, whichever is larger
    min_ms = args.min_ms if args.min_ms is not None else max(100.0, 0.05 * (info["elapsed"] or 0))
    shown = nodes if args.nodes_all or args.stmt is not None else [n for n in nodes if significant(n, min_ms)]
    if info["actual"]:
        shown.sort(key=lambda n: (-(n["elapsed"] or 0), n["id"]))
    print("  nodes (%d of %d%s):" % (len(shown), len(nodes), "" if len(shown) == len(nodes) else ", sorted by elapsed"))
    print(table(NODE_HDR_ACT if info["actual"] else NODE_HDR_EST, node_rows(shown, info["actual"])), end="")


def print_node_detail(n, actual):
    rel = n["el"]
    print("  node %d %s/%s %s" % (n["id"], n["phys"], n["logic"], "parallel" if n["par"] else "serial"))
    if n["table"]:
        print("  object: %s %s %s [%s]" % (n["db"], n["table"], n["index"], n["access"]))
    print("  estimate: %s rows x %s execs (rows read est %s, subtree cost %.1f)" % (
        fmt_rows(n["est_rows"]), fmt_rows(n["est_execs"]), n["est_read"] or "-", n["cost"]))
    if actual:
        print("  actual: %s rows, %s read, %s execs, max elapsed %s, cpu sum %s" % (
            fmt_rows(n["act_rows"]), fmt_rows(n["act_read"]), fmt_rows(n["execs"]), fmt_ms(n["elapsed"]), fmt_ms(n["cpu"])))
    for w in n["warns"]:
        print("  warning: " + w)
    # predicates: SeekPredicates / Predicate / HashKeys / OuterReferences, one level under the op element
    for ch in rel:
        t = tag(ch)
        if t in ("OutputList", "RunTimeInformation", "Warnings", "RelOp", "MemoryFractions"):
            continue
        for sub in ch:
            st = tag(sub)
            if st == "RelOp":
                continue
            if st in ("Predicate", "SeekPredicates", "SeekPredicateNew", "HashKeysBuild", "HashKeysProbe",
                      "OuterReferences", "PartitionId", "Residual", "ProbeColumn", "InnerSideJoinColumns",
                      "OuterSideJoinColumns"):
                texts = [so.get("ScalarString") for so in sub.iter(P + "ScalarOperator") if so.get("ScalarString")]
                cols = [c.get("Column") for c in sub.iter(P + "ColumnReference") if c.get("Column")]
                if texts:
                    print("  %s: %s" % (st, " ; ".join(texts)[:600]))
                elif cols:
                    print("  %s: %s" % (st, ", ".join(dict.fromkeys(cols))))
    if actual and n["threads"]:
        rows = []
        for t in n["threads"]:
            rows.append([t.get("Thread"), fmt_rows(num(t.get("ActualRows"))), fmt_rows(num(t.get("ActualRowsRead"))) if t.get("ActualRowsRead") else "",
                         fmt_rows(num(t.get("ActualExecutions"))), fmt_ms(num(t.get("ActualElapsedms"))), fmt_ms(num(t.get("ActualCPUms"))),
                         t.get("ActualLogicalReads") or ""])
        print("  per thread:")
        print(table(["thread", "rows", "rows read", "execs", "elapsed", "cpu", "logical reads"], rows), end="")


def print_overview(infos, label):
    rows = []
    tot_el = tot_cpu = 0.0
    any_actual = any(i["actual"] for i in infos)
    for i in infos:
        if i["elapsed"] is not None:
            tot_el += i["elapsed"]
            tot_cpu += i["cpu"] or 0
        r = [i["id"], i["text"][:55], i["dop"] or "?"]
        if any_actual:
            r += [fmt_ms(i["elapsed"]), fmt_ms(i["cpu"]), fmt_kb(i["grant"]), fmt_kb(i["grant_used"])]
        r += ["%.0f" % i["cost"], len(i["warnings"])]
        rows.append(r)
    hdr = ["#", "statement", "dop"] + (["elapsed", "cpu", "grant", "used"] if any_actual else []) + ["cost", "warn"]
    print("Plan: %s  (%d statements%s)" % (label, len(infos), ", ACTUAL" if any_actual else ", ESTIMATED"))
    print(table(hdr, rows), end="")
    if any_actual:
        print("  sum of statement elapsed %s, cpu %s" % (fmt_ms(tot_el), fmt_ms(tot_cpu)))
    print()


def compare(new_path, base_path):
    n_inf = [stmt_info(s, q) for s, q in statements(load(new_path))]
    b_inf = [stmt_info(s, q) for s, q in statements(load(base_path))]
    print("Baseline: %s" % base_path)
    print_overview(b_inf, "baseline")
    print("New: %s" % new_path)
    print_overview(n_inf, "new")
    tb = sum(i["elapsed"] or 0 for i in b_inf)
    tn = sum(i["elapsed"] or 0 for i in n_inf)
    cb = sum(i["cpu"] or 0 for i in b_inf)
    cn = sum(i["cpu"] or 0 for i in n_inf)
    if tb and tn:
        print("Elapsed %s -> %s (%.1fx), CPU %s -> %s (%.1fx)" % (fmt_ms(tb), fmt_ms(tn), tb / tn, fmt_ms(cb), fmt_ms(cn), cb / cn if cn else 0))
    gb = max((i["grant"] or 0 for i in b_inf), default=0)
    gn = max((i["grant"] or 0 for i in n_inf), default=0)
    print("Largest grant %s -> %s" % (fmt_kb(gb), fmt_kb(gn)))
    print("Statements are matched by position only; read both overviews for the per-step story.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--stmt", type=int, help="StatementId to show (all nodes)")
    ap.add_argument("--node", type=int, help="NodeId to detail (needs --stmt)")
    ap.add_argument("--nodes-all", action="store_true", help="show every node")
    ap.add_argument("--min-ms", type=float, default=None,
                    help="elapsed threshold for significant nodes (default: max(100, 5%% of statement elapsed))")
    ap.add_argument("--compare", metavar="BASELINE", help="compare per-statement timings against a baseline plan")
    args = ap.parse_args()

    if args.compare:
        compare(args.plan, args.compare)
        return
    root = load(args.plan)
    sts = statements(root)
    if not sts:
        print("No statements with a QueryPlan found. Is this a showplan XML?")
        sys.exit(1)
    infos = [stmt_info(s, q) for s, q in sts]
    if args.stmt is None and args.node is None:
        print_overview(infos, args.plan)
    if args.node is not None and args.stmt is None:
        print("--node needs --stmt")
        sys.exit(2)
    for (s, q), info in zip(sts, infos):
        if args.stmt is not None and str(args.stmt) != info["id"]:
            continue
        print_statement(s, q, info, args)


if __name__ == "__main__":
    main()

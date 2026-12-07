"""
Leave-one-invariant-out ablation for Paper_A (M5 response).

Imports the S3 reference implementation (ri.py) unchanged, and re-runs the
35 injections under four checker variants in which exactly one invariant is
disabled at a time. All numbers are produced by actual execution; none is
estimated. Detection is counted on material faults only, matching Table 18.

Run:  python3 ablation_leave_one_out.py
Out:  ablation_results.json  (machine-readable)
      stdout table
"""
import copy, json, os
import ri

INVARIANTS = ["I1_version_tag", "I2_partition", "I3_threshold", "I4_jurisdiction_provenance"]
KINDS = ["F1_omission", "F2_version_drift", "F3_misclassification",
         "F4_equivalence_collapse", "F5_threshold_corruption"]


def filtered_flags(facts, g, out, canonical, disabled):
    """Run ri.invariant_flags then drop flags from the disabled invariant."""
    flags = ri.invariant_flags(facts, g, out, canonical)
    return [f for f in flags if not any(f.startswith(d) for d in disabled)]


def experiment():
    clean = ri.Graph()
    clean_outputs = {}
    for sid, desc, facts in ri.SCENARIOS:
        g = ri.Graph()
        g.index_version["CN"] = g.canonical_version("CN", facts["decision_date"])
        clean_outputs[sid] = ri.determine(copy.deepcopy(facts), g)

    # configurations: full checker + four leave-one-out variants
    configs = {"full": []}
    for inv in INVARIANTS:
        configs["wo_" + inv.split("_")[0]] = [inv]

    result = {}
    for cfg, disabled in configs.items():
        fp = 0
        for sid, desc, facts in ri.SCENARIOS:
            g = ri.Graph()
            g.index_version["CN"] = g.canonical_version("CN", facts["decision_date"])
            out = ri.determine(copy.deepcopy(facts), g)
            fp += len(filtered_flags(facts, g, out, clean, disabled))

        per_class = {}
        for fk in KINDS:
            inj = mat = det = 0
            for sid, desc, facts in ri.SCENARIOS:
                f2 = copy.deepcopy(facts)
                g2 = ri.Graph()
                g2.index_version["CN"] = g2.canonical_version("CN", f2["decision_date"])
                if ri.apply_fault(fk, f2, g2) is None:
                    continue
                inj += 1
                out = ri.determine(f2, g2)
                if ri.sig(out) != ri.sig(clean_outputs[sid]):
                    mat += 1
                    if filtered_flags(f2, g2, out, clean, disabled):
                        det += 1
            per_class[fk] = dict(injected=inj, material=mat, detected=det)
        result[cfg] = dict(disabled=disabled, false_positives=fp, per_class=per_class,
                           totals=dict(injected=sum(v["injected"] for v in per_class.values()),
                                       material=sum(v["material"] for v in per_class.values()),
                                       detected=sum(v["detected"] for v in per_class.values())))
    return result


def report(res):
    print("=" * 92)
    print("LEAVE-ONE-INVARIANT-OUT ABLATION  (detections / material faults, 11 total)")
    print("=" * 92)
    print(f"{'configuration':22s}{'disabled':26s}{'detected':>10s}{'FP(clean)':>11s}")
    print("-" * 92)
    for cfg, d in res.items():
        print(f"{cfg:22s}{(','.join(d['disabled']) or '-'):26s}"
              f"{d['totals']['detected']:5d}/{d['totals']['material']:<4d}"
              f"{d['false_positives']:11d}")
    print("-" * 92)
    print("\nPer-class detections (material faults only):")
    hdr = f"{'class':24s}" + "".join(f"{c:>12s}" for c in res.keys())
    print(hdr)
    for fk in KINDS:
        line = f"{fk:24s}"
        for cfg in res:
            pc = res[cfg]["per_class"][fk]
            line += f"{pc['detected']:>5d}/{pc['material']:<6d}"
        print(line)
    print("\nInterpretation: a drop from the full-checker 9/11 identifies the")
    print("invariant(s) that detect the corresponding material fault instances.")


if __name__ == "__main__":
    res = experiment()
    report(res)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ablation_results.json")
    json.dump(res, open(out, "w"), indent=2)
    print(f"\nSaved: {out}")

"""
Independent fault probe for Paper_A (M5 / same-author-bias response).

Motivation: the five original fault classes (F1-F5) and the four invariants
(I1-I4) were authored by the same team, so detection may reflect alignment of
patched special cases rather than general conditions. This probe introduces
NEW fault types, not among F1-F5, defined from a reviewer's perspective, and
asks: do the four invariants flag them at all?

These are designer-authored probes, NOT a substitute for genuinely independent
external fault design. They are a first, reproducible stress test that any
reviewer can extend by editing apply_independent_fault().

Run:  python3 independent_fault_probe.py
Out:  independent_fault_probe.json
"""
import copy, json, os
import ri

NEW_FAULTS = ["G1_otype_flip", "G2_effective_window_shift",
              "G3_foreign_provision_cited", "G4_sens_threshold_shift"]


def apply_independent_fault(kind, facts, g: ri.Graph):
    """Apply a fault outside the original F1-F5 set. Return desc or None."""
    jur = facts["jurisdiction"]

    if kind == "G1_otype_flip":
        # Change the obligation TYPE of a cited provision from requirement to
        # permission: a grounding error that changes legal force, not a route.
        target = "CN-PIPL-2021-Art38" if jur == "CN" else "EU-GDPR-2016-Art44"
        if target not in g.provisions:
            return None
        g.provisions[target]["otype"] = "permission"
        return f"otype flipped to permission on {target}"

    if kind == "G2_effective_window_shift":
        # Push the in-force start of a cited provision past the decision date,
        # so the provision is stale at decision time but its tag is unchanged.
        date = facts.get("decision_date", "2026-11-01")
        target = "CN-2024-RegArt7" if jur == "CN" else "EU-GDPR-2016-Art46"
        if target not in g.provisions:
            return None
        g.provisions[target]["vfrom"] = "2030-01-01"
        return f"vfrom pushed to 2030 on {target} (stale at {date})"

    if kind == "G3_foreign_provision_cited":
        # Inject a provision from the other jurisdiction into the retrieved set
        # by mislabelling its jurisdiction field to match the case.
        target = "EU-GDPR-2016-Art46" if jur == "CN" else "CN-2024-RegArt7"
        if target not in g.provisions:
            return None
        g.provisions[target]["jurisdiction"] = jur  # forged provenance
        g.provisions[target]["tag"] = "forged_foreign"
        return f"{target} relabelled jurisdiction={jur}"

    if kind == "G4_sens_threshold_shift":
        # Move the sensitive-data assessment threshold while keeping the
        # canonical version tag intact (parameter-level corruption).
        if jur != "CN":
            return None
        g.params["CN"]["2024"]["sens_assess"] = 50_000
        return "2024 sens_assess rewritten to 50,000 (version tag unchanged)"

    return None


def main():
    clean = ri.Graph()
    clean_outputs = {}
    for sid, desc, facts in ri.SCENARIOS:
        g = ri.Graph()
        g.index_version["CN"] = g.canonical_version("CN", facts["decision_date"])
        clean_outputs[sid] = ri.determine(copy.deepcopy(facts), g)

    rows = []
    for fk in NEW_FAULTS:
        inj = mat = det_base = det_inv = 0
        missed = []
        for sid, desc, facts in ri.SCENARIOS:
            f2 = copy.deepcopy(facts)
            g2 = ri.Graph()
            g2.index_version["CN"] = g2.canonical_version("CN", f2["decision_date"])
            if apply_independent_fault(fk, f2, g2) is None:
                continue
            inj += 1
            out = ri.determine(f2, g2)
            is_mat = ri.sig(out) != ri.sig(clean_outputs[sid])
            b = ri.baseline_flags(f2, g2, out)
            c = ri.invariant_flags(f2, g2, out, clean)
            if is_mat:
                mat += 1
                if b: det_base += 1
                if c: det_inv += 1
                else: missed.append(sid)
        rows.append(dict(fault=fk, injected=inj, material=mat,
                         detected_baseline=det_base, detected_invariants=det_inv,
                         missed_material=missed))

    print("=" * 92)
    print("INDEPENDENT FAULT PROBE — faults outside the original F1-F5 design set")
    print("=" * 92)
    print(f"{'fault':34s}{'inj':>5s}{'mat':>5s}{'base':>7s}{'invar':>7s}  missed")
    print("-" * 92)
    for r in rows:
        print(f"{r['fault']:34s}{r['injected']:5d}{r['material']:5d}"
              f"{r['detected_baseline']:7d}{r['detected_invariants']:7d}  {r['missed_material']}")
    tot_mat = sum(r["material"] for r in rows)
    tot_det = sum(r["detected_invariants"] for r in rows)
    print("-" * 92)
    print(f"{'TOTAL':34s}{sum(r['injected'] for r in rows):5d}{tot_mat:5d}"
          f"{sum(r['detected_baseline'] for r in rows):7d}{tot_det:7d}")
    print("\nA high material rate with low invariant detection exposes blind spots")
    print("of the checker on faults it was not designed around.")

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "independent_fault_probe.json")
    json.dump(dict(rows=rows,
                   totals=dict(injected=sum(r["injected"] for r in rows),
                               material=tot_mat, detected_invariants=tot_det)),
              open(out, "w"), indent=2)
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()

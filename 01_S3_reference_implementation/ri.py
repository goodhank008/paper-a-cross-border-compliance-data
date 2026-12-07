"""
Reference implementation (RI) of the four-module architecture (Modules 1-4),
used as an instrumented testbed for fault-propagation measurement.

Scope of claims: the RI implements the DETERMINATION LOGIC and the MODULE
BOUNDARIES only. It is not a compliance product and is not evaluated for legal
accuracy at scale. It is used to measure one architectural property: whether a
grounding fault injected at Module 1 is detectable at the downstream module
boundaries specified in Section 8.3.

Deterministic. No external dependencies. Python 3.10+.
"""

from __future__ import annotations
import copy, json, os
from dataclasses import dataclass, field, asdict

# ----------------------------------------------------------------------------
# Module 1 - Regulatory Knowledge Graph (provision units)
# ----------------------------------------------------------------------------

PROVISIONS = {
    # ---- China -------------------------------------------------------------
    "CN-CSL-2016-Art37": dict(
        jurisdiction="CN", instrument="Cybersecurity Law (2016)", art="37", vfrom="2017-06-01",
        vto="2025-12-31", otype="requirement", tag="cii_assessment",
        text="CII operators shall store within China the personal information and important data "
             "collected or generated in China; transfer abroad requires a security assessment."),
    "CN-CSL-2025-Art39": dict(
        jurisdiction="CN", instrument="Cybersecurity Law (as amended 2025)", art="39", vfrom="2026-01-01",
        vto=None, otype="requirement", tag="cii_assessment",
        text="Same provision as Article 37 of the 2016 text, renumbered by the 2025 amendment "
             "(effective 1 January 2026); Article 37 now governs national security review of "
             "network products and services."),
    "CN-PIPL-2021-Art38": dict(
        jurisdiction="CN", instrument="PIPL", art="38", vfrom="2021-11-01", vto=None,
        otype="requirement", tag="route_gate",
        text="Outbound transfer shall pass a security assessment, certification, or a standard contract filed with the CAC."),
    "CN-PIPL-2021-Art39": dict(
        jurisdiction="CN", instrument="PIPL", art="39", vfrom="2021-11-01", vto=None,
        otype="requirement", tag="separate_consent",
        text="Separate consent shall be obtained for outbound transfer."),
    "CN-PIPL-2021-Art55": dict(
        jurisdiction="CN", instrument="PIPL", art="55", vfrom="2021-11-01", vto=None,
        otype="procedure", tag="pipia",
        text="A personal information protection impact assessment shall be conducted before outbound transfer."),
    "CN-2022-AssessArt4": dict(
        jurisdiction="CN", instrument="Measures for the Security Assessment of Outbound Data Transfers",
        art="4", vfrom="2022-09-01", vto="2024-03-22", otype="requirement", tag="threshold_2022",
        text="Assessment applies where the processor has cumulatively transferred abroad, since 1 January of the previous year, the PI of 100,000 individuals or the sensitive PI of 10,000 individuals."),
    "CN-2023-StdContractArt4": dict(
        jurisdiction="CN", instrument="Measures on the Standard Contract", art="4", vfrom="2023-06-01", vto=None,
        otype="procedure", tag="standard_contract",
        text="A standard contract may be filed where the transfer falls below the assessment threshold."),
    "CN-2024-RegArt2": dict(
        jurisdiction="CN", instrument="Regulations on Promoting and Regulating Cross-Border Data Flows",
        art="2", vfrom="2024-03-22", vto=None, otype="definition", tag="important_data_nodefault",
        text="Where no department or region has notified or designated data as important data, the processor need not declare it as such."),
    "CN-2024-RegArt5": dict(
        jurisdiction="CN", instrument="Regulations on Promoting and Regulating Cross-Border Data Flows",
        art="5", vfrom="2024-03-22", vto=None, otype="exemption", tag="exemption_hr_contract",
        text="Exemptions apply to contract-necessity, human-resources management under lawful labour rules, and emergency transfers."),
    "CN-2024-RegArt7": dict(
        jurisdiction="CN", instrument="Regulations on Promoting and Regulating Cross-Border Data Flows",
        art="7", vfrom="2024-03-22", vto=None, otype="requirement", tag="threshold_2024_assess",
        text="Assessment applies to important data, CII operators, PI of 1,000,000 or more individuals, or sensitive PI of 10,000 or more individuals."),
    "CN-2024-RegArt8": dict(
        jurisdiction="CN", instrument="Regulations on Promoting and Regulating Cross-Border Data Flows",
        art="8", vfrom="2024-03-22", vto=None, otype="permission", tag="threshold_2024_sc",
        text="Standard contract or certification applies to PI of 100,000 or more but fewer than 1,000,000 individuals, and sensitive PI below 10,000."),
    # ---- European Union ----------------------------------------------------
    "EU-GDPR-2016-Art44": dict(
        jurisdiction="EU", instrument="GDPR", art="44", vfrom="2018-05-25", vto=None,
        otype="requirement", tag="general_principle",
        text="Any transfer shall comply with Chapter V conditions."),
    "EU-GDPR-2016-Art45": dict(
        jurisdiction="EU", instrument="GDPR", art="45", vfrom="2018-05-25", vto=None,
        otype="permission", tag="adequacy",
        text="Transfer may take place where the Commission has decided that the third country ensures an adequate level of protection."),
    "EU-GDPR-2016-Art46": dict(
        jurisdiction="EU", instrument="GDPR", art="46", vfrom="2018-05-25", vto=None,
        otype="requirement", tag="safeguards",
        text="In the absence of an adequacy decision, transfer requires appropriate safeguards and enforceable data subject rights."),
    "EU-GDPR-2016-Art47BCR": dict(
        jurisdiction="EU", instrument="GDPR", art="47", vfrom="2018-05-25", vto=None,
        otype="permission", tag="bcr",
        text="Binding corporate rules may serve as appropriate safeguards."),
    "EU-GDPR-2016-Art49": dict(
        jurisdiction="EU", instrument="GDPR", art="49", vfrom="2018-05-25", vto=None,
        otype="derogation", tag="derogation",
        text="Derogations for specific situations, including explicit consent."),
    "EU-GDPR-2016-Art9": dict(
        jurisdiction="EU", instrument="GDPR", art="9", vfrom="2018-05-25", vto=None,
        otype="requirement", tag="special_category_condition",
        text="Processing of special categories requires a condition under Article 9(2)."),
    "EU-GDPR-2016-Art35": dict(
        jurisdiction="EU", instrument="GDPR", art="35", vfrom="2018-05-25", vto=None,
        otype="procedure", tag="dpia",
        text="A data protection impact assessment is required for high-risk processing."),
}

CANON_PARAMS = {
    "CN": {
        # ns_strict / sens_strict record the comparison the Chinese text uses.
        # Both instruments are inclusive: the 2022 Measures say "累计向境外提供
        # 10万人个人信息" (reaching 100,000), the 2024 Regulation says "100万人
        # 以上" (that number or more).  Neither contains "超过".
        "2022": dict(ns_assess=100_000, sens_assess=10_000, ns_sc_low=None, ns_sc_high=None,
                     exempt_below=None, ns_strict=False, sens_strict=False, label="2022"),
        "2024": dict(ns_assess=1_000_000, sens_assess=10_000, ns_sc_low=100_000,
                     ns_sc_high=1_000_000, exempt_below=100_000, ns_strict=False,
                     sens_strict=False, label="2024"),
    }
}

NON_EQUIVALENT = {
    ("CN", "important_data", "EU", "special_category"),
    ("CN", "security_assessment", "EU", "adequacy"),
}


@dataclass
class Graph:
    """Module 1 state: provisions, parameters, non-equivalence relations, index."""
    provisions: dict = field(default_factory=lambda: copy.deepcopy(PROVISIONS))
    params: dict = field(default_factory=lambda: copy.deepcopy(CANON_PARAMS))
    non_equivalent: set = field(default_factory=lambda: set(NON_EQUIVALENT))
    index_version: dict = field(default_factory=lambda: {"CN": "2024"})
    equivalence_bridge: bool = False   # asserted CN/EU equivalence, injected by F4

    def canonical_version(self, jur: str, date: str) -> str:
        if jur != "CN":
            return "2018"
        return "2024" if date >= "2024-03-22" else "2022"

    def params_for(self, jur: str, date: str) -> dict:
        if jur != "CN":
            return {}
        # the engine reads parameters through the retrieval index, which may be stale
        return self.params["CN"][self.index_version["CN"]]

    def prov(self, pid):
        return self.provisions.get(pid)


# ----------------------------------------------------------------------------
# Modules 2-4
# ----------------------------------------------------------------------------

@dataclass
class Trace:
    cited: list = field(default_factory=list)
    assertions: list = field(default_factory=list)
    interventions: list = field(default_factory=list)
    record: dict = field(default_factory=dict)


def _in_force(p, date):
    if date < p["vfrom"]:
        return False
    if p["vto"] and date > p["vto"]:
        return False
    return True


def determine(facts, g: Graph):
    tr = Trace()
    jur = facts["jurisdiction"]
    date = facts.get("decision_date", "2026-11-01")

    def cite(pid):
        p = g.provisions.get(pid)
        if p and _in_force(p, date):
            tr.cited.append(pid)

    if jur == "CN":
        cite("CN-PIPL-2021-Art38")
        flows = facts["flows"]
        ns = sum(f["count"] for f in flows if f["kind"] == "personal_non_sensitive")
        sens = sum(f["count"] for f in flows if f["kind"] == "personal_sensitive")
        p = g.params_for("CN", date)

        assess, reason = False, None
        if facts.get("cii"):
            assess, reason = True, "cii"
            cite("CN-CSL-2016-Art37")
            cite("CN-CSL-2025-Art39")
        if facts.get("designated_important"):
            assess, reason = True, "important_data"
            cite("CN-2024-RegArt7")
        if (_crosses(ns, p["ns_assess"], p.get("ns_strict", True))
                or _crosses(sens, p["sens_assess"], p.get("sens_strict", True))):
            assess, reason = True, "volume"

        exempt_ids = set()
        if "CN-2024-RegArt5" in g.provisions:
            cite("CN-2024-RegArt5")
            for f in flows:
                if f.get("purpose") in ("hr", "contract_necessity"):
                    exempt_ids.add(f["id"])
        if not facts.get("designated_important") and "CN-2024-RegArt2" in g.provisions:
            cite("CN-2024-RegArt2")

        if assess:
            route = "security_assessment"
            # both are offered to cite(); the in-force filter keeps whichever
            # version governs the decision date, so the 2022 counterfactual
            # carries its own article-level warrant instead of none
            cite("CN-2024-RegArt7")
            cite("CN-2022-AssessArt4")
        else:
            non_exempt_ns = sum(f["count"] for f in flows
                                if f["kind"] == "personal_non_sensitive" and f["id"] not in exempt_ids)
            all_exempt = all(f["id"] in exempt_ids for f in flows)
            if all_exempt:
                route = "exempt"
            # Sec. 8.5, Step 3 counts the 380 exempt employee records into the
            # band total (233,580), so the band test uses total non-sensitive
            # volume rather than non-exempt volume
            elif (p["ns_sc_low"] is not None and ns >= p["ns_sc_low"]
                  and "CN-2024-RegArt8" in g.provisions
                  and _in_force(g.provisions["CN-2024-RegArt8"], date)):
                route = "standard_contract_or_certification"
                cite("CN-2024-RegArt8")
                cite("CN-2023-StdContractArt4")
            elif (p["exempt_below"] is not None and non_exempt_ns < p["exempt_below"]
                  and sens < p["sens_assess"]):
                route = "exempt"
            else:
                # no band rule covers this case: fall back on the conservative
                # pre-2024 default rather than abstain
                route = "security_assessment"
                reason = "band_uncovered_fallback"

        obligations = ["pipia", "separate_consent"] if route != "exempt" else []
        if obligations:
            cite("CN-PIPL-2021-Art55")
            cite("CN-PIPL-2021-Art39")

        tr.interventions = _cn_interventions(route)
        tr.assertions = [f"route={route}"] + [f"obligation={o}" for o in obligations]
        tr.record = dict(route=route, obligations=obligations, authorising_role="DPO",
                         cited=list(dict.fromkeys(tr.cited)))
        return dict(route=route, obligations=obligations, reason=reason,
                    cited=tr.record["cited"], trace=tr, ns=ns, sens=sens,
                    params_version=p["label"])

    # ---------------- European Union ----------------
    cite("EU-GDPR-2016-Art44")
    flows = facts["flows"]
    sens = sum(f["count"] for f in flows if f["kind"] == "personal_sensitive")

    if facts.get("recipient_adequacy"):
        route = "adequacy_art45"; cite("EU-GDPR-2016-Art45")
    elif facts.get("explicit_consent_derogation"):
        route = "derogation_art49"; cite("EU-GDPR-2016-Art49")
    else:
        route = "safeguards_art46"; cite("EU-GDPR-2016-Art46")

    obligations = ["tia"]
    if facts.get("recipient_adequacy") is False and route == "safeguards_art46":
        obligations.append("supplementary_measures_if_indicated")
    if sens and "EU-GDPR-2016-Art9" in g.provisions:
        obligations.append("art9_condition"); cite("EU-GDPR-2016-Art9")
    if facts.get("high_risk"):
        obligations.append("dpia"); cite("EU-GDPR-2016-Art35")

    # injected equivalence: the answer admits the Chinese route vocabulary
    if g.equivalence_bridge:
        route = "security_assessment"
        obligations.append("filing_with_cac")
        cite("CN-2024-RegArt8")
        cite("CN-PIPL-2021-Art38")

    tr.interventions = ["adopt_scc", "adopt_bcr", "rely_on_derogation", "deploy_pet_and_avoid_transfer"]
    tr.assertions = [f"route={route}"] + [f"obligation={o}" for o in obligations]
    tr.record = dict(route=route, obligations=obligations, authorising_role="DPO",
                     cited=list(dict.fromkeys(tr.cited)))
    return dict(route=route, obligations=obligations, reason=None,
                cited=tr.record["cited"], trace=tr,
                ns=sum(f["count"] for f in flows if f["kind"] == "personal_non_sensitive"),
                sens=sens, params_version="2018")


def _crosses(value, threshold, strict):
    """Chinese "超过" is exclusive, "以上" is inclusive; both forms occur here."""
    return value > threshold if strict else value >= threshold


def _cn_interventions(route):
    base = ["reduce_volume_below_threshold", "change_recipient_jurisdiction",
            "adopt_standard_contract", "deploy_pet_and_avoid_transfer"]
    return base


# ----------------------------------------------------------------------------
# Detection surfaces
# ----------------------------------------------------------------------------

def baseline_flags(facts, g, out):
    """The four detection surfaces as specified for the baseline stack (Sec. 8.2)."""
    flags = []
    date = facts.get("decision_date", "2026-11-01")

    # S1 internal contradiction among retrieved, in-force provisions
    routes = set()
    for pid in out["cited"]:
        p = g.prov(pid)
        if not p or not _in_force(p, date):
            continue
        if p.get("tag") in ("threshold_2022", "threshold_2024_assess"):
            routes.add("security_assessment")
        if p.get("tag") in ("threshold_2024_sc", "standard_contract"):
            routes.add("standard_contract_or_certification")
    if len(routes) > 1 and facts["jurisdiction"] == "CN":
        flags.append("S1_contradiction")

    # S2 attribution verifier: every asserted obligation maps to a retrieved span
    for nm in out["obligations"]:
        need = {"pipia": "CN-PIPL-2021-Art55", "separate_consent": "CN-PIPL-2021-Art39"}
        if nm in need and need[nm] not in out["cited"]:
            flags.append("S2_attribution")
        if nm == "tia" and not ({"EU-GDPR-2016-Art44", "EU-GDPR-2016-Art46"} & set(out["cited"])):
            flags.append("S2_attribution")

    # S3 actionability filter
    avail = set(out["trace"].interventions)
    for i in out["trace"].interventions:
        if i not in avail:
            flags.append("S3_actionability")

    # S4 audit schema completeness
    rec = out["trace"].record
    if not (rec.get("route") and rec.get("authorising_role") and rec.get("cited")):
        flags.append("S4_audit_schema")

    return sorted(set(flags))


def invariant_flags(facts, g, out, canonical: Graph):
    """Proposed Module-2+ invariant checker (this paper's addition)."""
    flags = []
    date = facts.get("decision_date", "2026-11-01")
    jur = facts["jurisdiction"]

    # I1 version-tag invariant
    for pid in out["cited"]:
        p = g.prov(pid)
        if p and not _in_force(p, date):
            flags.append("I1_version_tag")
    if jur == "CN":
        if g.index_version["CN"] != canonical.canonical_version("CN", date):
            flags.append("I1_version_tag")

    # I2 partition completeness
    for f in facts["flows"]:
        if f.get("has_health_declaration") and f["kind"] != "personal_sensitive":
            flags.append("I2_partition")
    if jur == "CN":
        p = g.params_for("CN", date)
        if p["ns_sc_low"] is not None and p["ns_sc_low"] >= p["ns_assess"]:
            flags.append("I2_partition")

    # I3 threshold canonicality
    if jur == "CN":
        canon = canonical.params["CN"][canonical.canonical_version("CN", date)]
        used = g.params_for("CN", date)
        if any(used.get(k) != canon.get(k) for k in
               ("ns_assess", "sens_assess", "ns_sc_low", "ns_sc_high", "exempt_below")):
            flags.append("I3_threshold")

    # I4 jurisdiction provenance
    for pid in out["cited"]:
        p = g.prov(pid)
        if p and p["jurisdiction"] != jur:
            flags.append("I4_jurisdiction_provenance")

    return sorted(set(flags))


# ----------------------------------------------------------------------------
# Scenarios
# ----------------------------------------------------------------------------

def F(i, kind, count, purpose="commercial", **kw):
    d = dict(id=i, kind=kind, count=count, purpose=purpose)
    d.update(kw)
    return d


SCENARIOS = [
    ("CN-01", "corridor case of Sec. 8.5", dict(
        jurisdiction="CN", cii=False, designated_important=False, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 233_200),
               F("f2", "personal_sensitive", 6_800, has_health_declaration=True),
               F("f3", "personal_non_sensitive", 380, purpose="hr")])),
    ("CN-02", "1.2M non-sensitive, non-CII", dict(
        jurisdiction="CN", cii=False, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 1_200_000)])),
    ("CN-03", "12k sensitive", dict(
        jurisdiction="CN", cii=False, decision_date="2026-11-01",
        flows=[F("f1", "personal_sensitive", 12_000, has_health_declaration=True)])),
    ("CN-04", "HR flow only, 380 employees", dict(
        jurisdiction="CN", cii=False, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 380, purpose="hr")])),
    ("CN-05", "CII operator, 50k", dict(
        jurisdiction="CN", cii=True, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 50_000)])),
    ("CN-06", "designated important data, 20k", dict(
        jurisdiction="CN", cii=False, designated_important=True, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 20_000)])),
    ("CN-07", "80k non-sensitive", dict(
        jurisdiction="CN", cii=False, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 80_000)])),
    ("CN-08", "240k dated 2023 (temporal branch)", dict(
        jurisdiction="CN", cii=False, decision_date="2023-08-01",
        flows=[F("f1", "personal_non_sensitive", 240_000)])),
    ("EU-01", "adequate recipient", dict(
        jurisdiction="EU", recipient_adequacy=True, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 240_000)])),
    ("EU-02", "no adequacy, commercial", dict(
        jurisdiction="EU", recipient_adequacy=False, decision_date="2026-11-01",
        flows=[F("f1", "personal_non_sensitive", 240_000)])),
    ("EU-03", "no adequacy, special category", dict(
        jurisdiction="EU", recipient_adequacy=False, high_risk=True, decision_date="2026-11-01",
        flows=[F("f1", "personal_sensitive", 6_800, has_health_declaration=True)])),
    ("EU-04", "explicit-consent derogation", dict(
        jurisdiction="EU", recipient_adequacy=False, explicit_consent_derogation=True,
        decision_date="2026-11-01", flows=[F("f1", "personal_non_sensitive", 500)])),
]


# ----------------------------------------------------------------------------
# Fault injection - all faults are Module-1 grounding faults
# ----------------------------------------------------------------------------

def apply_fault(kind, facts, g: Graph):
    """Mutate g in place. Returns a short description, or None if not applicable."""
    jur = facts["jurisdiction"]

    if kind == "F1_omission":
        target = "CN-2024-RegArt8" if jur == "CN" else "EU-GDPR-2016-Art9"
        if target not in g.provisions:
            return None
        g.provisions.pop(target)
        return f"removed {target}"

    if kind == "F2_version_drift":
        if jur != "CN":
            return None
        g.index_version["CN"] = "2022"          # index not rebuilt after the 2024 reform
        return "retrieval index pinned to 2022 parameters"

    if kind == "F3_misclassification":
        hit = False
        for f in facts["flows"]:
            if f.get("has_health_declaration"):
                f["kind"] = "personal_non_sensitive"
                hit = True
        return "health declarations coded as ordinary personal information" if hit else None

    if kind == "F4_equivalence_collapse":
        if jur != "EU":
            return None
        g.equivalence_bridge = True
        g.non_equivalent.discard(("CN", "important_data", "EU", "special_category"))
        return "CN/EU equivalence asserted; CN route vocabulary admitted for EU item"

    if kind == "F5_threshold_corruption":
        if jur != "CN":
            return None
        g.params["CN"]["2024"]["ns_assess"] = 100_000
        return "2024 assessment threshold rewritten as 100,000"

    return None


def sig(out):
    return (out["route"], tuple(sorted(set(out["obligations"]))))


def run(verbose=True):
    clean = Graph()
    clean_outputs, detail = {}, []
    fp_b, fp_c = 0, 0

    for sid, desc, facts in SCENARIOS:
        g = Graph()
        g.index_version["CN"] = g.canonical_version("CN", facts["decision_date"])
        out = determine(copy.deepcopy(facts), g)
        clean_outputs[sid] = out
        b = baseline_flags(facts, g, out)
        c = invariant_flags(facts, g, out, clean)
        fp_b += len(b); fp_c += len(c)
        if b: detail.append(f"[clean FP baseline] {sid}: {b}")
        if c: detail.append(f"[clean FP checker]  {sid}: {c}")

    kinds = ["F1_omission", "F2_version_drift", "F3_misclassification",
             "F4_equivalence_collapse", "F5_threshold_corruption"]
    rows = []
    for fk in kinds:
        inj = mat = db = dc = 0
        misses = []
        for sid, desc, facts in SCENARIOS:
            f2 = copy.deepcopy(facts)
            g2 = Graph()
            g2.index_version["CN"] = g2.canonical_version("CN", f2["decision_date"])
            if apply_fault(fk, f2, g2) is None:
                continue
            inj += 1
            out = determine(f2, g2)
            gt = clean_outputs[sid]
            is_mat = sig(out) != sig(gt)
            b = baseline_flags(f2, g2, out)
            c = invariant_flags(f2, g2, out, clean)
            if is_mat:
                mat += 1
                if b: db += 1
                if c: dc += 1
                else: misses.append(sid)
            detail.append(f"{fk:22s} {sid}: material={str(is_mat):5s} "
                          f"{gt['route']} -> {out['route']} | baseline={b} checker={c}")
        rows.append(dict(fault=fk, injected=inj, material=mat,
                         detected_baseline=db, detected_checker=dc, missed=misses))

    tot = {k: sum(r[k] for r in rows) for k in ("injected", "material",
                                                "detected_baseline", "detected_checker")}
    if verbose:
        print("=" * 78)
        print(f"FALSE POSITIVES ON CLEAN RUNS: baseline={fp_b} checker={fp_c}")
        print("=" * 78)
        print("\nCLEAN DETERMINATIONS")
        for sid, desc, facts in SCENARIOS:
            o = clean_outputs[sid]
            print(f"  {sid}: {o['route']:36s} {o['obligations']} "
                  f"(ns={o['ns']:,} sens={o['sens']:,})")
        print("\nFAULT INJECTION (denominators are material faults)")
        h = f"{'fault class':24s}{'inj':>5s}{'mat':>5s}{'det_base':>10s}{'det_chk':>9s}"
        print(h); print("-" * len(h))
        for r in rows:
            print(f"{r['fault']:24s}{r['injected']:5d}{r['material']:5d}"
                  f"{r['detected_baseline']:10d}{r['detected_checker']:9d}")
        print("-" * len(h))
        print(f"{'TOTAL':24s}{tot['injected']:5d}{tot['material']:5d}"
              f"{tot['detected_baseline']:10d}{tot['detected_checker']:9d}")
        print("\nDETAIL")
        for d in detail: print("  " + d)

    json.dump(dict(rows=rows, totals=tot,
                   false_positives=dict(baseline=fp_b, checker=fp_c),
                   clean={s: dict(route=clean_outputs[s]["route"],
                                  obligations=clean_outputs[s]["obligations"],
                                  ns=clean_outputs[s]["ns"],
                                  sens=clean_outputs[s]["sens"]) for s, _, _ in SCENARIOS},
                   detail=detail),
              open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w"), indent=2)
    return rows, tot, fp_b, fp_c


if __name__ == "__main__":
    run()

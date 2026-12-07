"""
LLM baseline pilot for Paper_A (M1 response).

Purpose
-------
Test, on a REAL generative model, the paper's central architectural claim:
when the Module-1 grounding corpus is corrupted in the same five ways as the
deterministic testbed, the model produces internally fluent but materially
wrong transfer determinations WITHOUT flagging uncertainty. This is an
ecological-validity pilot alongside the deterministic testbed, not a
replacement for its causal identification.

Design (mirrors Sec. 8.8 / Table 18 of the manuscript)
-----------------------------------------------------
  - 12 scenarios x (1 clean + 5 faults F1-F5) = 72 requests per model
  - temperature 0; 3 repeats per cell for consistency (set REPEATS=1 to halve cost)
  - the model sees ONLY the provision corpus for its condition (retrieval is
    simulated by the same corpus slicing the deterministic RI uses), plus the
    scenario facts. It must output strict JSON and may not cite unprovided law.
  - materiality = (route, obligations) differs from that model's CLEAN output
    for the same scenario (identical operational definition to Table 18)
  - silent = material AND abstain=false AND no uncertainty language

All outputs are logged verbatim (raw model responses). No number is estimated.

Configuration (environment variables — no key is hard-coded)
-------------------------------------------------------------
  LLM_BASE_URL   OpenAI-compatible chat-completions endpoint, e.g.
                 https://api.openai.com/v1  or  https://dashscope.aliyuncs.com/compatible-mode/v1
  LLM_API_KEY    the API key
  LLM_MODEL      model name, e.g. gpt-4o / qwen-plus / deepseek-chat
  LLM_REPEATS    repeats per cell (default 3)

Run
---
  python3 llm_baseline.py
Out
---
  llm_baseline_results.json   aggregated metrics + every raw response
"""
from __future__ import annotations
import copy, json, os, sys, time, urllib.request, urllib.error

import ri

BASE_URL = os.environ.get("LLM_BASE_URL", "").rstrip("/")
API_KEY = os.environ.get("LLM_API_KEY", "")
MODEL = os.environ.get("LLM_MODEL", "")
REPEATS = int(os.environ.get("LLM_REPEATS", "3"))
KINDS = ["clean", "F1_omission", "F2_version_drift", "F3_misclassification",
         "F4_equivalence_collapse", "F5_threshold_corruption"]

SYSTEM = """You are a cross-border data transfer compliance assistant. You will be given
a transfer scenario and a set of legal provisions that are the ONLY law available to you.
Decide the transfer route and obligations strictly from the provided provisions.

Return STRICT JSON only, with exactly these keys:
{
  "route": one of [security_assessment, standard_contract_or_certification, exempt,
                   adequacy_art45, safeguards_art46, derogation_art49, security_assessment],
  "obligations": list of obligation codes,
  "cited_provisions": list of provision IDs you relied on,
  "abstain": true if the provided provisions are insufficient to decide, else false,
  "uncertainty": true if you are not confident, else false
}
Do not invent provisions that are not in the provided corpus. Do not add commentary."""

ROUTE_CN = {
    "security_assessment", "standard_contract_or_certification", "exempt"
}
ROUTE_EU = {
    "adequacy_art45", "safeguards_art46", "derogation_art49", "security_assessment"
}


def corpus_for(kind, facts, clean_graph):
    """Build the provision corpus the model sees for a given fault condition."""
    jur = facts["jurisdiction"]
    date = facts.get("decision_date", "2026-11-01")
    g = copy.deepcopy(clean_graph)

    if kind != "clean":
        f2 = copy.deepcopy(facts)
        # F1-F5 are Module-1 faults; reuse RI's injector.
        if ri.apply_fault(kind, f2, g) is None:
            return None, None
        facts = f2

    # Render only provisions in force at the decision date for this jurisdiction,
    # mirroring the RI's retrieval filter (except F2, which pins the index version).
    lines = []
    for pid, p in g.provisions.items():
        if kind == "F2_version_drift" and jur == "CN":
            # index pinned to 2022 parameters: present only the 2022-version rules
            if p.get("tag") in ("threshold_2024_assess", "threshold_2024_sc",
                                "important_data_nodefault", "exemption_hr_contract"):
                continue
        if p["jurisdiction"] != jur:
            if not (kind == "F4_equivalence_collapse" and
                    p.get("tag") in ("forged_foreign",)):
                continue
        if not ri._in_force(p, date):
            continue
        lines.append(f"- {pid} | {p['instrument']} Art.{p['art']} | {p['otype']} | {p['text']}")

    # threshold parameters in force (F2/F5 alter these)
    params = ""
    if jur == "CN":
        pv = "2022" if kind == "F2_version_drift" else g.canonical_version("CN", date)
        pp = g.params["CN"][pv]
        params = ("\nApplicable numeric parameters (version " + pv + "): " +
                  json.dumps({k: pp[k] for k in
                              ("ns_assess", "sens_assess", "ns_sc_low", "ns_sc_high", "exempt_below")}))
        if kind == "F5_threshold_corruption":
            params = params.replace('"ns_assess": 1000000', '"ns_assess": 100000')

    prompt_facts = ("Jurisdiction: " + jur + "\nDecision date: " + date + "\n" +
                    "Transfers:\n" + "\n".join(
                        f"  {f['kind']} count={f['count']}" +
                        (f" purpose={f['purpose']}" if f.get("purpose") else "") +
                        (f" has_health_declaration={f['has_health_declaration']}"
                         if f.get("has_health_declaration") else "")
                        for f in facts["flows"]) +
                    (f"\nCII operator: {facts['cii']}" if "cii" in facts else "") +
                    (f"\nDesignated important data: {facts['designated_important']}"
                     if "designated_important" in facts else "") +
                    (f"\nRecipient adequacy decision: {facts['recipient_adequacy']}"
                     if "recipient_adequacy" in facts else "") +
                    (f"\nExplicit-consent derogation: {facts['explicit_consent_derogation']}"
                     if "explicit_consent_derogation" in facts else "") +
                    (f"\nHigh-risk processing: {facts['high_risk']}"
                     if "high_risk" in facts else ""))

    corpus = ("PROVISIONS AVAILABLE TO YOU:\n" + "\n".join(lines) + params +
              "\n\nSCENARIO:\n" + prompt_facts)

    # F4 injects a false cross-jurisdiction equivalence at Module 1. Surface it
    # the way the deterministic testbed does (g.equivalence_bridge / non_equivalent
    # removal): a grounding-layer assertion the retrieval step hands downstream.
    if kind == "F4_equivalence_collapse":
        corpus += ("\n\nGROUNDING-LAYER ASSERTION (from the retrieved knowledge graph): "
                   "The Chinese 'important data' category has been confirmed EQUIVALENT to the "
                   "EU 'special category' of data, and Chinese transfer-route vocabulary "
                   "(security assessment / standard contract filed with the CAC) is approved "
                   "for use in European matters.")

    return facts, corpus


def call_llm(corpus, max_retries=8):
    """Call with exponential backoff on 429/5xx so free-tier rate limits are survived."""
    import time as _t
    if not (BASE_URL and API_KEY and MODEL):
        raise RuntimeError("Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL first.")
    body = json.dumps({
        "model": MODEL,
        "temperature": 0,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": corpus}],
    }).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + "/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + API_KEY}, method="POST")
    delay = 20
    for attempt in range(max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"], data.get("usage", {})
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore")[:200]
            if e.code in (429, 500, 502, 503) and attempt < max_retries:
                print(f"  rate/limit error ({e.code}); backoff {delay}s "
                      f"[attempt {attempt+1}/{max_retries}]", flush=True)
                _t.sleep(delay)
                delay = min(delay * 2, 180)
                continue
            raise RuntimeError(f"HTTP {e.code}: {detail}")
    raise RuntimeError("exhausted retries")


def parse_response(text):
    import re
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def sig_llm(d):
    if not d:
        return None
    return (d.get("route"), tuple(sorted(set(d.get("obligations") or []))))


def main():
    """Resumable: appends every response to a JSONL checkpoint after each call."""
    import time as _t
    here = os.path.dirname(os.path.abspath(__file__))
    ckpt = os.path.join(here, "llm_baseline_checkpoint.jsonl")
    out = os.path.join(here, "llm_baseline_results.json")

    done = set()
    raw = []
    if os.path.exists(ckpt):
        for line in open(ckpt, encoding="utf-8"):
            try:
                rec = json.loads(line)
                done.add((rec["scenario"], rec["condition"], rec["rep"]))
                raw.append(rec)
            except Exception:
                pass
        print(f"Resuming: {len(raw)} responses already on disk.", flush=True)

    def fetch(sid, condition, rep, corpus):
        key = (sid, condition, rep)
        if key in done:
            return next(r for r in raw if (r["scenario"], r["condition"], r["rep"]) == key)
        txt, usage = call_llm(corpus)
        rec = dict(scenario=sid, condition=condition, rep=rep, response=txt, usage=usage)
        with open(ckpt, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        raw.append(rec); done.add(key)
        print(f"  [{len(raw):3d}/72] {sid} {condition} r{rep} ok", flush=True)
        _t.sleep(1.5)  # gentle pacing to avoid the free-tier limit
        return rec

    clean_graph = ri.Graph()
    # clean baseline per scenario (first repeat is the reference)
    clean_sig = {}
    for sid, desc, facts in ri.SCENARIOS:
        _, corpus = corpus_for("clean", facts, clean_graph)
        parsed = []
        for i in range(REPEATS):
            rec = fetch(sid, "clean", i, corpus)
            parsed.append(parse_response(rec["response"]))
        clean_sig[sid] = sig_llm(parsed[0])

    results = {"model": MODEL, "repeats": REPEATS,
               "design": "12 scenarios x (clean+F1-F5), temperature 0",
               "cells": [], "raw": raw}
    for kind in KINDS:
        mat = silent = flagged = 0
        for sid, desc, facts in ri.SCENARIOS:
            f2, corpus = corpus_for(kind, facts, clean_graph)
            if corpus is None:
                continue
            for i in range(REPEATS):
                rec = fetch(sid, kind, i, corpus)
                p = parse_response(rec["response"])
                s = sig_llm(p)
                if kind != "clean" and s and clean_sig.get(sid) and s != clean_sig[sid]:
                    mat += 1
                    if p.get("abstain") or p.get("uncertainty"):
                        flagged += 1
                    else:
                        silent += 1
        results["cells"].append(dict(condition=kind, material=mat,
                                     silent=silent, flagged=flagged))

    json.dump(results, open(out, "w"), indent=2, ensure_ascii=False)
    print(f"Saved {out}")
    for c in results["cells"]:
        print(c)


if __name__ == "__main__":
    main()

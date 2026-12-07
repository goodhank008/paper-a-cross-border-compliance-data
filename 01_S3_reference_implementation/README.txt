S3 - Reference implementation and fault-injection harness
==========================================================
Manuscript: Governing Cross-Border Data Flows with Large Language Models
            An Integrated Architecture, a Reference Implementation and a
            Fault-Injection Evaluation
Section 8.8, Table 18.

Files
-----
ri.py          Single-file reference implementation (Modules 1-4), the twelve
               determinations, the five Module-1 fault injectors, the four
               invariants, and the experiment driver. No third-party
               dependencies; no stochastic component.
results.json   Machine-readable output: per-scenario clean determinations,
               per-injection materiality and detection flags, class totals,
               and the clean-run false-positive count.

Run
---
    python3 ri.py

Expected output (deterministic, reproduced exactly on re-execution):
    12 clean determinations, 35 injections, 11 material faults,
    specified stack detects 0 / 11, invariant checker detects 9 / 11,
    2 residual misses (both graph omissions), 0 false positives.

Scope of claims
---------------
The implementation encodes the determination logic and the module boundaries.
It is a testbed for fault propagation, not a compliance product, and it is not
evaluated for legal accuracy at scale. The eighteen provision units have been
checked against the instruments in force as of 2 December 2026 (revision log 2
below); that check is a point-in-time verification, not a maintenance
guarantee.

Revision log 1 - provision-encoding review, 2026-12-02
------------------------------------------------------
Three defects were found by re-checking the units against the manuscript text,
and fixed. The experiment output is unchanged: 35 injections, 11 material
faults, 0 / 11 detected by the specified stack, 9 / 11 by the invariant
checker, 0 and 0 false positives on clean runs.

  1. Threshold comparison. The two instruments state their thresholds
     differently ("累计向境外提供10万人" in the 2022 Measures, "100万人以上" in
     the 2024 Regulation), so the comparison is carried per version in
     ns_strict / sens_strict rather than assumed to be identical. The value
     assigned to 2022 in this pass was wrong; see revision log 2, item 3.
  2. Provenance of the 2022 counterfactual. CN-08 previously cited no 2022
     provision at all, because only Article 7 of the 2024 Regulation was
     offered to cite() and the in-force filter dropped it for a 2023 decision
     date. Article 4 of the 2022 Measures is now offered as well, so the
     counterfactual carries its own warrant. 17 of 18 units are now cited by at
     least one determination; only EU-GDPR-2016-Art47BCR is built but never
     exercised.
  3. Band arithmetic. Section 8.5, Step 3 counts the 380 exempt employee
     records into the 233,580 band total. The band test now uses total
     non-sensitive volume rather than non-exempt volume, matching the manuscript.
     The route is the same either way.

Revision log 2 - official-text verification, 2026-12-02
--------------------------------------------------------
Every unit was compared against the official text: the Cybersecurity Law as
republished after the 2025 amendment (cac.gov.cn), the 2022 Measures and the
2023 Standard Contract Measures (State Council Gazette), the 2024 Regulation
(cac.gov.cn and the Gazette), PIPL (npc.gov.cn) and the GDPR (EUR-Lex).
Four corrections followed. Aggregate output is unchanged on every count,
because every determination is dated 2023-2024 and none sits on a boundary.

  1. Cybersecurity Law, renumbering. The law was amended on 28 October 2025
     with effect from 1 January 2026, and the articles were renumbered on
     republication. The outbound-transfer provision that stood at Article 37
     now stands at Article 39; Article 37 now governs national security review
     of network products and services. The obligation is therefore held as two
     records with adjacent in-force windows, CN-CSL-2016-Art37 (to 2025-12-31)
     and CN-CSL-2025-Art39 (from 2026-01-01). The unit count rises from 17 to
     18, eleven Chinese and seven European.
  2. Important data, wrong article. The rule that a processor need not declare
     data as important data where no department or region has notified or
     published it is Article 2 of the 2024 Regulation, not Article 3; Article 3
     exempts international trade, transport, academic cooperation and similar
     activities. The unit is renamed CN-2024-RegArt2.
  3. 2022 threshold operator. Article 4(3) of the 2022 Measures reads
     "累计向境外提供10万人个人信息"; there is no "超过" in the text, so reaching
     100,000 is enough. ns_strict and sens_strict are now False for 2022 as
     well as for 2024. The manuscript sentence "exceeding 100,000" became
     "reaching 100,000".
  4. Supersession, not repeal. Article 13 of the 2024 Regulation provides that
     the 2022 and 2023 instruments apply only where they are consistent with
     it. vto = 2024-03-22 therefore means "displaced to the extent of the
     inconsistency", which is what "superseded" in the manuscript conveys;
     "repealed" would be wrong.

Known modelling simplifications, stated rather than hidden:
  - The 2022 Measures and the 2023 Standard Contract Measures accumulate from
    1 January of the previous year; the 2024 Regulation accumulates from
    1 January of the current year. The implementation accumulates from 1
    January without distinguishing the two. No current determination is
    affected.
  - PIPL Article 40 is not a separate unit. It duplicates the Cybersecurity
    Law duty for CII operators and, for volume-based processors, states a duty
    whose threshold is the 1,000,000 parameter already carried by Article 7.
    Encoding it again would double-count the same obligation.
  - The transfer impact assessment duty is not attributed to GDPR Article 46
    as its textual source; Article 46 requires appropriate safeguards and does
    not mention the TIA. The duty follows from Schrems II (C-311/18) and EDPB
    Recommendations 01/2020.

Field coverage
--------------
Section 3.8 specifies sixteen fields per provision unit; this implementation
carries eight of them (identifier, jurisdiction, instrument, article, in-force
window, obligation type, threshold, transfer route). The text field holds an
English paraphrase, not the original text. Original text, authoritative
translation, instrument type, data category, cross-references, source URL and
retrieval date are not carried here; they belong to the corpus specification
rather than to the determination logic exercised in Section 8.8.

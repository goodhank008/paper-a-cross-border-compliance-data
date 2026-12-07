# Data Package — Silent Failure Propagation in LLM-Oriented Cross-Border Data Compliance

Companion data to the manuscript submitted to *Artificial Intelligence and Law* (Springer),
"Silent Failure Propagation in LLM-Oriented Cross-Border Data Compliance: An Integrated
Architecture and Fault-Injection Evaluation".

All quantitative readings reported in the manuscript were produced by executing the
scripts in this package. None is estimated. Every run is deterministic where the script
is deterministic; the single LLM pilot records its raw responses verbatim. The provision
inventory was checked against official texts in force as of 2 December 2026 (see the
revision log in `01_S3_reference_implementation/README.txt`).

Repository: https://github.com/goodhank008/paper-a-cross-border-compliance-data
Archived and published on Zenodo: https://zenodo.org/records/24919921
Permanent DOI: 10.5281/zenodo.24919921 (CC BY 4.0; archived 7 December 2026).
Please cite the Zenodo DOI rather than the GitHub repository URL.

## Contents

### 01_S3_reference_implementation/ — Supplementary Material S3
- `ri.py` — single-file deterministic reference implementation of Modules 1–4: 18
  provision units (11 Chinese, 7 European), twelve determinations, five Module-1 fault
  injectors (F1–F5), four invariants (I1–I4) and the experiment driver. No third-party
  dependencies; no stochastic component.
- `results.json` — machine-readable output: twelve clean determinations, per-injection
  materiality and detection flags, class totals, and clean-run false-positive counts.
- `README.txt` — scope of claims, run instructions, two revision logs recording the
  official-text verification of the eighteen units, and declared modelling simplifications.

Reproduce: `cd 01_S3_reference_implementation && python3 ri.py`
Expected: 35 injections, 11 material faults, specified stack 0/11, invariant checker
9/11, two residual F1 omissions, zero flags on twelve clean runs.

### 02_ablation/ — Invariant ablation (Table 19) and independent fault probe
- `ablation_leave_one_out.py` — imports `ri.py` unchanged and re-runs the 35 injections
  with exactly one invariant disabled at a time.
- `ablation_results.json` — detections per configuration: full 9/11; w/o I1 9/11;
  w/o I2 7/11; w/o I3 9/11; w/o I4 5/11; zero clean-run flags in every configuration.
- `independent_fault_probe.py` — four fault types outside the original F1–F5 design set,
  used to probe checker blind spots (designer-authored, not a substitute for genuinely
  independent external fault design).
- `independent_fault_probe.json` — per-fault injection, materiality and detection counts.

### 03_llm_pilot/ — LLM baseline pilot (Table 20)
- `llm_baseline.py` — runs the twelve scenarios and fault conditions on a generative
  model through an OpenAI-compatible chat-completions endpoint. Endpoint, key and model
  are supplied through environment variables (`LLM_BASE_URL`, `LLM_API_KEY`,
  `LLM_MODEL`); no credential is stored in the file. Deterministic sampling
  (`temperature=0`).
- `llm_baseline_checkpoint.jsonl` — 47 verbatim model responses, one JSON line per call.
- `llm_baseline_results.json` — aggregated results. Under the route-only criterion six
  injections changed the determined route and all six were silent (no abstention, no
  uncertainty flag). The alternative route-plus-obligation criterion is reported as a
  sensitivity check only, because obligation strings are free text and not normalised.

Model used: `agnes-3.0-flash`, accessed 7 December 2026. The pilot is a single-model,
single-call-per-cell ecological-validity check with simulated retrieval, not an estimate
of prevalence across models or prompts.

### 04_literature_mapping/ — Bounded literature mapping (Table 11)
- `Supplementary_S1_core_synthesis_set_242.csv` — 242-study core synthesis set with
  stream assignments and search provenance.
- `Supplementary_S2_contextual_evidence_set_202.csv` — 202-study contextual evidence set.

The screening and corpus-development results of this mapping informed the design and are
not treated as validation of the implementation.

## Encoding

CSV files are UTF-8 with BOM (utf-8-sig). JSON and JSONL files are UTF-8.

## Generative-AI use statement

Generative AI tools were used for language editing and for the single-model pilot
reported in `03_llm_pilot/`. All analytical decisions, fault definitions, invariant
specifications and interpretations were made by the author.

## Citation

He, J. (2026). Silent Failure Propagation in LLM-Oriented Cross-Border Data Compliance
(Data package). ScienceDB [DOI to be added at proof stage].

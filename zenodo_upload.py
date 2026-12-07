"""
Upload the Paper_A data package to Zenodo and mint a real DOI.

Requirements
------------
  - A Zenodo personal access token with scopes: deposit:write, deposit:actions
  - Set env var ZENODO_TOKEN=<your token>
  - Network: this machine's DNS resolves zenodo.org to 0.0.0.0. The script
    therefore pins a known-good CERN IP via --resolve-equivalent URL rewriting
    (requests to https://188.185.40.132 with Host/SNI handled by curl below).
    If your DNS is fixed, set ZENODO_BASE=https://zenodo.org/api.

Run
---
  ZENODO_TOKEN=xxxx python3 zenodo_upload.py

Flow
----
  1. create a deposition (draft record) with full metadata
  2. upload Paper_A_Data_Package_20261207.zip as the file
  3. publish the deposition  ->  Zenodo mints the DOI
  4. print the record URL and DOI

No number is pre-filled: the DOI is read from Zenodo's actual response.
"""
import json, os, subprocess, sys, tempfile

TOKEN = os.environ.get("ZENODO_TOKEN", "")
if not TOKEN:
    sys.exit("Set ZENODO_TOKEN first (Zenodo > Settings > Applications > New token, scopes deposit:write + deposit:actions).")

# Work around the polluted local DNS by pinning a known-good Zenodo IP.
IP = os.environ.get("ZENODO_IP", "188.185.40.132")
BASE = f"https://{IP}/api"
HOST_HEADER = "zenodo.org"

ZIP = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "Paper_A_Data_Package_20261207.zip")
ZIP = os.path.abspath(ZIP)
if not os.path.exists(ZIP):
    sys.exit(f"ZIP not found: {ZIP}")

METADATA = {
    "metadata": {
        "title": "Silent Failure Propagation in LLM-Oriented Cross-Border Data Compliance: Data Package",
        "creators": [{"name": "He, Jinkui", "affiliation": "Yunnan Technology and Business University"}],
        "description": (
            "Companion data to the manuscript submitted to Artificial Intelligence and Law (Springer), "
            "'Silent Failure Propagation in LLM-Oriented Cross-Border Data Compliance: An Integrated "
            "Architecture and Fault-Injection Evaluation'. The package contains: (1) the deterministic "
            "reference implementation (18 provision units, 12 scenarios, five Module-1 fault injectors, "
            "four invariants) with machine-readable results; (2) a leave-one-invariant-out ablation and "
            "an independent fault probe; (3) an LLM baseline pilot with 47 verbatim model responses; "
            "(4) a bounded literature mapping (S1 core synthesis set of 242 studies, S2 contextual "
            "evidence set of 202 studies). All quantitative readings in the manuscript were produced "
            "by executing the released scripts. SHA256 checksums are included. Repository: "
            "https://github.com/goodhank008/paper-a-cross-border-compliance-data"
        ),
        "keywords": ["legal AI", "grounding", "fault injection", "regulatory knowledge graphs",
                     "cross-border compliance", "large language models"],
        "license": "cc-by-4.0",
        "access_right": "open",
        "upload_type": "dataset",
        "publication_date": "2026-12-07",
        "related_identifiers": [{
            "identifier": "https://github.com/goodhank008/paper-a-cross-border-compliance-data",
            "relation": "isSupplementTo", "scheme": "url"
        }],
        "notes": "Generative AI was used for language editing and for the single-model LLM pilot; all analytical decisions were made by the author.",
    }
}


def call(method, path, data=None, files=None, headers=None):
    url = BASE + path
    hdr = ["Authorization: Bearer " + TOKEN, "Host: " + HOST_HEADER]
    if headers:
        hdr += headers
    cmd = ["curl", "-sS", "-m", "180", "-X", method, url, "-H", hdr[0], "-H", hdr[1]]
    if data is not None:
        cmd += ["-H", "Content-Type: application/json", "--data-binary", json.dumps(data)]
    if files:
        for f in files:
            cmd += ["-F", f]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"curl failed: {r.stderr[:300]}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        sys.exit(f"non-JSON response: {r.stdout[:500]}")


def main():
    # Zenodo API rejects a foreign Host header on some endpoints; try clean DNS first.
    global BASE, HOST_HEADER
    test = subprocess.run(["curl", "-sS", "-m", "10", "-o", "/dev/null",
                           "-w", "%{http_code}", "https://zenodo.org/api/records"],
                          capture_output=True, text=True)
    if test.stdout.strip() == "200":
        BASE = "https://zenodo.org/api"
        HOST_HEADER = None
        print("Using clean DNS for zenodo.org")
    else:
        print(f"Using pinned IP {IP} (local DNS polluted)")

    dep = call("POST", "/deposit/depositions", data={})
    if "id" not in dep:
        sys.exit(f"create deposition failed: {str(dep)[:400]}")
    dep_id = dep["id"]
    print(f"Created draft deposition id={dep_id}")

    updated = call("PUT", f"/deposit/depositions/{dep_id}", data=METADATA)
    print("Metadata set.")

    bucket = updated.get("links", {}).get("bucket") or dep.get("links", {}).get("bucket")
    if bucket:
        # bucket upload (new API): PUT /api/files/<bucket>/<filename>
        if bucket.startswith("https://"):
            up = bucket.replace("https://zenodo.org", BASE.replace("/api", ""))
        else:
            up = BASE.replace("/api", "") + bucket
        fname = os.path.basename(ZIP)
        cmd = ["curl", "-sS", "-m", "300", "-X", "PUT", up + "/" + fname,
               "-H", "Authorization: Bearer " + TOKEN,
               "--data-binary", "@" + ZIP]
        if HOST_HEADER:
            cmd += ["-H", "Host: " + HOST_HEADER]
        r = subprocess.run(cmd, capture_output=True, text=True)
        print("Bucket upload:", r.stdout[:200] if r.stdout else "done")
    else:
        call("POST", f"/deposit/depositions/{dep_id}/files",
             files=[f"file=@{ZIP};filename=Paper_A_Data_Package_20261207.zip"])
        print("Legacy file upload done.")

    published = call("POST", f"/deposit/depositions/{dep_id}/actions/publish", data={})
    doi = published.get("doi")
    rec = published.get("links", {}).get("html", f"https://zenodo.org/records/{dep_id}")
    print("\n=== PUBLISHED ===")
    print("DOI:", doi or "(not returned; check record)")
    print("Record:", rec)

    with open(os.path.join(os.path.dirname(ZIP), "zenodo_deposition.json"), "w") as f:
        json.dump(published, f, indent=2)


if __name__ == "__main__":
    main()

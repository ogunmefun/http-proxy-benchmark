# COSC 410 final project

Start with **cosc 410 final project report.pdf**: six pages, first person, with a 12-point Times New Roman body. The separate annotated evidence PDF is an appendix.

## Deliverables

- `benchmark_proxy.py`: self-contained local Python program for all four experiments.
- `data/`: original 2,500 HTTP measurements, summary JSON, serialized request example, and original quick SVG charts.
- `plots/`: final cache distribution, throughput/latency, and filter lookup charts in PNG/SVG; header-byte CSV.
- `cosc 410 final project report.pdf`: analysis, delay formulas, bottlenecks, limitations, and recommendations.
- `proxy_capture.pcapng`: preserved 2,100-frame raw capture.
- `COSC410 Wireshark Annotated Evidence.pdf`: corrected frame annotations and reproducible display filters.
- `traffic/wireshark/`: five actual Wireshark screenshots, for frames 590, 595, 2031, 2033, and 2035.
- `traffic/`: curl transcripts and recorded functional checks.
- `verify_deliverables.py`, `VERIFICATION.txt`, and `manifest.sha256`: reproducible consistency checks and final audit.

## Run locally

Install Python 3.10 or newer. Open PowerShell in the extracted project folder and run:

```powershell
python benchmark_proxy.py --self-test
python verify_deliverables.py
python benchmark_proxy.py
```

The benchmark needs only the standard library. It starts local servers, executes all four experiments, writes new results to `benchmark_results/`, and stops the servers. The submitted `data/` snapshot remains unchanged. Do not use Python's `-O` option for the assertion-based verifier.

Optional figure regeneration requires matplotlib:

```powershell
python -m pip install matplotlib
python plot_results.py
```

`python collect_traffic.py` requires curl and replaces the local curl transcripts with new observations. Run it in a working copy if preserving the submitted manifest. `python benchmark_proxy.py --serve` starts origin port 8000, threaded proxy 8888, and serial proxy 8889; Ctrl+C stops them. Optional `--filters filters.txt` loads one exact keyword token per line. Only HTTP GET to the local origin is supported.

## Inspect the packet evidence

Open `proxy_capture.pcapng` in Wireshark. Use `frame.number == 590` for the client request, 595 for forwarding, and 2031/2033/2035 for blocking. Frame 147 is a direct-origin request and is not the original proxy request. The evidence PDF explains the expected fields. Screenshot paths are all under `traffic/wireshark/`.

## Provenance and interpretation

The preserved performance run used Python 3.12.14 on Windows 11. The separately collected packet capture reports Python 3.14.10. The byte-overhead table models explicitly serialized HTTP request bytes, excluding automatically added headers and lower-layer overhead. The digest is public-input experimental metadata, not secure authentication. Filtering compares exact keyword membership, not arbitrary URL substrings. The report states the single-machine and single-run limitations.

The text transcripts retain their previously disclosed experimental-value redactions; the raw packet capture and partner screenshots are unchanged. See `PUBLICATION_NOTE.txt`. The original measured CSV/JSON files were not replaced during finalization.

## Submission package

Use the final local `cosc 410 final project.zip`, or GitHub's **Code > Download ZIP** after the final changes are merged. The repository contains individual deliverables; the outdated embedded ZIP has been removed to prevent submission of stale files. Extract the archive, open the project folder, and run `python verify_deliverables.py`. A GitHub download may name its top-level folder differently; the checker uses its own location.

The SHA-256 manifest covers all submission files except itself and ZIP containers. Generated `__pycache__` directories are ignored. Rerunning a script that changes evidence or plots will correctly cause an integrity mismatch against the frozen submission manifest.

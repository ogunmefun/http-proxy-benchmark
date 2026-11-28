COSC 410 FINAL PROJECT

Start with "cosc 410 final project report.pdf" (six pages, first person,
12-point Times New Roman body). Review DELIVERABLES_CHECKLIST.txt before
submission: a genuine annotated Wireshark packet capture is still missing.

CONTENTS
benchmark_proxy.py             Self-contained local benchmark program
data/measurements.csv           2,500 saved HTTP measurements from the user's run
data/summary.json               Statistics for all four experiments
data/traffic.txt                Serialized example from the benchmark run
plots/                         PNG and SVG charts plus header-byte comparison CSV
traffic/                       Actual later curl transcripts and verification
plot_results.py                Regenerates the final charts from saved data
collect_traffic.py              Repeats the local curl verification
verify_deliverables.py          Checks data consistency and expected files
manifest.sha256                SHA-256 integrity hashes for package files

RUN WITH PYTHON 3.10 OR NEWER
Open a terminal in the extracted project folder:

python benchmark_proxy.py --self-test
python benchmark_proxy.py

The benchmark needs no third-party Python packages. It starts its own local
servers, runs all four experiments, then stops the servers. Rerun results
go to benchmark_results/, preserving the submitted data/ snapshot.

REGENERATE FIGURES
python -m pip install matplotlib
python plot_results.py

REPEAT LIVE TRAFFIC CHECKS (curl must be installed)
python collect_traffic.py

CHECK THE SUBMITTED DATA
python verify_deliverables.py

MANUAL SERVER MODE
python benchmark_proxy.py --serve
Origin 127.0.0.1:8000; threaded proxy 8888; serial proxy 8889.
Ctrl+C stops the servers. The proxy supports only HTTP GET to its own origin.
An optional --filters filters.txt reads exact keyword tokens, one per line.

Data provenance: the report uses the preserved data/ snapshot, not the earlier
development run. Later curl checks use their own temporary ports and do not
replace the timing results. Original quick SVG charts are retained in data/;
the final publication charts are in plots/.

The header byte comparison is an explicit HTTP serialization model. It is
not a packet capture and excludes automatically inserted client headers and
lower-layer overhead. The injected digest is experimental metadata, not secure
authentication. Filter comparisons use exact token membership, not substrings.

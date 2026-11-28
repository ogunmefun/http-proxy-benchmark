COSC 410 FINAL PROJECT

Start with "cosc 410 final project report.pdf" (six pages, first person).
Review DELIVERABLES_CHECKLIST.txt before submission.

CONTENTS
benchmark_proxy.py                         Self-contained local benchmark program
data/measurements.csv                      2,500 saved HTTP measurements from the performance run
data/summary.json                          Statistics for all four experiments
data/traffic.txt                           Serialized example from the benchmark run
plots/                                     PNG/SVG charts plus header-byte comparison CSV
traffic/                                   Live curl verification
traffic/wireshark/                         Packet extracts + actual Wireshark GUI screenshots
proxy_capture.pcapng                       Loopback packet capture from the verification run
COSC410 Wireshark Annotated Evidence.png   Corrected annotated capture summary
plot_results.py                            Regenerates final charts from saved data
collect_traffic.py                         Repeats the local curl verification
verify_deliverables.py                     Checks data consistency, capture evidence, and expected files
manifest.sha256                            Existing manifest; final regeneration is handled separately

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

CHECK THE SUBMITTED DATA AND CAPTURE
python verify_deliverables.py

MANUAL SERVER MODE
python benchmark_proxy.py --serve
Origin 127.0.0.1:8000; threaded proxy 8888; serial proxy 8889.
Ctrl+C stops the servers. The proxy supports only HTTP GET to its own origin.
An optional --filters filters.txt reads exact keyword tokens, one per line.

DATA AND CAPTURE PROVENANCE
The preserved performance benchmark used Python 3.12.14. Its numerical sources
remain data/measurements.csv and data/summary.json. The later Wireshark capture
was a separate verification run under Python 3.14.10 and does not replace or
modify the saved timing data.

CAPTURE FINDINGS
Frame 590: client request to proxy port 8888; absolute URL; User-Agent present.
Frame 595: corresponding proxy-to-origin request; X-Proxy-Auth present; User-Agent absent.
Frame 2031: request contains keyword=blocked.
Frame 2033: HTTP/1.1 403 Forbidden and X-Proxy-Cache: BLOCKED; server header reports Python/3.14.10.
Frame 2035: response body is Blocked keyword.

ACTUAL WIRESHARK SCREENSHOTS
traffic/wireshark/wireshark_frame_590_screenshot.png
traffic/wireshark/wireshark_frame_595_screenshot.png
traffic/wireshark/wireshark_frame_2031_screenshot.png
traffic/wireshark/wireshark_frame_2033_screenshot.png
traffic/wireshark/wireshark_frame_2035_screenshot.png
traffic/wireshark/Wireshark_actual_screenshots_annotated.png

The header byte comparison is an explicit HTTP serialization model and remains
separate from lower-layer Ethernet/IP/TCP packet sizes. The injected digest is
experimental metadata, not secure authentication. Filter comparisons use exact
token membership, not substrings.

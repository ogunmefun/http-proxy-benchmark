# COSC 410 HTTP Proxy Benchmark

[Read the six-page report](cosc%20410%20final%20project%20report.pdf) | [Download the project ZIP](cosc%20410%20final%20project.zip)

Includes all four benchmark experiments, 2,500 recorded HTTP measurements, PNG/SVG figures, byte-overhead comparisons, and verified curl evidence. The report uses Times New Roman and first-person analysis.

Run with Python 3.10 or newer:

```bash
python benchmark_proxy.py --self-test
python benchmark_proxy.py
```

The benchmark is local-only and needs no third-party packages. See README.txt for chart regeneration and traffic checks.

## Deliverables

- `data/`: CSV measurements and JSON statistics
- `plots/`: final charts and header-byte comparison
- `traffic/`: successful live curl verification
- `DELIVERABLES_CHECKLIST.txt`: rubric audit

A genuine annotated Wireshark packet capture remains missing; curl transcripts are not packet captures. Failure logs and temporary files are excluded from this upload.

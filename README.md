# COSC 410 HTTP Proxy Benchmark

[Read the six-page report](cosc%20410%20final%20project%20report.pdf)

Includes all four benchmark experiments, 2,500 recorded HTTP measurements, PNG/SVG figures, byte-overhead comparisons, live curl verification, and a loopback packet capture with annotated traffic evidence. The report is first-person and uses a Times New Roman-compatible serif face consistent with the original report.

Run with Python 3.10 or newer:

```bash
python benchmark_proxy.py --self-test
python benchmark_proxy.py
```

The benchmark is local-only and needs no third-party packages. See `README.txt` for chart regeneration and traffic checks.

## Deliverables

- `data/`: preserved CSV measurements and JSON statistics from the performance benchmark
- `plots/`: final charts and header-byte comparison
- `traffic/`: live curl verification plus packet-detail extracts and actual Wireshark GUI screenshots
- `proxy_capture.pcapng`: loopback Wireshark capture from the separate verification run
- `COSC410 Wireshark Annotated Evidence.png`: corrected frame-specific capture summary
- `DELIVERABLES_CHECKLIST.txt`: rubric audit

## Environment provenance

The saved performance benchmark and timing data were collected under **Python 3.12.14**. The later packet-capture verification was a separate run under **Python 3.14.10**; the capture evidence does not replace or modify the preserved CSV/JSON benchmark results.

The key capture frames are 590 (client request to proxy with `User-Agent`), 595 (proxy request to origin with `X-Proxy-Auth` and no `User-Agent`), 2031 (blocked request), 2033 (`403 Forbidden` and `X-Proxy-Cache: BLOCKED`), and 2035 (`Blocked keyword` response body).


Actual Wireshark GUI screenshots are stored under `traffic/wireshark/` for frames 590, 595, 2031, 2033, and 2035, along with a combined annotated screenshot figure.

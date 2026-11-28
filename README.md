# Local HTTP Proxy Benchmark

A self-contained Python 3.10+ program using only the standard library. All experiment traffic stays on IPv4 loopback; no external origin or package installation is needed.

```bash
python benchmark_proxy.py --self-test
python benchmark_proxy.py
```

The default run starts temporary local servers, runs four experiments, writes results to `benchmark_results/`, and shuts down the servers:

- 50 requests each for direct origin, cache miss, fresh cache hit, and stale cache hit; 20-second fresh TTL and asynchronous revalidation through 40 seconds.
- Single-threaded versus multithreaded proxies at 1, 10, 25, 50, and 100 concurrent clients.
- Request byte accounting for User-Agent removal and X-Proxy-Auth injection, plus SHA-256 timing.
- Exact keyword membership in lists versus sets at 10, 1,000, and 100,000 rules.

Outputs include raw HTTP measurements in CSV, summary statistics in JSON, SVG charts, and an application-layer traffic transcript. The full local verification run completed 2,500 measurements without network errors.

For persistent manual servers:

```bash
python benchmark_proxy.py --serve
```

Origin: `127.0.0.1:8000`; multithreaded proxy: `127.0.0.1:8888`; single-threaded proxy: `127.0.0.1:8889`. Stop with Ctrl+C. Optional `--filters filters.txt` loads exact keyword tokens, one per line, for serve mode. Requests with `?keyword=blocked` are blocked by default in serve mode.

Run `python benchmark_proxy.py --help` for configurable trial counts, TTL, origin delay, and output directory.

## Scope

This is a controlled local laboratory, not a production forward proxy. It supports GET requests to its bundled HTTP origin, not HTTPS/CONNECT. The SHA-256 header is experimental metadata, not secure authentication. Filter rules use exact decoded query-token membership, not arbitrary substring search. Transcripts are not Wireshark packet captures. Timing includes operating-system scheduling and client overhead; it cannot independently measure propagation, queuing, or lock contention. A formal engineering report and packet captures are separate deliverables.

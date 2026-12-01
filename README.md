# HTTP Proxy Benchmark

**A local Python networking lab for measuring the cost of caching, concurrency, header mutation, and keyword filtering.**

This project pairs a working HTTP proxy with an automated benchmark suite and packet-level verification. It includes **2,500 recorded HTTP measurements**, reproducible CSV/JSON results, performance charts, and a Wireshark capture showing the proxy's behavior on the wire.

[Read the engineering report](cosc%20410%20final%20project%20report.pdf) · [Explore the implementation](benchmark_proxy.py) · [Inspect the packet evidence](COSC410%20Wireshark%20Annotated%20Evidence.pdf)

## Results at a glance

| Experiment | Observed result | What it shows |
| --- | --- | --- |
| Cache response time | Fresh hits averaged **11.87 ms**, versus **25.89 ms** for misses | **54.2% lower mean latency** when serving a fresh cached response |
| Concurrent request handling | Threaded throughput peaked at **677.59 requests/s** at 25 clients | Additional workers eventually stopped improving throughput |
| Single vs. multithreaded | At 100 clients: **637.20 vs. 44.93 requests/s** | About **14.2× throughput** with concurrent handling in this testbed |
| Exact keyword lookup | At 100,000 rules: **982.068 µs** for a list vs. **0.177 µs** for a set | A large advantage in isolated lookup time; full HTTP timings were less consistent |

These are observations from one Windows 11 loopback run using Python 3.12.14, an Intel Core i5-1235U, and a configured 10 ms origin delay. They are not production capacity estimates. The client, proxies, and origin shared the same machine.

![Throughput and mean response latency for single-threaded and multithreaded proxies](plots/exp2_concurrency.png)

## What the project demonstrates

- **HTTP and socket programming:** a local origin, request forwarding, response parsing, header changes, and explicit status handling.
- **Concurrency and caching:** single-threaded and threaded servers, shared-state locking, TTL-based freshness, and background revalidation.
- **Experimental design:** controlled cache states, increasing client concurrency, consistent list/set membership semantics, and retained raw measurements.
- **Performance analysis:** mean, median, p95, sample standard deviation, throughput, and comparisons between isolated operation cost and end-to-end latency.
- **Protocol verification:** matching captured requests and responses, validating an injected SHA-256 digest, and confirming HTTP 403 interception.

## Quick start

Requires **Python 3.10+**. The benchmark and verification scripts use only the Python standard library.

```bash
git clone https://github.com/ogunmefun/http-proxy-benchmark.git
cd http-proxy-benchmark
python verify_deliverables.py
python benchmark_proxy.py --self-test
python benchmark_proxy.py
```

The verifier checks the saved dataset, capture, and file hashes without starting servers. The self-test exercises the live local proxy. The final command runs all four experiments, starts and stops its own local servers, and saves new results in `benchmark_results/`. The published measurements remain in `data/`. On systems where Python is named `python3`, use that command instead.

Do not run the verifier with `-O`: its checks use Python assertions. A benchmark run takes longer than the self-test because it includes a cache-expiration wait and sequential request batches.

## How it works

The benchmark client sends requests either directly to a local origin or through one of two proxies. Both proxies use the same request-handling logic; one handles requests serially and the other uses threads.

1. The proxy accepts HTTP GET requests for the bundled loopback origin.
2. Exact keyword matches return `403 Forbidden` before cache lookup or forwarding.
3. Fresh entries (under 20 seconds) return immediately. Stale entries (20–40 seconds) return while a background worker refreshes them.
4. A miss or expired entry triggers an origin request. The forwarded request omits `User-Agent` and includes `X-Proxy-Auth`.
5. The benchmark records response time, HTTP status, and cache state, then writes CSV/JSON metrics.

[Implementation and experiment notes →](docs/ARCHITECTURE.md)

## Four experiments

| Experiment | Method | Saved evidence |
| --- | --- | --- |
| Cache latency | 50 measurements each for direct, miss, fresh, and stale responses | [Distribution chart](plots/exp1_cache_boxplot.png) |
| Concurrency | 200 requests per server design at 1, 10, 25, 50, and 100 clients | [Throughput and latency](plots/exp2_concurrency.png) |
| Header overhead | Explicit request-byte accounting and 20 batches of 1,000 hash operations | [Byte table](plots/exp3_header_bytes.csv), [packet annotations](COSC410%20Wireshark%20Annotated%20Evidence.pdf) |
| Keyword filtering | List and set lookup at 10, 1,000, and 100,000 rules, plus HTTP measurements | [Lookup scaling](plots/exp4_filter_lookup.png) |

## Verify the network behavior

Open [proxy_capture.pcapng](proxy_capture.pcapng) in Wireshark. The capture contains 2,100 frames from a separate functional verification run whose server header reports Python 3.14.10.

| Frame | Observation |
| --- | --- |
| 590 | Client request to proxy port 8888, including `User-Agent` |
| 595 | Forwarded request to origin port 8000, with `X-Proxy-Auth` and no `User-Agent` |
| 2031 | Request containing the blocked keyword |
| 2033 | `403 Forbidden` response and `X-Proxy-Cache: BLOCKED` |
| 2035 | Response body: `Blocked keyword` |

Use a display filter such as `frame.number == 595`. [Annotated screenshots](traffic/wireshark/) and [curl transcripts](traffic/) accompany the raw capture. The verifier recomputes the injected digest and checks that the blocked response and body belong to the expected TCP flow.

## Additional commands

```bash
# Keep the local origin and both proxies running for manual inspection
python benchmark_proxy.py --serve

# Rebuild the publication plots from the saved measurements
python -m pip install matplotlib
python plot_results.py

# Collect new curl observations (requires curl on PATH)
python collect_traffic.py
```

Manual mode uses origin port 8000, threaded proxy port 8888, and serial proxy port 8889. Stop it with Ctrl+C. An optional `--filters filters.txt` argument loads one exact keyword token per line.

Plot generation and curl collection replace their corresponding artifacts. Use a working copy if you want to retain the published integrity manifest; changed files will correctly fail its hash checks.

## Repository guide

| Location | Purpose |
| --- | --- |
| [benchmark_proxy.py](benchmark_proxy.py) | Origin, proxies, benchmark orchestration, and live self-tests |
| [verify_deliverables.py](verify_deliverables.py) | Dataset consistency, capture validation, and SHA-256 integrity checks |
| [plot_results.py](plot_results.py) / [collect_traffic.py](collect_traffic.py) | Figure regeneration and curl evidence collection |
| [data/](data/) | Original measurements and summary statistics |
| [plots/](plots/) | Publication charts and header-byte table |
| [traffic/](traffic/) | Curl observations and Wireshark screenshots |
| [docs/](docs/) | Architecture, provenance, and archived coursework checklists |

## Scope and limitations

This is an educational HTTP GET testbed restricted to its own local origin. It does not implement a general-purpose Internet proxy or HTTPS tunneling. The injected digest uses public inputs and is **experimental metadata, not authentication**.

The header-byte table describes a serialized example rather than captured packet lengths. Filtering uses exact query-token membership, with rule collections generated in memory during benchmarking. The single-run timings do not isolate lock wait time or prove a specific cause of saturation. These distinctions are discussed in the engineering report.

## Project context and collaborators

Developed as a **COSC 410 Computer Networks** team project. [ogunmefun](https://github.com/ogunmefun) maintains the repository and final project integration; [ocwolfy](https://github.com/ocwolfy) contributed the Wireshark capture and screenshot evidence.

The coursework submission records and original publication notes are preserved under [docs/submission/](docs/submission/). The recruiter-facing organization keeps the measured data and implementation intact.

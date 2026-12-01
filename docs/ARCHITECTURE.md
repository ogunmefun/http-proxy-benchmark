# Architecture and experiment design

## Components

The implementation lives in [benchmark_proxy.py](../benchmark_proxy.py):

| Component | Responsibility |
| --- | --- |
| `Origin` | Serves a configurable body or echoes request headers after a controlled delay |
| `Proxy` | Validates the local destination, applies filtering, selects a cache path, and forwards misses |
| `ProxyState` | Stores cache entries, rule collections, synchronization state, and the refresh executor |
| `ThreadedServer` / `SerialServer` | Provide the two request-handling models under comparison |
| `laboratory()` | Starts the origin and proxies and cleans them up when the experiment ends |
| `run()` / `self_test()` | Collect measurements or exercise functional behavior |

## Cache behavior

Each entry contains a body, response headers, and a monotonic storage timestamp. A lock protects shared cache state. The default fresh TTL is 20 seconds; entries remain eligible for stale serving until twice that TTL.

A stale hit returns the existing object while a four-worker executor refreshes it. A set tracks keys already refreshing to avoid scheduling duplicate stale refreshes for the same key. This does not coalesce all simultaneous cold misses. The cache is capped at 10,000 entries with simple eviction; it is not an LRU implementation.

## HTTP boundary

Requests must target the configured `127.0.0.1` origin over HTTP. The proxy checks the decoded `keyword` query parameter against a list or set before forwarding. A match returns 403. Forwarded headers include an experimental timestamp/digest field computed with SHA-256; this field is not keyed and provides no authentication guarantee.

Connections close after each response. The request timer spans connection setup through the complete response body, so it measures application response time rather than an isolated transport-layer RTT.

## Measurement choices

- Cache samples are checked against the returned `X-Proxy-Cache` label.
- Concurrency requests use distinct URLs to force origin misses.
- Throughput divides successful completions by the entire batch duration, including startup.
- The list/set lookup microbenchmark alternates missing tokens with final-position list matches.
- Filter HTTP batches mix successful requests and blocked responses; their mean is not a pure lookup-cost measurement.
- SHA-256 batches include Python loop and hexadecimal-conversion costs but exclude timestamp generation.

The supplied CSV and JSON are the original performance snapshot. Packet capture and curl checks are separate functional evidence. The verification script recalculates saved HTTP statistics and validates the capture and manifest; it does not establish causation for a performance bottleneck.

## Next experiments

Useful extensions include repeated randomized batches, connection pooling, direct lock-wait and queue-time instrumentation, separate allowed/blocked HTTP distributions, and memory measurements for list versus set storage. A comparison with async socket I/O and a documented LRU policy would provide additional design evidence. These are proposed extensions, not implemented features.

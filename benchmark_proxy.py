#!/usr/bin/env python3
"""Local HTTP proxy laboratory, Python 3.10+; no dependencies.

Run: python benchmark_proxy.py
Quick verification: python benchmark_proxy.py --self-test
Serve manually: python benchmark_proxy.py --serve (origin 8000, proxies 8888/8889)
Results: ./benchmark_results/{measurements.csv,summary.json,*.svg,traffic.txt}

This is a controlled loopback testbed, not a production forward proxy. Only GET
requests to the bundled origin are supported. HTTPS/CONNECT is not supported.
The injected SHA-256 digest is experimental metadata, not authentication.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import http.client
import json
import math
import platform
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def stats(values):
    """Nearest-rank p95 and sample standard deviation; empty samples stay null."""
    if not values:
        return dict(n=0, mean=None, median=None, p95=None, std_dev=None)
    ordered = sorted(values)
    return dict(n=len(values), mean=statistics.mean(values),
                median=statistics.median(values),
                p95=ordered[math.ceil(.95 * len(ordered)) - 1],
                std_dev=statistics.stdev(values) if len(values) > 1 else 0.0)


def request(port, target, headers=None):
    started = time.perf_counter()
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=15)
    try:
        conn.request('GET', target, headers=headers or {})
        response = conn.getresponse()
        body = response.read()
        return dict(ms=(time.perf_counter() - started) * 1000,
                    status=response.status, headers=dict(response.getheaders()),
                    body=body, error='')
    except (OSError, http.client.HTTPException) as exc:
        return dict(ms=(time.perf_counter() - started) * 1000,
                    status=0, headers={}, body=b'', error=str(exc))
    finally:
        conn.close()


def wire_request(target, headers):
    return ('GET ' + target + ' HTTP/1.1\r\n' + ''.join(
        f'{k}: {v}\r\n' for k, v in headers.items()) + '\r\n').encode('ascii')


def mutate_headers(headers, target, timestamp=None):
    timestamp = timestamp or str(time.time_ns())
    digest = hashlib.sha256((timestamp + ':' + target).encode()).hexdigest()
    result = {k: v for k, v in headers.items()
              if k.lower() not in {'user-agent', 'x-proxy-auth', 'connection'}}
    result['X-Proxy-Auth'] = timestamp + ':' + digest
    result['Connection'] = 'close'
    return result


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_):
        pass

    def reply(self, status, body, headers=None):
        self.send_response(status)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Connection', 'close')
        for key, value in (headers or {}).items():
            if key.lower() not in {'content-length', 'connection', 'server', 'date'}:
                self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.close_connection = True


class Origin(Handler):
    def do_GET(self):
        time.sleep(self.server.delay)
        if urlsplit(self.path).path == '/echo':
            body = json.dumps(dict(self.headers.items()), sort_keys=True).encode()
        else:
            size = int(parse_qs(urlsplit(self.path).query).get('size', ['1024'])[0])
            body = b'x' * max(0, min(size, 102400))
        self.reply(200, body, {'Content-Type': 'application/octet-stream'})


@dataclass
class Entry:
    body: bytes
    headers: dict
    stored: float


class ProxyState:
    def __init__(self, origin_port, ttl, filters=()):
        self.origin_port = origin_port
        self.ttl = ttl
        self.cache = {}
        self.lock = threading.Lock()
        self.refreshing = set()
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.rules = list(filters)
        self.rule_set = set(filters)
        self.lookup = 'set'

    def blocked(self, target):
        # Exact decoded keyword tokens: list and set implement identical semantics.
        token = parse_qs(urlsplit(target).query).get('keyword', [''])[0]
        return token in (self.rule_set if self.lookup == 'set' else self.rules)

    def fetch(self, target, headers):
        result = request(self.origin_port, target, mutate_headers(headers, target))
        if result['status'] == 200:
            with self.lock:
                if len(self.cache) >= 10000:
                    self.cache.pop(next(iter(self.cache)))
                self.cache[target] = Entry(result['body'], result['headers'], time.monotonic())
        return result

    def refresh(self, target, headers):
        try:
            self.fetch(target, headers)
        finally:
            with self.lock:
                self.refreshing.discard(target)

    def close(self):
        self.pool.shutdown(wait=True)


class Proxy(Handler):
    def do_GET(self):
        state = self.server.state
        parsed = urlsplit(self.path)
        if parsed.scheme != 'http' or parsed.netloc != f'127.0.0.1:{state.origin_port}':
            self.reply(400, b'Only the bundled loopback HTTP origin is allowed.')
            return
        target = parsed.path or '/'
        if parsed.query:
            target += '?' + parsed.query
        if state.blocked(target):
            self.reply(403, b'Blocked keyword', {'X-Proxy-Cache': 'BLOCKED'})
            return
        headers = {'Host': parsed.netloc, 'User-Agent': self.headers.get('User-Agent', '')}
        with state.lock:
            entry = state.cache.get(target)
            age = time.monotonic() - entry.stored if entry else float('inf')
            tier = 'FRESH' if age < state.ttl else 'STALE'
            usable = entry is not None and age < 2 * state.ttl
            if usable and tier == 'STALE' and target not in state.refreshing:
                state.refreshing.add(target)
                state.pool.submit(state.refresh, target, headers)
        if usable:
            self.reply(200, entry.body, {**entry.headers, 'X-Proxy-Cache': tier})
        else:
            result = state.fetch(target, headers)
            self.reply(result['status'] or 502, result['body'] or b'Origin unavailable',
                       {**result['headers'], 'X-Proxy-Cache': 'MISS'})


class ThreadedServer(ThreadingHTTPServer):
    daemon_threads = False
    request_queue_size = 256


class SerialServer(HTTPServer):
    request_queue_size = 256


@contextmanager
def laboratory(ttl=20.0, delay=.01, fixed_ports=False, filters=()):
    origin = ThreadedServer(('127.0.0.1', 8000 if fixed_ports else 0), Origin)
    origin.delay = delay
    servers = [origin]
    threads = []
    try:
        for cls, port in [(ThreadedServer, 8888), (SerialServer, 8889)]:
            server = cls(('127.0.0.1', port if fixed_ports else 0), Proxy)
            server.state = ProxyState(origin.server_port, ttl, filters)
            servers.append(server)
        for server in servers:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            threads.append(thread)
        yield servers
    finally:
        for server in reversed(servers):
            if threads:
                server.shutdown()
            server.server_close()
            if hasattr(server, 'state'):
                server.state.close()
        for thread in threads:
            thread.join()


def chart(path, title, labels, series, ylabel):
    """Portable SVG line/bar comparison; all plotted values are measured."""
    width, height = 900, 500
    colors = ['#2563eb', '#dc2626', '#059669', '#9333ea']
    max_y = max([v for values in series.values() for v in values] + [1e-9]) * 1.15
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 900 500">',
             '<rect width="900" height="500" fill="white"/>',
             f'<text x="450" y="28" text-anchor="middle" font-family="sans-serif" font-size="19">{html.escape(title)}</text>',
             f'<text x="20" y="55" font-family="sans-serif">{html.escape(ylabel)}</text>']
    for i in range(6):
        y = 390 - i * 60
        parts.append(f'<path d="M 90 {y} H 850" stroke="#ddd"/><text x="80" y="{y+5}" text-anchor="end" font-family="sans-serif">{max_y*i/5:.3g}</text>')
    for i, label in enumerate(labels):
        x = 110 + i * 710 / max(1, len(labels) - 1)
        parts.append(f'<text x="{x}" y="415" text-anchor="middle" font-family="sans-serif" font-size="12">{html.escape(str(label))}</text>')
    for j, (name, values) in enumerate(series.items()):
        color = colors[j % len(colors)]
        points = [(110 + i*710/max(1, len(labels)-1), 390-v/max_y*300) for i, v in enumerate(values)]
        parts.append(f'<polyline points="{" ".join(f"{x},{y}" for x,y in points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        for x, y in points:
            parts.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')
        parts.append(f'<text x="{100+j*200}" y="460" fill="{color}" font-family="sans-serif">{html.escape(name)}</text>')
    parts.append('</svg>')
    path.write_text('\n'.join(parts), encoding='utf-8')


def run(args):
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    summary = {'environment': {'python': platform.python_version(), 'platform': platform.platform(),
               'network': 'IPv4 loopback only', 'origin_delay_ms': args.delay * 1000,
               'fresh_ttl_seconds': args.ttl, 'stale_until_seconds': 2 * args.ttl,
               'trials': args.trials, 'requests_per_concurrency': args.requests},
               'notes': ['Synthetic local origin; measurements are real, not WAN estimates.',
                         'HTTP application transcripts are not Wireshark packet captures.',
                         'Filter test uses exact keyword membership, not substring matching.',
                         'Latency alone cannot isolate queue delay, lock contention, or propagation.']}

    def record(experiment, variant, result, **extra):
        rows.append(dict(experiment=experiment, variant=variant, ms=result['ms'],
                         status=result['status'], error=result['error'],
                         cache=result['headers'].get('X-Proxy-Cache', ''), **extra))

    with laboratory(args.ttl, args.delay) as (origin, multi, single):
        base = f'http://127.0.0.1:{origin.server_port}'
        summary['cache'] = {}
        print('Experiment 1: direct, miss, fresh, stale (50 trials by default)', flush=True)
        for tier in ['Direct', 'MISS', 'FRESH', 'STALE']:
            values = []
            if tier == 'STALE':
                # Prime all entries together; never fake timestamps or alter the cache.
                for i in range(args.trials):
                    request(multi.server_port, base + f'/data?stale={i}')
                time.sleep(args.ttl + .05)
            for i in range(args.trials):
                target = base + f'/data?tier={tier}&trial={i}'
                if tier == 'Direct':
                    result = request(origin.server_port, f'/data?direct={i}')
                else:
                    if tier == 'FRESH':
                        request(multi.server_port, target)
                    if tier == 'STALE':
                        target = base + f'/data?stale={i}'
                    result = request(multi.server_port, target)
                record(1, tier, result)
                if result['status'] != 200 or (tier != 'Direct' and result['headers'].get('X-Proxy-Cache') != tier):
                    raise RuntimeError(f'Expected {tier}; got {result["status"]}, {result["headers"]}. Increase TTL if the machine is slow.')
                values.append(result['ms'])
            summary['cache'][tier] = stats(values)
        chart(out/'exp1_cache_latency.svg', 'Cache response latency', list(summary['cache']),
              {'Mean': [v['mean'] for v in summary['cache'].values()],
               'p95': [v['p95'] for v in summary['cache'].values()]}, 'Latency (ms)')

        print('Experiment 2: single-threaded versus multithreaded, cache misses', flush=True)
        summary['concurrency'] = {}
        levels = [1, 10, 25, 50, 100]
        for name, server in [('Multi', multi), ('Single', single)]:
            data = []
            for concurrency in levels:
                start = time.perf_counter()
                with ThreadPoolExecutor(max_workers=concurrency) as pool:
                    results = list(pool.map(lambda i: request(server.server_port,
                        base + f'/data?mode={name}&c={concurrency}&i={i}'), range(args.requests)))
                elapsed = time.perf_counter() - start
                for result in results:
                    record(2, name, result, concurrency=concurrency)
                good = [r['ms'] for r in results if r['status'] == 200]
                data.append(dict(concurrency=concurrency, successful=len(good),
                                 failed=len(results)-len(good), rps=len(good)/elapsed,
                                 elapsed_seconds=elapsed, latency=stats(good)))
            summary['concurrency'][name] = data
        for metric, label in [('rps', 'Successful requests / second'), ('latency', 'Mean latency (ms)')]:
            chart(out/f'exp2_{metric}.svg', 'Single vs multithreaded proxy (origin misses)', levels,
                  {k: [v['rps'] if metric == 'rps' else v['latency']['mean'] or 0 for v in data]
                   for k, data in summary['concurrency'].items()}, label)

        print('Experiment 3: exact HTTP request bytes and SHA-256 timing', flush=True)
        headers = {'Host': f'127.0.0.1:{origin.server_port}', 'User-Agent': 'LocalBenchmark/1.0', 'Connection': 'close'}
        timestamp = str(time.time_ns())
        target = '/echo'
        original = wire_request(base+target, headers)
        modified_headers = mutate_headers(headers, target, timestamp)
        modified = wire_request(target, modified_headers)
        hash_samples = []
        message = (timestamp + ':' + target).encode()
        for _ in range(20):
            start = time.perf_counter_ns()
            for _ in range(1000):
                hashlib.sha256(message).hexdigest()
            hash_samples.append((time.perf_counter_ns()-start)/1000)
        injection_bytes = len(('X-Proxy-Auth: '+modified_headers['X-Proxy-Auth']+'\r\n').encode())
        summary['headers'] = dict(original_request_bytes=len(original), modified_request_bytes=len(modified),
            net_request_delta_bytes=len(modified)-len(original), injected_header_bytes=injection_bytes,
            removed_user_agent_bytes=len(('User-Agent: '+headers['User-Agent']+'\r\n').encode()),
            request_target_reduction_bytes=len(base.encode()), hash_ns=stats(hash_samples),
            injection_over_payload_percent={str(n): 100*injection_bytes/n for n in [1024,102400]})
        echo = request(multi.server_port, base + '/echo', {'User-Agent': 'LocalBenchmark/1.0'})
        echoed = json.loads(echo['body'])
        assert 'User-Agent' not in echoed and 'X-Proxy-Auth' in echoed
        multi.state.rules = ['blocked']
        multi.state.rule_set = {'blocked'}
        blocked = request(multi.server_port, base + '/data?keyword=blocked')
        assert blocked['status'] == 403
        (out/'traffic.txt').write_text('Application-layer request serialization (not a packet capture)\n\nCLIENT\n'+
            original.decode()+'\nPROXY -> ORIGIN (fixed timestamp example)\n'+modified.decode()+
            '\nLIVE ORIGIN ECHO: '+json.dumps(echoed, indent=2)+
            '\nLIVE BLOCKED REQUEST: GET '+base+'/data?keyword=blocked\nHTTP status: '+str(blocked['status'])+'\n', encoding='utf-8')

        print('Experiment 4: identical exact-match list/set filters and HTTP overhead', flush=True)
        summary['filters'] = []
        for count in [10, 1000, 100000]:
            rules = [f'blocked-{i}' for i in range(count)]
            multi.state.rules, multi.state.rule_set = rules, set(rules)
            for method, collection in [('list', rules), ('set', set(rules))]:
                multi.state.lookup = method
                timings = []
                for i in range(100):
                    token = rules[-1] if i % 2 else 'absent'
                    start = time.perf_counter_ns()
                    found = token in collection
                    timings.append(time.perf_counter_ns()-start)
                    assert found == bool(i % 2)
                latencies = []
                for i in range(args.trials):
                    token = rules[-1] if i % 2 else 'absent'
                    result = request(multi.server_port, base + '/data?keyword='+token)
                    record(4, method, result, rule_count=count)
                    assert result['status'] == (403 if i % 2 else 200)
                    latencies.append(result['ms'])
                summary['filters'].append(dict(rules=count, method=method, lookup_ns=stats(timings),
                                                http_latency_ms=stats(latencies)))
        chart(out/'exp4_filter_lookup.svg', 'Exact keyword lookup cost (50% worst-position hits)', [10,1000,100000],
              {m: [v['lookup_ns']['mean']/1000 for v in summary['filters'] if v['method'] == m]
               for m in ['list','set']}, 'Mean lookup time (microseconds)')
    summary['validation'] = dict(cache_tiers_verified=True, header_mutation_verified=True, forbidden_verified=True,
        unexpected_network_errors=sum(r['status'] == 0 for r in rows))
    (out/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    fields = sorted(set().union(*(r.keys() for r in rows)))
    with (out/'measurements.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f'Complete: {out.resolve()} ({len(rows)} HTTP measurements)', flush=True)


def self_test():
    with laboratory(.12, .005, filters=['blocked']) as (origin, multi, single):
        base = f'http://127.0.0.1:{origin.server_port}'
        for server in [multi, single]:
            url = base+'/echo'
            first = request(server.server_port, url, {'User-Agent': 'test'})
            assert first['status'] == 200 and first['headers']['X-Proxy-Cache'] == 'MISS'
            echoed = json.loads(first['body'])
            assert 'User-Agent' not in echoed and 'X-Proxy-Auth' in echoed
            stamp, digest = echoed['X-Proxy-Auth'].split(':')
            assert digest == hashlib.sha256((stamp+':/echo').encode()).hexdigest()
            assert request(server.server_port, url)['headers']['X-Proxy-Cache'] == 'FRESH'
            time.sleep(.14)
            assert request(server.server_port, url)['headers']['X-Proxy-Cache'] == 'STALE'
            time.sleep(.05)
            assert request(server.server_port, url)['headers']['X-Proxy-Cache'] == 'FRESH'
            time.sleep(.25)
            assert request(server.server_port, url)['headers']['X-Proxy-Cache'] == 'MISS'
            assert request(server.server_port, base+'/data?keyword=blocked')['status'] == 403
            assert request(server.server_port, 'http://example.com/')['status'] == 400
        with ThreadPoolExecutor(max_workers=20) as pool:
            results = list(pool.map(lambda i: request(multi.server_port, base+f'/data?test={i}'), range(40)))
        assert all(r['status'] == 200 for r in results)
    assert stats([1,2,3,4,5])['p95'] == 5
    print('PASS: miss/fresh/stale/expiry, async refresh, header digest, filtering, local restriction, concurrency, statistics')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', default='benchmark_results')
    parser.add_argument('--trials', type=int, default=50)
    parser.add_argument('--requests', type=int, default=200)
    parser.add_argument('--ttl', type=float, default=20)
    parser.add_argument('--delay', type=float, default=.01, help='Controlled origin delay in seconds')
    parser.add_argument('--filters', type=Path, help='Optional UTF-8 exact keywords, one per line (serve mode)')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--self-test', action='store_true')
    modes.add_argument('--serve', action='store_true')
    args = parser.parse_args()
    if args.trials < 1 or args.requests < 1 or not math.isfinite(args.ttl) or args.ttl <= 0 or not math.isfinite(args.delay) or args.delay < 0:
        parser.error('Trials/requests/TTL must be positive; delay must be nonnegative and finite.')
    if args.self_test:
        self_test()
    elif args.serve:
        filters = [s.strip() for s in args.filters.read_text(encoding='utf-8').splitlines() if s.strip()] if args.filters else ['blocked']
        with laboratory(args.ttl, args.delay, fixed_ports=True, filters=filters):
            print('Origin: 127.0.0.1:8000; multi proxy: 8888; single proxy: 8889. Ctrl+C to stop.', flush=True)
            threading.Event().wait()
    else:
        run(args)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nStopped.')

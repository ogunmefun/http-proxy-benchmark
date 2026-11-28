"""Check saved measurements, packet evidence, and required files without third-party dependencies."""
import csv
import json
import math
import struct
from pathlib import Path
from benchmark_proxy import stats


def main():
    root = Path(__file__).resolve().parent
    summary = json.loads((root / 'data/summary.json').read_text())
    with (root / 'data/measurements.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))

    assert len(rows) == 2500, 'Expected the submitted 2,500-row dataset'
    for tier in ['Direct', 'MISS', 'FRESH', 'STALE']:
        group = [r for r in rows if r['experiment'] == '1' and r['variant'] == tier]
        assert len(group) == 50
        assert all(r['status'] == '200' and (tier == 'Direct' or r['cache'] == tier) for r in group)
        check_stats(group, summary['cache'][tier])

    for name, groups in summary['concurrency'].items():
        for saved in groups:
            group = [r for r in rows if r['experiment'] == '2' and r['variant'] == name
                     and int(r['concurrency']) == saved['concurrency']]
            assert len(group) == 200 and all(r['status'] == '200' and r['cache'] == 'MISS' for r in group)
            check_stats(group, saved['latency'])
            assert math.isclose(saved['rps'], saved['successful'] / saved['elapsed_seconds'])

    for saved in summary['filters']:
        group = [r for r in rows if r['experiment'] == '4' and r['variant'] == saved['method']
                 and int(r['rule_count']) == saved['rules']]
        assert len(group) == 50 and sum(r['status'] == '403' for r in group) == 25
        assert sum(r['status'] == '200' for r in group) == 25
        check_stats(group, saved['http_latency_ms'])

    assert all(not r['error'] for r in rows)
    assert all(json.loads((root / 'traffic/verification.json').read_text()).values())

    required = [
        'benchmark_proxy.py', 'plot_results.py', 'collect_traffic.py',
        'cosc 410 final project report.pdf',
        'plots/exp1_cache_boxplot.png', 'plots/exp2_concurrency.png',
        'plots/exp4_filter_lookup.png', 'plots/exp3_header_bytes.csv',
        'traffic/01_direct_echo.txt', 'traffic/02_proxy_echo.txt', 'traffic/03_blocked.txt',
        'proxy_capture.pcapng', 'COSC410 Wireshark Annotated Evidence.png',
        'traffic/wireshark/frame_590_packet_detail.png',
        'traffic/wireshark/frame_595_packet_detail.png',
        'traffic/wireshark/frame_2031_packet_detail.png',
        'traffic/wireshark/frame_2033_packet_detail.png',
        'traffic/wireshark/frame_2035_packet_detail.png',
        'traffic/wireshark/wireshark_frame_590_screenshot.png',
        'traffic/wireshark/wireshark_frame_595_screenshot.png',
        'traffic/wireshark/wireshark_frame_2031_screenshot.png',
        'traffic/wireshark/wireshark_frame_2033_screenshot.png',
        'traffic/wireshark/wireshark_frame_2035_screenshot.png',
        'traffic/wireshark/Wireshark_actual_screenshots_annotated.png',
    ]
    assert all((root / f).is_file() and (root / f).stat().st_size for f in required)

    verify_capture(root / 'proxy_capture.pcapng')

    png = (root / 'COSC410 Wireshark Annotated Evidence.png').read_bytes()
    assert png.startswith(b'\x89PNG\r\n\x1a\n'), 'Annotated evidence is not a PNG file'

    print('PASS: 2,500 benchmark records; cache states; stored statistics; throughput; filter status mix; curl checks; packet capture; corrected annotated evidence.')
    print('PASS: frame 590 User-Agent; frame 595 X-Proxy-Auth with User-Agent removed; frames 2031/2033/2035 blocked-request proof; actual Wireshark GUI screenshots present.')
    print('NOTE: performance data remain from Python 3.12.14; the packet capture is a separate Python 3.14.10 verification run.')


def pcapng_frames(path):
    """Return Enhanced Packet Block payloads in capture order for a standard pcapng file."""
    data = path.read_bytes()
    assert data[:4] == b'\x0a\x0d\x0d\x0a', 'Not a pcapng Section Header Block'
    pos = 0
    endian = '<'
    frames = []
    while pos + 12 <= len(data):
        raw_type = data[pos:pos + 4]
        if raw_type == b'\x0a\x0d\x0d\x0a':
            bom = data[pos + 8:pos + 12]
            if bom == b'M<+\x1a':
                endian = '<'
            elif bom == b'\x1a+<M':
                endian = '>'
            else:
                raise AssertionError('Unknown pcapng byte-order magic')
            block_len = struct.unpack(endian + 'I', data[pos + 4:pos + 8])[0]
        else:
            block_type = struct.unpack(endian + 'I', raw_type)[0]
            block_len = struct.unpack(endian + 'I', data[pos + 4:pos + 8])[0]
            if block_type == 6:  # Enhanced Packet Block
                cap_len = struct.unpack(endian + 'I', data[pos + 20:pos + 24])[0]
                frames.append(data[pos + 28:pos + 28 + cap_len])
        assert block_len >= 12 and pos + block_len <= len(data), 'Malformed pcapng block'
        pos += block_len
    return frames


def verify_capture(path):
    frames = pcapng_frames(path)
    assert len(frames) >= 2035, f'Capture has only {len(frames)} frames'

    f590 = frames[589]
    assert b'GET http://127.0.0.1:8000/echo HTTP/1.1' in f590
    assert b'User-Agent: LocalBenchmark/1.0' in f590

    f595 = frames[594]
    assert b'GET /echo HTTP/1.1' in f595
    assert b'X-Proxy-Auth:' in f595
    assert b'User-Agent:' not in f595

    f2031 = frames[2030]
    assert b'GET http://127.0.0.1:8000/data?keyword=blocked HTTP/1.1' in f2031

    f2033 = frames[2032]
    assert b'HTTP/1.1 403 Forbidden' in f2033
    assert b'X-Proxy-Cache: BLOCKED' in f2033
    assert b'Python/3.14.10' in f2033

    f2035 = frames[2034]
    assert b'Blocked keyword' in f2035


def check_stats(rows, saved):
    calculated = stats([float(r['ms']) for r in rows])
    for key, value in calculated.items():
        assert math.isclose(value, saved[key], rel_tol=1e-10, abs_tol=1e-10), (key, value, saved[key])


if __name__ == '__main__':
    main()

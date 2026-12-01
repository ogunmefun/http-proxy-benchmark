"""Check saved measurements and file presence without third-party dependencies."""
import csv
import json
import math
import hashlib
import re
import struct
from pathlib import Path
from benchmark_proxy import stats


def main():
    root=Path(__file__).resolve().parent
    summary=json.loads((root/'data/summary.json').read_text())
    with (root/'data/measurements.csv').open(newline='') as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==2500, 'Expected the submitted 2,500-row dataset'
    for tier in ['Direct','MISS','FRESH','STALE']:
        group=[r for r in rows if r['experiment']=='1' and r['variant']==tier]
        assert len(group)==50
        assert all(r['status']=='200' and (tier=='Direct' or r['cache']==tier) for r in group)
        check_stats(group,summary['cache'][tier])
    for name, groups in summary['concurrency'].items():
        for saved in groups:
            group=[r for r in rows if r['experiment']=='2' and r['variant']==name and int(r['concurrency'])==saved['concurrency']]
            assert len(group)==200 and all(r['status']=='200' and r['cache']=='MISS' for r in group)
            check_stats(group,saved['latency'])
            assert math.isclose(saved['rps'],saved['successful']/saved['elapsed_seconds'])
    for saved in summary['filters']:
        group=[r for r in rows if r['experiment']=='4' and r['variant']==saved['method'] and int(r['rule_count'])==saved['rules']]
        assert len(group)==50 and sum(r['status']=='403' for r in group)==25
        assert sum(r['status']=='200' for r in group)==25
        check_stats(group,saved['http_latency_ms'])
    assert all(not r['error'] for r in rows)
    assert all(json.loads((root/'traffic/verification.json').read_text()).values())
    required=['benchmark_proxy.py','plot_results.py','collect_traffic.py','cosc 410 final project report.pdf',
              'plots/exp1_cache_boxplot.png','plots/exp2_concurrency.png','plots/exp4_filter_lookup.png',
              'plots/exp3_header_bytes.csv','traffic/01_direct_echo.txt','traffic/02_proxy_echo.txt','traffic/03_blocked.txt']
    assert all((root/f).is_file() and (root/f).stat().st_size for f in required)
    print('PASS: 2,500 records; cache states; all stored HTTP statistics; throughput; filter status mix; live curl checks; required generated files.')
    verify_capture(root/'proxy_capture.pcapng')
    for n in [590,595,2031,2033,2035]:
        assert (root/f'traffic/wireshark/wireshark_frame_{n}_screenshot.png').is_file()
    assert (root/'COSC410 Wireshark Annotated Evidence.pdf').stat().st_size > 1000
    verify_manifest(root)
    print('PASS: raw capture; five referenced frames; stripped User-Agent; valid SHA-256 injection; matching blocked TCP flow; 403 and body; screenshots; annotated evidence; complete SHA-256 manifest.')


def check_stats(rows,saved):
    calculated=stats([float(r['ms']) for r in rows])
    for key,value in calculated.items():
        assert math.isclose(value,saved[key],rel_tol=1e-10,abs_tol=1e-10),(key,value,saved[key])


def capture_packets(path):
    """Read this submitted pcapng's EPBs and loopback IPv4/TCP payloads.

    This is an evidence checker, not a general-purpose TCP reassembler.
    The referenced HTTP messages fit within individual captured packets.
    """
    data=path.read_bytes(); pos=0; endian='<'; interfaces=[]; packets=[]
    while pos<len(data):
        assert pos+12<=len(data), 'Truncated block header'
        if data[pos:pos+4]==b'\x0a\x0d\x0d\x0a':
            magic=data[pos+8:pos+12]
            assert magic in [b'\x4d\x3c\x2b\x1a',b'\x1a\x2b\x3c\x4d']
            endian='<' if magic==b'\x4d\x3c\x2b\x1a' else '>'
            interfaces=[]
        typ,size=struct.unpack_from(endian+'II',data,pos)
        assert size>=12 and size%4==0 and pos+size<=len(data)
        assert struct.unpack_from(endian+'I',data,pos+size-4)[0]==size
        body=data[pos+8:pos+size-4]
        if typ==1:
            interfaces.append(struct.unpack_from(endian+'H',body)[0])
        elif typ==6:
            iface,hi,lo,cap,orig=struct.unpack_from(endian+'IIIII',body)
            assert iface<len(interfaces) and cap==orig and cap<=len(body)-20
            assert interfaces[iface]==0, 'Expected submitted loopback interface'
            raw=body[20:20+cap]; packet={}
            if len(raw)>4 and raw[4]>>4==4:
                ip=raw[4:]; ihl=(ip[0]&15)*4
                assert ihl>=20 and len(ip)>=ihl
                packet.update(src=ip[12:16],dst=ip[16:20])
                if ip[9]==6:
                    length=struct.unpack_from('!H',ip,2)[0]
                    assert ihl+20<=length<=len(ip)
                    tcp=ip[ihl:length]; offset=(tcp[12]>>4)*4
                    assert 20<=offset<=len(tcp)
                    sport,dport,seq=struct.unpack_from('!HHI',tcp)
                    packet.update(sport=sport,dport=dport,seq=seq,payload=tcp[offset:])
            packets.append(packet)
        elif typ in [2,3]:
            raise AssertionError('Unexpected packet block: frame numbering needs review')
        pos+=size
    assert len(packets)==2100, 'Expected the preserved 2,100-frame capture'
    return packets


def verify_capture(path):
    packets=capture_packets(path)
    a,b,q,r,body=[packets[n-1] for n in [590,595,2031,2033,2035]]
    for packet in [a,b,q,r,body]:
        assert packet['src']==packet['dst']==bytes([127,0,0,1])
    assert a['dport']==8888 and a['payload'].startswith(b'GET http://127.0.0.1:8000/echo HTTP/1.1\r\n')
    assert b'\r\nUser-Agent: LocalBenchmark/1.0\r\n' in a['payload']
    assert b['dport']==8000 and b['payload'].startswith(b'GET /echo HTTP/1.1\r\n')
    assert b'\r\nuser-agent:' not in b['payload'].lower()
    match=re.search(rb'\r\nX-Proxy-Auth: ([0-9]+):([0-9a-f]{64})\r\n',b['payload'])
    assert match and hashlib.sha256(match[1]+b':/echo').hexdigest().encode()==match[2]
    assert q['dport']==8888 and b'?keyword=blocked HTTP/1.1' in q['payload']
    assert (q['sport'],q['dport'])==(r['dport'],r['sport'])==(body['dport'],body['sport'])
    assert r['payload'].startswith(b'HTTP/1.1 403 Forbidden\r\n')
    assert b'\r\nX-Proxy-Cache: BLOCKED\r\n' in r['payload']
    assert b'\r\nContent-Length: 15\r\n' in r['payload']
    assert body['payload']==b'Blocked keyword' and body['seq']==r['seq']+len(r['payload'])


def verify_manifest(root):
    listed=set()
    for line in (root/'manifest.sha256').read_text().splitlines():
        digest,relative=line.split('  ',1)
        path=(root/relative).resolve()
        assert path.is_relative_to(root.resolve()) and relative not in listed
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest, relative
        listed.add(relative)
    actual={p.relative_to(root).as_posix() for p in root.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and '.git' not in p.parts
            and p.name!='manifest.sha256' and p.suffix!='.zip'}
    assert actual==listed, ('Manifest coverage',actual^listed)


if __name__=='__main__':
    main()

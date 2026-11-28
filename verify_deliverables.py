"""Check saved measurements and file presence without third-party dependencies."""
import csv
import json
import math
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
    print('INCOMPLETE RUBRIC ITEM: annotated Wireshark packet capture is not included. See DELIVERABLES_CHECKLIST.txt.')


def check_stats(rows,saved):
    calculated=stats([float(r['ms']) for r in rows])
    for key,value in calculated.items():
        assert math.isclose(value,saved[key],rel_tol=1e-10,abs_tol=1e-10),(key,value,saved[key])


if __name__=='__main__':
    main()

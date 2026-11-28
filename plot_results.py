"""Regenerate publication charts: python -m pip install matplotlib; python plot_results.py."""
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    root = Path(__file__).resolve().parent
    out = root/'plots'
    out.mkdir(exist_ok=True)
    summary = json.loads((root/'data/summary.json').read_text())
    with (root/'data/measurements.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    plt.rcParams.update({'font.family':'serif', 'font.serif':['Times New Roman', 'DejaVu Serif'],
                         'font.size':11, 'axes.spines.top':False, 'axes.spines.right':False})
    def save(fig, name):
        fig.tight_layout()
        fig.savefig(out/(name+'.png'), dpi=220)
        fig.savefig(out/(name+'.svg'))
        plt.close(fig)
    fig, ax = plt.subplots(figsize=(7,3.4))
    tiers = ['Direct','MISS','FRESH','STALE']
    data = [[float(r['ms']) for r in rows if r['experiment']=='1' and r['variant']==tier] for tier in tiers]
    ax.boxplot(data, tick_labels=['Direct','Miss','Fresh hit','Stale hit'], patch_artist=True,
               boxprops={'facecolor':'#c8d9ec'}, medianprops={'color':'#93321c'})
    ax.set(xlabel='Request path / cache state (50 observations per group)', ylabel='End-to-end latency (ms)', title='Experiment 1  Cache latency distribution')
    ax.grid(axis='y', alpha=.2)
    save(fig, 'exp1_cache_boxplot')
    fig, axes = plt.subplots(1,2,figsize=(8,3.4))
    for name, color in [('Multi','#205493'),('Single','#9c432d')]:
        vals=summary['concurrency'][name]
        xs=[v['concurrency'] for v in vals]
        axes[0].plot(xs,[v['rps'] for v in vals], 'o-',label=name, color=color)
        axes[1].plot(xs,[v['latency']['mean'] for v in vals], 'o-',label=name,color=color)
    for ax in axes:
        ax.set_xlabel('Concurrent clients')
        ax.set_xticks([1,25,50,100])
        ax.grid(alpha=.2)
        ax.legend()
    axes[0].set(ylabel='Successful requests per second',title='Throughput')
    axes[1].set(ylabel='Mean end-to-end latency (ms)',title='Latency')
    save(fig,'exp2_concurrency')
    fig, ax = plt.subplots(figsize=(7,3.4))
    for name,color in [('list','#9c432d'),('set','#205493')]:
        vals=[v for v in summary['filters'] if v['method']==name]
        ax.plot([v['rules'] for v in vals],[v['lookup_ns']['mean']/1000 for v in vals], 'o-',label=name,color=color)
    ax.set(xscale='log',yscale='log',xlabel='Number of exact-match rules (log scale)',ylabel='Mean lookup time (microseconds)',title='Experiment 4  List versus set lookup')
    ax.legend(); ax.grid(alpha=.2)
    save(fig,'exp4_filter_lookup')
    with (out/'exp3_header_bytes.csv').open('w',newline='') as stream:
        writer=csv.writer(stream); writer.writerow(['Metric','Value','Unit'])
        for k in ['original_request_bytes','modified_request_bytes','net_request_delta_bytes','injected_header_bytes','removed_user_agent_bytes','request_target_reduction_bytes']:
            writer.writerow([k,summary['headers'][k],'bytes'])
        writer.writerow(['mean_sha256_time',summary['headers']['hash_ns']['mean'],'nanoseconds'])
    print('Generated three chart pairs and the header comparison table.')


if __name__=='__main__':
    main()

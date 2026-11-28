"""Collect actual curl output from the local testbed; requires curl on PATH."""
import json
import hashlib
import shutil
import subprocess
from pathlib import Path
from benchmark_proxy import laboratory


def main():
    root = Path(__file__).resolve().parent / 'traffic'
    root.mkdir(exist_ok=True)
    curl = shutil.which('curl.exe') or shutil.which('curl')
    if not curl:
        raise SystemExit('curl is required to collect live traffic evidence.')
    checks = {}
    with laboratory(filters=['blocked']) as (origin, multi, _):
        base = f'http://127.0.0.1:{origin.server_port}'
        proxy = f'http://127.0.0.1:{multi.server_port}'
        commands = {
            '01_direct_echo': [curl, '--silent', '--show-error', '--verbose', '--noproxy', '*', '-A', 'LocalBenchmark/1.0', base+'/echo'],
            '02_proxy_echo': [curl, '--silent', '--show-error', '--verbose', '--noproxy', '', '--proxy', proxy, '-A', 'LocalBenchmark/1.0', base+'/echo'],
            '03_blocked': [curl, '--silent', '--show-error', '--verbose', '--noproxy', '', '--proxy', proxy, base+'/data?keyword=blocked'],
        }
        outputs = {}
        for name, command in commands.items():
            result = subprocess.run(command, capture_output=True, text=True, timeout=20)
            if result.returncode:
                raise RuntimeError(result.stderr)
            outputs[name] = result
            command_line = subprocess.list2cmdline(command)
            (root/(name+'.txt')).write_text('COMMAND\n'+command_line+'\n\nCURL VERBOSE STDERR\n'+result.stderr+'\nRESPONSE BODY\n'+result.stdout, encoding='utf-8')
        direct = json.loads(outputs['01_direct_echo'].stdout)
        forwarded = json.loads(outputs['02_proxy_echo'].stdout)
        lowered = {k.lower():v for k,v in forwarded.items()}
        stamp, digest = lowered['x-proxy-auth'].split(':')
        checks = {
            'direct_origin_received_user_agent': direct.get('User-Agent') == 'LocalBenchmark/1.0',
            'client_sent_user_agent_to_proxy': '> User-Agent: LocalBenchmark/1.0' in outputs['02_proxy_echo'].stderr,
            'origin_received_no_user_agent_via_proxy': 'user-agent' not in lowered,
            'origin_received_valid_injected_digest': digest == hashlib.sha256((stamp+':/echo').encode()).hexdigest(),
            'blocked_request_returned_403': '< HTTP/1.1 403 Forbidden' in outputs['03_blocked'].stderr,
            'blocked_response_body_verified': outputs['03_blocked'].stdout == 'Blocked keyword',
        }
        if not all(checks.values()):
            raise AssertionError(checks)
    (root/'verification.json').write_text(json.dumps(checks, indent=2), encoding='utf-8')
    print(json.dumps(checks, indent=2))


if __name__ == '__main__':
    main()

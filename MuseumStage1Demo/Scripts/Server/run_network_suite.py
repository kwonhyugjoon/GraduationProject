"""Launch isolated UE processes and verify real UDP replication. Python 3 stdlib only.

No shell, no existing processes killed. Cleans up only processes launched by this run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', default=r'C:\Program Files\Epic Games\UE_5.7')
    parser.add_argument('--port', type=int, default=17777)
    parser.add_argument('--lag', type=int, default=0, help='Outgoing latency in ms on EACH peer')
    parser.add_argument('--loss', type=int, default=0, help='Outgoing packet loss percentage on EACH peer')
    parser.add_argument('--timeout', type=int, default=180)
    parser.add_argument('--render-client1', action='store_true', help='Render first client, capture chat UI and submit via Slate Enter event')
    parser.add_argument('--museum-smoke', action='store_true', help='Verify three possessed clients on the unchanged L_GrandMuseum map')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535 or not 0 <= args.lag <= 1000 or not 0 <= args.loss <= 30:
        parser.error('port/lag/loss outside test limits')
    project = Path(__file__).resolve().parents[2]
    editor = Path(args.engine) / 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    prefix = 'museum-smoke' if args.museum_smoke else 'network'
    output = project / 'Saved/ServerPhase1' / f'{prefix}-lag{args.lag}-loss{args.loss}-{time.strftime("%Y%m%d-%H%M%S")}'
    output.mkdir(parents=True)
    children, streams = [], []
    started_at = time.time()
    commands = []
    def text(name):
        file = output / f'{name}.log'
        return file.read_text(encoding='utf-8', errors='replace') if file.exists() else ''
    def start(name, url, server=False):
        cmd = [str(editor), str(project / 'MuseumStage1Demo.uproject'), url,
               '-server' if server else '-game', '-nosound', '-unattended',
               '-NoSplash', '-NoLoadingScreen', '-NMNetTest', '-NoSourceControl',
               f'-abslog={output / (name + ".log")}', '-FORCELOGFLUSH', '-NoCrashDialog',
               '-ExecCmds=t.MaxFPS 30', f'-PktLag={args.lag}', f'-PktLoss={args.loss}']
        if server:
            cmd += [f'-port={args.port}']
        if name == 'client1' and args.render_client1:
            cmd += ['-RenderOffscreen', '-windowed', '-ResX=1280', '-ResY=720', '-NMRenderCapture']
        else:
            cmd += ['-NullRHI']
        stream = (output / f'{name}-stdout.log').open('w', encoding='utf-8')
        streams.append(stream)
        process = subprocess.Popen(cmd, cwd=project, stdout=stream, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        children.append(process)
        commands.append({'name': name, 'pid': process.pid, 'args': cmd})
        print(f'START {name} pid={process.pid}', flush=True)
        return process
    def wait(name, marker, seconds=None):
        deadline = time.monotonic() + (seconds or args.timeout)
        while time.monotonic() < deadline:
            data = text(name)
            if marker in data:
                print(f'OBSERVED {name}: {marker}', flush=True)
                return
            if 'Fatal error:' in data or 'Assertion failed:' in data:
                raise RuntimeError(f'{name} crashed; see {output}')
            if children[0].poll() is not None:
                raise RuntimeError(f'Server exited with {children[0].returncode}')
            time.sleep(.25)
        raise TimeoutError(f'{name}: timeout waiting for {marker}')
    result = {'passed': False, 'engine': str(editor), 'port': args.port,
              'outgoing_lag_ms_per_peer': args.lag, 'outgoing_loss_percent_per_peer': args.loss,
              'method': 'UnrealEditor-Cmd -server in its own process; not a packaged Server target',
              'checks': [], 'error': None}
    try:
        module = project / 'Binaries/Win64/UnrealEditor-MuseumStage1Demo.dll'
        sources = sorted(p for p in (project / 'Source').rglob('*') if p.suffix in ('.h', '.cpp'))
        if not module.exists() or any(p.stat().st_mtime > module.stat().st_mtime for p in sources):
            raise RuntimeError('Editor module missing or older than C++ sources; build MuseumStage1DemoEditor first.')
        result['module_sha256'] = hashlib.sha256(module.read_bytes()).hexdigest()
        result['source_sha256'] = {p.relative_to(project).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
        map_path = '/Game/Redesign/Maps/L_GrandMuseum' if args.museum_smoke else '/Game/Server/Maps/L_ServerTest'
        start('server', map_path + '?game=/Script/MuseumStage1Demo.NMGameMode', True)
        wait('server', 'SERVER_STARTED dedicated=1')
        wait('server', 'GameNetDriver')
        start('client1', f'127.0.0.1:{args.port}')
        start('client2', f'127.0.0.1:{args.port}')
        if args.museum_smoke:
            start('client3', f'127.0.0.1:{args.port}')
            for name in ['client1', 'client2', 'client3']:
                wait(name, 'PROBE_CLIENT_READY')
                result['checks'].append({'name': name + '_possessed_in_grand_museum', 'passed': 'LoadMap(/Game/Redesign/Maps/L_GrandMuseum)' in text(name)})
            result['checks'].append({'name': 'three_players_joined', 'passed': 'PLAYER_JOIN count=3' in text('server')})
            result['passed'] = all(c['passed'] for c in result['checks'])
            return 0 if result['passed'] else 1
        wait('server', 'READY_LATE_JOIN')
        third = start('client3', f'127.0.0.1:{args.port}')
        wait('server', 'READY_CAPACITY_AND_DISCONNECT')
        fourth = start('client4', f'127.0.0.1:{args.port}')
        wait('client4', 'SERVER_FULL', 45)
        result['checks'].append({'name': 'fourth_client_refused', 'passed': True})
        fourth.terminate()
        fourth.wait(timeout=15)
        third.terminate()
        third.wait(timeout=15)
        print('TERMINATED client3 while holding an item', flush=True)
        wait('server', 'NETWORK_SUITE_', 60)
        server = text('server')
        checks = re.findall(r'NETCHECK (PASS|FAIL) ([a-z_]+)', server)
        result['checks'] += [{'name': name, 'passed': status == 'PASS'} for status, name in checks]
        for name, marker in [('invalid_chat_rejected', 'CHAT_REJECT input'), ('chat_flood_limited', 'CHAT_REJECT rate')]:
            result['checks'].append({'name': name, 'passed': marker in server})
        if args.lag or args.loss:
            configured = all(f'PktLag set to {args.lag}' in text(name) and f'PktLoss set to {args.loss}' in text(name)
                             for name in ['server', 'client1', 'client2', 'client3'])
            result['checks'].append({'name': 'network_emulation_applied_all_peers', 'passed': configured})
        if args.render_client1:
            client = text('client1')
            result['checks'].append({'name': 'slate_chat_enter_commit', 'passed': 'PROBE_CHAT_UI focused=1 committed=1' in client and 'text=UI 입력 테스트' in client})
            screenshot = project / 'Saved/ServerPhase1/RenderedClient.png'
            captured = screenshot.exists() and screenshot.stat().st_mtime >= started_at
            result['checks'].append({'name': 'rendered_chat_screenshot', 'passed': captured})
            if captured:
                shutil.copyfile(screenshot, output / 'rendered-client.png')
                result['rendered_screenshot'] = str(output / 'rendered-client.png')
        # The full process suite must end in success; a partial log is never a pass.
        result['passed'] = 'NETWORK_SUITE_PASSED' in server and bool(checks) and all(c['passed'] for c in result['checks'])
        if not result['passed']:
            result['error'] = 'One or more assertions failed; inspect server/client logs.'
    except Exception as exc:
        result['error'] = repr(exc)
    finally:
        for process in reversed(children):
            if process.poll() is None:
                process.terminate()
        for process in children:
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
        for stream in streams:
            stream.close()
        result['commands'] = commands
        (output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'passed': result['passed'], 'error': result['error'], 'report': str(output / 'result.json')}, ensure_ascii=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""클린룸 가스 탐색 benchmark: 시드 범위 x 전략 조합을 하나씩 차례로 돌린다.

한 시드 안의 전략들은 같은 가스소스를 쓴다 (가스소스는 시드로 정해짐).
결과: <output>/seed_050/M1/
  measurements.csv, result.json: 기록 노드가 남김 (trial이 끝까지 갔을 때만 result.json이 생김)
  trial.json: 이 trial의 실행 정보 (시드, 전략, 상태, 걸린 시간)
  launch.log, ros_logs/: 실행 로그
result.json이 이미 있는 trial은 건너뛴다. 중간에 멈춰도 같은 명령을 다시 실행하면 이어서 돈다.

예: ros2 run icir_benchmark cleanroom_campaign --seeds 50 99
"""
import argparse
import json
import os
import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path

from icir_cleanroom.hrs import METHODS

STOP_WAIT = 30.0        # 끝내라고 한 뒤 기다리는 시간 [s]. 넘으면 강제로 끝냄


def trial_folder(output, seed, method):
    return output / f'seed_{seed:03d}' / method


def trial_command(seed, method, folder, headless):
    return ['ros2', 'launch', 'icir_benchmark', 'cleanroom_trial.launch.py',
            f'hrs_method:={method}', f'source_seed:={seed}',
            f'output:={folder}', f'headless:={str(headless).lower()}']


def stop(process):
    """trial의 모든 프로세스를 끝낸다: Ctrl+C와 같은 신호 -> 기다림 -> 그래도 남으면 강제 종료"""
    try:
        os.killpg(process.pid, signal.SIGINT)
        process.wait(STOP_WAIT)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    except ProcessLookupError:
        pass


def cleanup(process):
    """launch가 끝난 뒤에도 남은 프로세스가 있으면 강제로 끝낸다 (다음 trial과 섞이지 않게)"""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_trial(command, folder, timeout, env):
    """trial 하나를 실행하고 상태를 돌려준다: 'completed', 'timeout', 'failed'"""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'result.json').unlink(missing_ok=True)
    env = dict(env, ROS_LOG_DIR=str(folder / 'ros_logs'))
    started = time.monotonic()
    timed_out = False
    with (folder / 'launch.log').open('w') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env,
                                   start_new_session=True)   # trial 프로세스를 한 묶음으로 만들어 한 번에 끝낼 수 있게
        try:
            process.wait(timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            stop(process)
        except KeyboardInterrupt:
            stop(process)
            raise
        finally:
            cleanup(process)
    if (folder / 'result.json').exists():
        status = 'completed'
    else:
        status = 'timeout' if timed_out else 'failed'
    return status, time.monotonic() - started


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--seeds', type=int, nargs=2, metavar=('FIRST', 'LAST'), default=(50, 99),
                        help='시드 범위, 양 끝 포함 (기본 50 99)')
    parser.add_argument('--methods', nargs='+', choices=list(METHODS), default=list(METHODS),
                        help='돌릴 전략 조합 (기본 전부)')
    parser.add_argument('--output', type=Path, default=Path('results/cleanroom_gas'),
                        help='결과 폴더 (기본 ./results/cleanroom_gas)')
    parser.add_argument('--timeout', type=float, default=3600.0,
                        help='trial 하나의 제한 시간 [s], 실제 시간 기준 (기본 3600)')
    parser.add_argument('--domain-id', type=int, default=42,
                        help='ROS_DOMAIN_ID: 다른 ROS 프로그램과 섞이지 않게 따로 씀 (기본 42)')
    parser.add_argument('--gui', action='store_true', help='MuJoCo 창을 띄움 (기본: 창 없이)')
    args = parser.parse_args(argv)

    first, last = args.seeds
    if first < 0 or last < first:
        parser.error('seeds: 0 <= FIRST <= LAST')
    output = args.output.expanduser().resolve()
    env = dict(os.environ, ROS_DOMAIN_ID=str(args.domain_id), ROS_LOCALHOST_ONLY='1')
    trials = [(seed, method) for seed in range(first, last + 1) for method in args.methods]
    print(f'results: {output}  ({len(trials)} trials)', flush=True)

    for index, (seed, method) in enumerate(trials, 1):
        folder = trial_folder(output, seed, method)
        label = f'[{index}/{len(trials)}] seed {seed} {method}'
        if (folder / 'result.json').exists():
            print(f'{label}: already completed, skip', flush=True)
            continue
        command = trial_command(seed, method, folder, headless=not args.gui)
        print(f'{label}: start', flush=True)
        started = datetime.now().isoformat(timespec='seconds')
        try:
            status, wall = run_trial(command, folder, args.timeout, env)
        except KeyboardInterrupt:
            print(f'{label}: interrupted, stop', flush=True)
            return 130
        (folder / 'trial.json').write_text(json.dumps(dict(
            seed=seed, method=method, status=status, started=started,
            wall_seconds=round(wall, 1), command=command), indent=2))
        print(f'{label}: {status} ({wall / 60:.1f} min)', flush=True)
    return 0

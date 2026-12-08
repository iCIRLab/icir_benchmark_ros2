"""클린룸 가스 탐색 benchmark 결과 정리: trial마다 오차를 계산해 표로 만들고, 전략별 요약을 출력한다.

오차 = 발원지 추정 위치와 실제 가스소스 위치 사이 거리 [m]
도착 오차 = 추정 위치에서 가장 가까운 도착 위치까지 거리 [m]. 도착 위치는 가스 환경 노드가 보냄
  (갈 수 있는 칸 중 가스소스에서 가장 가까운 칸. 가스소스가 벽 안이어도 0이 될 수 있음)
읽는 것: <output>/seed_*/M*/trial.json, result.json (cleanroom_campaign이 만든 폴더)
쓰는 것: <output>/summary.csv (trial 한 개 = 한 줄)

예: ros2 run icir_benchmark cleanroom_evaluate --output results/cleanroom_gas
"""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path

ZERO_ERROR = 1e-6       # 도착 오차가 이보다 작으면 0 m (도착 위치를 정확히 찾음)
FIELDS = ['seed', 'method', 'status', 'source_x', 'source_y', 'estimate_x', 'estimate_y', 'error_m', 'target_error_m',
          'found', 'arrived', 'best_value', 'laps', 'hrs_steps', 'measurements', 'stop_reason',
          'sim_seconds', 'wall_seconds']


def read_json(path):
    return json.loads(path.read_text()) if path.exists() else None


def trial_row(folder):
    """trial 폴더 하나 -> 표의 한 줄 (dict)"""
    trial = read_json(folder / 'trial.json') or {}
    result = read_json(folder / 'result.json')
    row = dict(seed=int(folder.parent.name.split('_')[1]), method=folder.name,
               status=trial.get('status', 'completed' if result else 'not_run'),
               wall_seconds=trial.get('wall_seconds'))
    if result is None:
        return row
    source, estimate = result['source'], result['estimate']
    row.update(
        source_x=source and source['x'], source_y=source and source['y'],
        estimate_x=estimate and estimate['x'], estimate_y=estimate and estimate['y'],
        error_m=(math.hypot(estimate['x'] - source['x'], estimate['y'] - source['y'])
                 if source and estimate else None),
        found=result['found'], arrived=result['arrived'], best_value=result['best_value'],
        laps=result['laps'], hrs_steps=result['hrs_steps'], measurements=result['measurements'],
        stop_reason=result['stop_reason'], sim_seconds=result['sim_time'])
    targets = result.get('targets')     # 도착 위치를 기록하기 전의 결과에는 없음
    if targets and estimate:
        row['target_error_m'] = min(math.hypot(estimate['x'] - t['x'], estimate['y'] - t['y']) for t in targets)
    return row


def collect(output):
    folders = sorted(path for path in output.glob('seed_*/M*') if path.is_dir())
    return [trial_row(folder) for folder in folders]


def print_summary(rows):
    """전략별: 끝난 trial 수, 오차 평균/중앙값, 도착 오차 평균, 도착 오차 0인 비율, HRS 걸음 수 평균, 시뮬레이션 시간 평균"""
    print(f'{"method":<7}{"done":>6}{"error mean":>12}{"error median":>14}{"target err":>12}{"zero":>7}'
          f'{"hrs steps":>11}{"sim min":>9}')
    for method in sorted({row['method'] for row in rows}):
        done = [row for row in rows if row['method'] == method and row['status'] == 'completed']
        errors = [row['error_m'] for row in done if row['error_m'] is not None]
        targets = [row['target_error_m'] for row in done if row.get('target_error_m') is not None]
        zero = f'{sum(e < ZERO_ERROR for e in targets) / len(targets) * 100:.0f}%' if targets else '-'
        mean = lambda values: f'{statistics.mean(values):.2f}' if values else '-'
        median = f'{statistics.median(errors):.2f}' if errors else '-'
        total = sum(row['method'] == method for row in rows)
        print(f'{method:<7}{f"{len(done)}/{total}":>6}{mean(errors):>12}{median:>14}{mean(targets):>12}{zero:>7}'
              f'{mean([row["hrs_steps"] for row in done]):>11}'
              f'{mean([row["sim_seconds"] / 60 for row in done]):>9}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', type=Path, default=Path('results/cleanroom_gas'),
                        help='cleanroom_campaign의 결과 폴더 (기본 ./results/cleanroom_gas)')
    args = parser.parse_args(argv)
    output = args.output.expanduser().resolve()
    rows = collect(output)
    if not rows:
        print(f'no trials in {output}')
        return 1
    with (output / 'summary.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print_summary(rows)
    print(f'\nsummary: {output / "summary.csv"} ({len(rows)} trials)')
    return 0

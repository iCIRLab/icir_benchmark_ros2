# icir_benchmark_ros2

iCIR Lab ROS 2 연구용 benchmark. 이 패키지는 trial 실행과 평가만 맡는다. 평가 대상 시스템은 각자의 패키지에 있고, 이 패키지를 import하지 않는다.

| 시나리오 | 모듈 | 평가 대상 |
|---|---|---|
| 클린룸 가스 탐색 | `icir_benchmark.cleanroom_gas` | `icir_cleanroom` (icir_cleanroom_ros2): Husky + Panda, LRS 순찰 -> HRS 탐색 (M1~M6) |

## 클린룸 가스 탐색

클린룸이 내보내는 토픽을 기록 노드가 파일로 남긴다.

| 토픽 | 내용 | 남기는 파일 |
|---|---|---|
| `/ns1/gas_measurement` | 측정 한 번 | `measurements.csv` |
| `/ns1/gas_source` | 실제 가스소스 위치 | `result.json` |
| `/ns1/search_result` | 탐색 결과 (추정 위치, 종료 이유 등) | `result.json` |

`search_result`를 받으면 기록 노드가 끝나고, trial launch 전체가 끝난다.

### 실행

```bash
cd ~/projects/icir_phri_ros2_ws
colcon build --symlink-install --packages-select icir_cleanroom_msgs icir_cleanroom icir_benchmark
source install/setup.bash

# trial 한 번
ros2 launch icir_benchmark cleanroom_trial.launch.py hrs_method:=M2 source_seed:=50 output:=results/cleanroom_gas/test

# 시드 50~99 x M1~M6를 차례로 (결과: ./results/cleanroom_gas/seed_050/M1/ ...)
ros2 run icir_benchmark cleanroom_campaign --seeds 50 99

# 결과 정리 (summary.csv + 전략별 요약)
ros2 run icir_benchmark cleanroom_evaluate --output results/cleanroom_gas
```

`cleanroom_campaign` 옵션: `--methods M1 M3` (일부 전략만), `--timeout 3600` (trial 하나의 제한 시간 [s]), `--domain-id 42` (ROS_DOMAIN_ID), `--gui` (MuJoCo 창 표시).
한 시드 안의 전략들은 같은 가스소스를 쓴다. `result.json`이 있는 trial은 건너뛰므로, 멈춘 뒤 같은 명령을 다시 실행하면 이어서 돈다. 시간 초과나 실패한 trial은 다시 실행할 때 처음부터 다시 돈다.

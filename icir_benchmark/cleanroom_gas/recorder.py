"""trial 하나의 기록: 클린룸이 내보내는 토픽을 파일로 남기고, 탐색 결과를 받으면 끝난다.

남기는 파일 (output 폴더)
  measurements.csv: 측정 한 번에 한 줄 (gas_measurement)
  result.json: 실제 가스소스 위치 (gas_source) + 도착 위치 (gas_source_targets) + 탐색 결과 (search_result)
이 노드가 끝나면 trial launch 전체가 끝난다.
"""
import csv
import json
import math
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import PointStamped, PoseArray
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile

from icir_cleanroom_msgs.msg import GasMeasurement, SearchResult

MEASUREMENT_FIELDS = ['sim_time', 'phase', 'lap', 'hrs_step',
                      'x', 'y', 'cell_x', 'cell_y', 'value', 'samples']


def seconds(stamp):
    """메시지 시각 -> 초 (시뮬레이션 시간)"""
    return stamp.sec + stamp.nanosec * 1e-9


class TrialRecorder(Node):

    def __init__(self):
        super().__init__('trial_recorder')
        self.output = Path(self.declare_parameter('output', '').value).expanduser()
        self.output.mkdir(parents=True, exist_ok=True)
        self.startup_timeout = self.declare_parameter('startup_timeout', 300.0).value # 첫 측정 기다리는 시간 [s]
        self.started = time.monotonic() # 이 노드가 실제로 켜진 시간

        self.source = None          # 실제 가스소스 (x, y)
        self.targets = None         # 도착 위치 [(x, y), ...]: 갈 수 있는 칸 중 가스소스에서 가장 가까운 칸
        self.count = 0              # 지금까지 받은 측정 개수
        self.done = False           # 탐색 결과를 받아 기록했으면 True
        self.file = (self.output / 'measurements.csv').open('w', newline='')
        self.writer = csv.DictWriter(self.file, MEASUREMENT_FIELDS)
        self.writer.writeheader()

        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)  # 늦게 구독해도 마지막 메시지를 받음
        self.create_subscription(PointStamped, 'gas_source', self.on_source, latched)        # /ns1/gas_source
        self.create_subscription(PoseArray, 'gas_source_targets', self.on_targets, latched)  # /ns1/gas_source_targets
        self.create_subscription(GasMeasurement, 'gas_measurement', self.on_measurement, 100)  # /ns1/gas_measurement
        self.create_subscription(SearchResult, 'search_result', self.on_result, latched)     # /ns1/search_result
        self.get_logger().info(f'recording to {self.output}')

    def on_source(self, msg):
        self.source = (msg.point.x, msg.point.y)
        self.get_logger().info(f'gas source: ({msg.point.x:.2f}, {msg.point.y:.2f})')

    def on_targets(self, msg):
        self.targets = [(pose.position.x, pose.position.y) for pose in msg.poses]
        self.get_logger().info(f'targets: {len(self.targets)}')

    def on_measurement(self, msg):
        self.writer.writerow(dict(
            sim_time=seconds(msg.header.stamp), phase=msg.phase, lap=msg.lap, hrs_step=msg.hrs_step,
            x=msg.position.x, y=msg.position.y, cell_x=msg.cell.x, cell_y=msg.cell.y,
            value=msg.value, samples=msg.samples))
        self.file.flush()           # trial이 중간에 끊겨도 그때까지의 측정은 남김
        self.count += 1

    def on_result(self, msg):
        result = dict(
            source=None if self.source is None else dict(x=self.source[0], y=self.source[1]),
            targets=None if self.targets is None else [dict(x=x, y=y) for x, y in self.targets],
            method=msg.method,
            found=msg.found,
            estimate=dict(x=msg.estimate.x, y=msg.estimate.y) if msg.found else None,
            best_value=None if math.isnan(msg.best_value) else msg.best_value,
            laps=msg.laps,
            hrs_steps=msg.hrs_steps,
            stop_reason=msg.stop_reason,
            arrived=msg.arrived,
            measurements=self.count,
            sim_time=seconds(msg.header.stamp),
        )
        (self.output / 'result.json').write_text(json.dumps(result, indent=2))
        self.get_logger().info(f'search result recorded: {result["stop_reason"]}')
        self.done = True

    def startup_failed(self):
        """켜진 뒤 startup_timeout 동안 측정이 하나도 없으면 True"""
        if self.count > 0 or time.monotonic() - self.started < self.startup_timeout:
            return False
        self.get_logger().error(f'no measurement in {self.startup_timeout:.0f} s after start: give up this trial')
        return True


def main():
    rclpy.init()
    node = TrialRecorder()
    failed = False
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.5)
            if node.startup_failed():
                failed = True
                break
    except KeyboardInterrupt:
        pass
    finally:
        node.file.close()
        node.destroy_node()
        rclpy.try_shutdown()
    return 1 if failed else 0
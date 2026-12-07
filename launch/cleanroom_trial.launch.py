"""클린룸 가스 탐색 trial 한 번: 클린룸 + 기록 노드.

기록 노드가 탐색 결과를 받아 끝나면 launch 전체를 끝낸다.
예: ros2 launch icir_benchmark cleanroom_trial.launch.py hrs_method:=M2 source_seed:=50 output:=/tmp/trial
"""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, EmitEvent, IncludeLaunchDescription,
                            OpaqueFunction, RegisterEventHandler)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

from icir_cleanroom.hrs import METHODS
from icir_cleanroom.robot import NAMESPACE


def setup(context):
    value = lambda name: LaunchConfiguration(name).perform(context)
    output = Path(value('output')).expanduser().resolve()
    cleanroom = Path(get_package_share_directory('icir_cleanroom')) / 'launch/cleanroom.launch.py'

    recorder = Node(
        package='icir_benchmark',
        executable='cleanroom_trial_recorder',
        namespace=NAMESPACE,
        output='screen',
        parameters=[{'use_sim_time': True, 'output': str(output)}],
    )
    return [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(cleanroom)),
            launch_arguments=dict(
                hrs_method=value('hrs_method'),
                source_seed=value('source_seed'),
                headless=value('headless'),
                rviz='false',               # 여러 trial을 연속으로 돌리므로 RViz는 띄우지 않음
            ).items()),
        recorder,
        RegisterEventHandler(OnProcessExit(            # 기록 노드가 끝나면 = 탐색 결과를 기록했으면
            target_action=recorder,
            on_exit=[EmitEvent(event=Shutdown(reason='trial finished'))])),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('hrs_method', default_value='M3', choices=list(METHODS)),
        DeclareLaunchArgument('source_seed', default_value='50'),
        DeclareLaunchArgument('output', default_value='results/cleanroom_gas/trial'),
        DeclareLaunchArgument('headless', default_value='true'),
        OpaqueFunction(function=setup),
    ])

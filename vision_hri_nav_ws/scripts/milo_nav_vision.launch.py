"""Arranca la simulación de Milo y el barrido independiente de personas."""
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    args = {
        "map": "/ros2_ws/src/andesrobot_slam/maps/casa.yaml",
        "mundo": "robocup_casa",
        "x": "-6.5",
        "y": "-1.862",
        "yaw": "0.0",
        "params_file": "/tmp/milo-nav-vision.yaml",
        "gazebo_gui": "true",
        "rviz": "true",
    }
    original = Path(get_package_share_directory("andesrobot_bringup")) / "launch/sim_navigation.launch.py"
    return LaunchDescription([
        *(DeclareLaunchArgument(name, default_value=value) for name, value in args.items()),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(original)),
            launch_arguments={name: LaunchConfiguration(name) for name in args}.items(),
        ),
        Node(package="nav2_behaviors", executable="behavior_server", name="behavior_server_persona",
             parameters=[LaunchConfiguration("params_file")], output="screen",
             remappings=[("cmd_vel", "/nav/cmd_vel")]),
        Node(package="nav2_lifecycle_manager", executable="lifecycle_manager",
             name="lifecycle_manager_persona",
             parameters=[{"use_sim_time": True, "autostart": True,
                          "node_names": ["behavior_server_persona"]}], output="screen"),
    ])

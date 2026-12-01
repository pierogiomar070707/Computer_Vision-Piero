from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    package = 'robocup_vision'
    models = Path(get_package_share_directory(package)) / 'models'
    camera = LaunchConfiguration('camera_topic')
    sim_time = ParameterValue(LaunchConfiguration('camera_sim_time'), value_type=bool)
    return LaunchDescription([
        DeclareLaunchArgument('preview', default_value='false'),
        DeclareLaunchArgument('camera_topic', default_value='/camera/image_raw'),
        DeclareLaunchArgument('camera_sim_time', default_value='false'),
        Node(package=package, executable='milo_vision_view', output='screen',
             parameters=[{'camera_topic': camera}],
             condition=IfCondition(LaunchConfiguration('preview'))),
        Node(package=package, executable='person_registry', output='screen',
             parameters=[{'model_dir': str(models), 'publish_person_in_front': True,
                          'front_on_request': True,
                          'input_topic': camera, 'use_sim_time': sim_time}]),
        Node(package=package, executable='object_search', output='screen',
             parameters=[{'model_path': str(models / 'best.pt'), 'input_topic': camera, 'use_sim_time': sim_time}]),
        Node(package=package, executable='hri_vision_bridge', output='screen',
             parameters=[{'search_timeout': 65.0}]),
    ])

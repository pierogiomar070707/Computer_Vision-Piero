"""Iniciar cámara RGB y detector YOLO en ROS 2 (requiere ROS instalado)."""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    share = get_package_share_directory("robocup_vision")
    config = os.path.join(share, "config", "ros_params.yaml")
    return LaunchDescription([
        DeclareLaunchArgument("model_path", default_value="",
                              description="Ruta absoluta a best.pt o best.onnx (obligatoria)"),
        DeclareLaunchArgument("camera_index", default_value="0"),
        Node(package="robocup_vision", executable="camera_node", name="robocup_camera",
             output="screen", parameters=[config, {"camera_index": ParameterValue(LaunchConfiguration("camera_index"), value_type=int)}]),
        Node(package="robocup_vision", executable="yolo_node", name="robocup_yolo",
             output="screen", parameters=[config, {"model_path": LaunchConfiguration("model_path")}]),
    ])

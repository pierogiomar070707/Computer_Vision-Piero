from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(package="hri_speech", executable="stt_node", output="screen"),
        Node(package="hri_speech", executable="tts_node", output="screen",
             parameters=[{"modelo_piper": "/hri-src/models/piper/en_US-lessac-medium.onnx"}]),
        Node(package="hri_speech", executable="dialogo_milo", output="screen"),
    ])

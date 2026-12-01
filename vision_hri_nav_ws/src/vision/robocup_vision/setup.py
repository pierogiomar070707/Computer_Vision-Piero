from glob import glob
from setuptools import find_packages, setup
import os

package_name = "robocup_vision"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "launch"), glob("launch/*.launch.py")),
        (os.path.join("share", package_name, "config"), glob("config/*.yaml")),
        (os.path.join("share", package_name, "config"), glob("config/*.json")),
        (os.path.join("share", package_name, "models"), glob("models/*.pt") + glob("models/*.onnx") + glob("models/*LICENSE*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="RoboCup Computer Vision",
    maintainer_email="team@example.invalid",
    description="Detección YOLO y cámara RGB para RoboCup: modo Python y ROS 2",
    license="MIT",
    entry_points={
        "console_scripts": [
            "milo_vision_view = robocup_vision.milo_vision_view:main",
            "camera_node = robocup_vision.camera_node:main",
            "yolo_node = robocup_vision.yolo_node:main",
            "object_search = robocup_vision.object_search:main",
            "search_demo = robocup_vision.search_demo:main",
            "person_registry = robocup_vision.person_registry:main",
            "person_demo = robocup_vision.person_demo:main",
            "hri_vision_bridge = robocup_vision.hri_vision_bridge:main",
            "vision_ab_demo = robocup_vision.vision_ab_demo:main",
            "webcam_yolo = robocup_vision.webcam:main",
            "check_camera = robocup_vision.camera_test:main",
        ]
    },
)

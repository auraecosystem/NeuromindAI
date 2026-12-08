from setuptools import find_packages, setup
from glob import glob
import os

package_name = "neurobot_ros2"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    package_dir={package_name: "nodes"},
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "launch"), glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="NeuromindAI Maintainers",
    maintainer_email="maintainers@localhost",
    description="ROS 2 nodes for the NeuromindAI robotics research project.",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "lidar_node = neurobot_ros2.lidar_node:main",
            "motor_node = neurobot_ros2.motor_node:main",
            "swarm_node = neurobot_ros2.swarm_node:main",
        ],
    },
)

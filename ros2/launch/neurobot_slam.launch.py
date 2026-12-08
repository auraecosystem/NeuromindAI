from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    """Launch the ROS 2 nodes currently implemented in this repository."""
    return LaunchDescription(
        [
            Node(
                package="neurobot_ros2",
                executable="lidar_node",
                name="lidar_node",
                output="screen",
            ),
            Node(
                package="neurobot_ros2",
                executable="motor_node",
                name="motor_node",
                output="screen",
            ),
            Node(
                package="neurobot_ros2",
                executable="swarm_node",
                name="swarm_node",
                output="screen",
            ),
        ]
    )

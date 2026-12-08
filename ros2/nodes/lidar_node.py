import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan


class LidarPublisher(Node):
    """Publish a deterministic synthetic scan until a real driver is integrated."""

    def __init__(self):
        super().__init__("lidar_node")
        self.declare_parameter("publish_rate_hz", 10.0)
        self.declare_parameter("sample_count", 360)
        self.declare_parameter("range_min", 0.12)
        self.declare_parameter("range_max", 8.0)
        self.declare_parameter("frame_id", "laser_frame")

        self.publish_rate_hz = float(self.get_parameter("publish_rate_hz").value)
        self.sample_count = int(self.get_parameter("sample_count").value)
        self.range_min = float(self.get_parameter("range_min").value)
        self.range_max = float(self.get_parameter("range_max").value)
        self.frame_id = str(self.get_parameter("frame_id").value)

        if self.publish_rate_hz <= 0:
            raise ValueError("publish_rate_hz must be greater than zero")
        if self.sample_count < 2:
            raise ValueError("sample_count must be at least 2")
        if self.range_min < 0 or self.range_max <= self.range_min:
            raise ValueError("range bounds must satisfy 0 <= range_min < range_max")

        self.publisher = self.create_publisher(LaserScan, "lidar", 10)
        self.timer = self.create_timer(1.0 / self.publish_rate_hz, self.publish_scan)
        self.get_logger().warning(
            "Publishing synthetic LiDAR data; no physical sensor driver is connected"
        )

    def publish_scan(self):
        scan_time = 1.0 / self.publish_rate_hz
        angle_min = -math.pi
        angle_max = math.pi
        angle_increment = (angle_max - angle_min) / (self.sample_count - 1)
        midpoint = (self.range_min + self.range_max) / 2.0
        amplitude = (self.range_max - self.range_min) * 0.1

        msg = LaserScan()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.angle_min = angle_min
        msg.angle_max = angle_max
        msg.angle_increment = angle_increment
        msg.time_increment = scan_time / self.sample_count
        msg.scan_time = scan_time
        msg.range_min = self.range_min
        msg.range_max = self.range_max
        msg.ranges = [
            midpoint + amplitude * math.sin(index * angle_increment * 3.0)
            for index in range(self.sample_count)
        ]
        self.publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = LidarPublisher()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

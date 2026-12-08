import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import serial
from serial import SerialException


class MotorSubscriber(Node):
    def __init__(self):
        super().__init__("motor_node")
        self.declare_parameter("serial_port", "/dev/ttyUSB0")
        self.declare_parameter("baud_rate", 115200)
        self.serial_connection = None

        port = self.get_parameter("serial_port").value
        baud_rate = self.get_parameter("baud_rate").value
        try:
            self.serial_connection = serial.Serial(port, baud_rate, timeout=1)
            self.get_logger().info(
                f"Motor serial connection opened on {port} at {baud_rate} baud"
            )
        except SerialException as exc:
            self.get_logger().error(
                f"Motor serial connection unavailable ({port}): {exc}. "
                "Motor commands will be ignored until the node is restarted "
                "with a valid device."
            )

        self.subscription = self.create_subscription(
            String, "motor_commands", self.listener_callback, 10
        )

    def listener_callback(self, msg):
        if self.serial_connection is None:
            self.get_logger().warning(
                "Ignoring motor command: no serial device is connected"
            )
            return
        try:
            self.serial_connection.write((msg.data + "\n").encode("utf-8"))
        except SerialException as exc:
            self.get_logger().error(f"Motor command write failed: {exc}")

    def destroy_node(self):
        if self.serial_connection is not None:
            self.serial_connection.close()
            self.serial_connection = None
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MotorSubscriber()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

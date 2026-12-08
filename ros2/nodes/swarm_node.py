import json

import paho.mqtt.client as mqtt
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan


class SwarmNode(Node):
    def __init__(self):
        super().__init__("swarm_node")
        self.declare_parameter("mqtt_broker", "localhost")
        self.declare_parameter("mqtt_port", 1883)
        self.declare_parameter("mqtt_client_id", "neurobot01")

        broker = self.get_parameter("mqtt_broker").value
        port = self.get_parameter("mqtt_port").value
        client_id = self.get_parameter("mqtt_client_id").value

        self.mqtt_client = mqtt.Client(client_id=client_id)
        self.mqtt_connected = False
        try:
            self.mqtt_client.connect(broker, port, keepalive=30)
            self.mqtt_client.loop_start()
            self.mqtt_connected = True
            self.get_logger().info(f"Connected to MQTT broker {broker}:{port}")
        except (OSError, mqtt.MQTTException) as exc:
            self.get_logger().warning(
                f"MQTT broker unavailable at {broker}:{port}: {exc}. "
                "Swarm telemetry will be skipped."
            )

        self.create_subscription(LaserScan, "lidar", self.lidar_callback, 10)

    def lidar_callback(self, msg):
        if not self.mqtt_connected:
            return
        payload = json.dumps({"lidar": list(msg.ranges)})
        try:
            result = self.mqtt_client.publish("neurobot/swarm", payload)
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                self.get_logger().warning(
                    f"MQTT publish returned status {result.rc}"
                )
        except mqtt.MQTTException as exc:
            self.get_logger().error(f"MQTT publish failed: {exc}")

    def destroy_node(self):
        if self.mqtt_connected:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
            self.mqtt_connected = False
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = SwarmNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

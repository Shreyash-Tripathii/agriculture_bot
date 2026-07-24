import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import CompressedImage  # 1. Import CompressedImage message

import cv2
from cv_bridge import CvBridge  # 2. Import CvBridge
from ultralytics import YOLO
from collections import Counter

class CapsicumTrackerNode(Node):
    def __init__(self):
        super().__init__('capsicum_tracker_node')

        # Initialize CV Bridge for converting ROS images to OpenCV
        self.bridge = CvBridge()

        # 1. INITIALIZE ROS 2 PUBLISHER
        self.publisher_ = self.create_publisher(String, 'ripeness_result', 10)

        # 2. LOAD YOLO ONNX MODEL
        model_path = 'ripeness.pt'
        self.get_logger().info(f"Loading model from {model_path}...")
        self.model = YOLO(model_path, task='detect')

        # 3. INITIALIZE ROS 2 COMPRESSED IMAGE SUBSCRIBER
        # Replaces cv2.VideoCapture and the timer-driven loop
        self.subscription = self.create_subscription(
            CompressedImage,
            '/image_raw/compressed',
            self.image_callback,
            10
        )

        # 4. INITIALIZE ACCUMULATION VARIABLES
        self.seen_track_ids = set()
        self.total_counts = Counter()

        self.get_logger().info("Node started. Subscribed to '/image_raw/compressed'. OpenCV Window open...")

    def image_callback(self, msg):
        try:
            # Convert ROS 2 CompressedImage to OpenCV BGR Image
            frame = self.bridge.compressed_imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f"Failed to convert compressed image: {str(e)}")
            return

        # Run YOLO Tracking
        results = self.model.track(frame, persist=True, conf=0.5, verbose=False)
        
        # Get frame with bounding boxes
        annotated_frame = results[0].plot()

        # Update continuous Counter tracking
        if results[0].boxes.id is not None:
            track_ids = results[0].boxes.id.int().cpu().tolist()
            class_ids = results[0].boxes.cls.int().cpu().tolist()
            
            for track_id, class_id in zip(track_ids, class_ids):
                if track_id not in self.seen_track_ids:
                    self.seen_track_ids.add(track_id)
                    class_name = results[0].names[class_id]
                    self.total_counts[class_name] += 1

        # --- DRAW TEXT OVERLAY ON OPENCV WINDOW ---
        y_offset = 35
        # Header
        cv2.putText(annotated_frame, "Total Counts:", (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
        cv2.putText(annotated_frame, "Total Counts:", (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        y_offset += 35

        # Format ROS 2 String Message data
        if not self.total_counts:
            msg_str = "none:0"
            cv2.putText(annotated_frame, msg_str, (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
            cv2.putText(annotated_frame, msg_str, (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        else:
            msg_str = ", ".join([f"{label}:{count}" for label, count in self.total_counts.items()])
            
            # Display each active counter on a new line on the video
            for label, count in self.total_counts.items():
                text = f"{label}:{count}"
                cv2.putText(annotated_frame, text, (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
                cv2.putText(annotated_frame, text, (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                y_offset += 35

        # --- PUBLISH TO ROS 2 ---
        ros_msg = String()
        ros_msg.data = msg_str
        self.publisher_.publish(ros_msg)

        # --- SHOW WINDOW ---
        cv2.imshow("Capsicum Live Tracking & ROS2 Publisher", annotated_frame)
        
        # cv2.waitKey(1) handles the GUI window refresh cycle
        cv2.waitKey(1)

    def cleanup(self):
        # cv2.VideoCapture release is removed as ROS handles the incoming stream now
        cv2.destroyAllWindows()

def main(args=None):
    rclpy.init(args=args)
    node = CapsicumTrackerNode()
    
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        node.cleanup()
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
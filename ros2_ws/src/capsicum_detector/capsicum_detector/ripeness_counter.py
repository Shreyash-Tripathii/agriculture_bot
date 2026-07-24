import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from ultralytics import YOLO
from collections import defaultdict

class YoloTrackerNode(Node):
    def __init__(self):
        super().__init__('yolo_tracker_node')
        
        # ==============================
        # LOAD YOLO MODEL
        # ==============================
        self.model = YOLO("best.pt")
        self.labels_dict = self.model.names  
        self.counted_ids = defaultdict(set)

        # ==============================
        # ROS 2 SUBSCRIPTION
        # ==============================
        self.subscription = self.create_subscription(
            CompressedImage,
            '/image_raw/compressed',
            self.image_callback,
            10  # QoS profile depth
        )
        
        self.get_logger().info("✅ ROS 2 Node active. Listening to /image_raw/compressed.")
        self.get_logger().info("Press Ctrl+C in the terminal to quit.")

    def image_callback(self, msg):
        # ==============================
        # DECODE COMPRESSED IMAGE
        # ==============================
        # Convert byte array to numpy array, then decode it into an OpenCV format
        np_arr = np.frombuffer(msg.data, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        
        if frame is None:
            self.get_logger().error("❌ Failed to decode compressed frame.")
            return

        frame = cv2.resize(frame, (640, 480))

        # ==============================
        # YOLO INFERENCE & TRACKING
        # ==============================
        results = self.model.track(frame, persist=True, conf=0.4, verbose=False)

        if results[0].boxes.id is not None:
            boxes = results[0].boxes.xyxy.cpu().numpy().astype(int)
            track_ids = results[0].boxes.id.cpu().numpy().astype(int)
            class_indices = results[0].boxes.cls.cpu().numpy().astype(int)

            for box, track_id, cls_idx in zip(boxes, track_ids, class_indices):
                label = self.labels_dict[cls_idx]
                self.counted_ids[label].add(track_id)

                # Draw bounding box
                x1, y1, x2, y2 = box
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(frame, f"{label} ID:{track_id}", 
                            (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 
                            0.5, (0, 255, 0), 2)

        # ==============================
        # ON-SCREEN DIALOG BOX UI
        # ==============================
        overlay = frame.copy()
        dialog_height = 50 + (len(self.labels_dict) * 30)
        cv2.rectangle(overlay, (10, 10), (280, dialog_height), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)

        cv2.putText(frame, "DETECTION COUNTS:", (20, 35), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # ==============================
        # FORMATTED OUTPUT
        # ==============================
        y_offset = 65
        for label in self.labels_dict.values():
            count = len(self.counted_ids[label])
            output_str = f"{label}:{count}"
            
            # 1. Print to terminal
            print(output_str)
            
            # 2. Draw text inside the video feed dialog box
            cv2.putText(frame, output_str, (20, y_offset), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            y_offset += 30

        # Show the video feed with the dialog box overlay
        cv2.imshow("Capsicum Detector - Live Feed", frame)
        
        # cv2.waitKey is necessary to refresh the GUI window
        cv2.waitKey(1)

def main(args=None):
    rclpy.init(args=args)
    node = YoloTrackerNode()
    
    try:
        rclpy.spin(node) # Keeps the node alive to wait for callbacks
    except KeyboardInterrupt:
        node.get_logger().info("Shutting down node...")
    finally:
        node.destroy_node()
        cv2.destroyAllWindows()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
import cv2
import numpy as np
import pandas as pd
import threading
import tkinter as tk
from ultralytics import YOLO
from collections import Counter
from scipy.spatial import KDTree

# ==============================
# ROS 2 & CV Bridge Imports
# ==============================
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import CompressedImage
from cv_bridge import CvBridge

# ==============================
# Load XKCD Color Dataset
# ==============================
colors_df = pd.read_csv("XKCDcolors_balanced.csv")
colors_df = colors_df[['red', 'green', 'blue', 'colorname']]

rgb_values = colors_df[['red', 'green', 'blue']].values
color_names = colors_df['colorname'].values
color_tree = KDTree(rgb_values)

def get_closest_color_name(rgb):
    _, idx = color_tree.query(rgb)
    return color_names[idx]

def normalize_capsicum_color(color):
    c = color.lower()
    if "green" in c:
        return "Green Capsicum"
    if "red" in c:
        return "Red Capsicum"
    if "yellow" in c:
        return "Yellow Capsicum"
    if "orange" in c:
        return "Orange Capsicum"
    return None

# ==============================
# Load YOLO Model
# ==============================
model = YOLO("/home/shreyash-tripathi/ros2_ws/src/capsicum_detector/capsicum_detector/best.onnx")

# ==============================
# Shared Data & Thread Locks
# ==============================
counter = Counter()
counted_track_ids = set()
data_lock = threading.Lock()  # Protects counter and counted_track_ids across threads
running = True

# ==============================
# ROS 2 Capsicum Node Class
# ==============================
class CapsicumSubscriberNode(Node):
    def __init__(self):
        super().__init__('capsicum_processor_node')
        self.bridge = CvBridge()
        
        # ROS 2 Publisher
        self.ros_pub = self.create_publisher(String, '/capsicum_detection', 10)
        
        # ROS 2 Compressed Image Subscriber (Replaces cv2.VideoCapture)
        self.subscription = self.create_subscription(
            CompressedImage,
            '/image_raw/compressed',
            self.image_callback,
            10
        )
        
        # Publish counts at 2 Hz
        self.ros_timer = self.create_timer(0.5, self.publish_ros_counts)
        self.get_logger().info("ROS 2 Subscriber Node initiated. Awaiting compressed images...")

    def publish_ros_counts(self):
        """Timer callback to publish current counts safely to ROS 2."""
        msg = String()
        with data_lock:
            if len(counter) == 0:
                msg.data = "None:0"
            else:
                msg.data = ", ".join([f"{k}:{v}" for k, v in counter.items()])
        
        self.ros_pub.publish(msg)

    def image_callback(self, msg):
        """Processes each incoming compressed video frame."""
        global running
        if not running:
            return

        try:
            # Convert ROS 2 CompressedImage directly to an OpenCV BGR frame
            frame = self.bridge.compressed_imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f"Failed to decode incoming image frame: {str(e)}")
            return

        # Resize standard frame to pipeline dimensions
        frame = cv2.resize(frame, (640, 480))

        # Track Frame with YOLO
        results = model.track(frame, persist=True, conf=0.4, verbose=False)

        for r in results:
            if r.boxes.id is None:
                continue

            boxes = r.boxes.xyxy.cpu().numpy()
            track_ids = r.boxes.id.cpu().numpy().astype(int)

            for box, track_id in zip(boxes, track_ids):
                x1, y1, x2, y2 = map(int, box)

                roi = frame[y1:y2, x1:x2]
                if roi.size == 0:
                    continue

                h, w, _ = roi.shape
                cx1, cx2 = int(w * 0.3), int(w * 0.7)
                cy1, cy2 = int(h * 0.3), int(h * 0.7)
                center_roi = roi[cy1:cy2, cx1:cx2]

                if center_roi.size == 0:
                    continue

                hsv = cv2.cvtColor(center_roi, cv2.COLOR_BGR2HSV)
                if hsv[:, :, 1].mean() < 40:
                    continue

                avg_bgr = center_roi.mean(axis=(0, 1))
                avg_rgb = avg_bgr[::-1]

                raw_color = get_closest_color_name(avg_rgb)
                final_color = normalize_capsicum_color(raw_color)

                if final_color is None:
                    continue

                # Thread-safe read/write operations to shared tracking variables
                with data_lock:
                    if track_id not in counted_track_ids:
                        counter[final_color] += 1
                        counted_track_ids.add(track_id)

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(
                    frame,
                    f"ID {track_id} | {final_color}",
                    (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

        cv2.imshow("Capsicum Detection Feed", frame)
        
        # Window cycle management
        if cv2.waitKey(1) & 0xFF == ord('q'):
            on_closing()

# ==============================
# TKINTER DASHBOARD SETUP
# ==============================
root = tk.Tk()
root.title("Capsicum Live Counter Dashboard")
root.geometry("300x300")

label_title = tk.Label(root, text="Live Capsicum Count", font=("Arial", 14))
label_title.pack(pady=10)

text_box = tk.Text(root, font=("Arial", 12))
text_box.pack(fill=tk.BOTH, expand=True)

def update_dashboard():
    text_box.delete("1.0", tk.END)

    with data_lock:
        if len(counter) == 0:
            text_box.insert(tk.END, "No detections yet...\n")
        else:
            for k, v in counter.items():
                text_box.insert(tk.END, f"{k} : {v}\n")

    if running:
        root.after(500, update_dashboard)

# Handle global ROS runtime storage for cleanup references
ros_node = None

def on_closing():
    """Handles clean shutdown across UI threads, video frames, and ROS 2 middleware."""
    global running, ros_node
    if running:
        print("🛑 Shutting down gracefully...")
        running = False
        cv2.destroyAllWindows()
        if ros_node:
            ros_node.destroy_node()
        rclpy.try_shutdown()
        root.destroy()

root.protocol("WM_DELETE_WINDOW", on_closing)

def ros_spin_loop():
    """Dedicated background thread loop for ROS execution spinning."""
    global ros_node
    rclpy.init(args=None)
    ros_node = CapsicumSubscriberNode()
    try:
        rclpy.spin(ros_node)
    except Exception as e:
        print(f"Exception inside ROS Spin thread: {e}")

# ==============================
# THREAD MANAGEMENT ENTRY
# ==============================
# Run ROS operations continuously in a daemon context
threading.Thread(target=ros_spin_loop, daemon=True).start()

# Start Tkinter event handler stack on core execution loop (Main thread required)
update_dashboard()
try:
    root.mainloop()
except KeyboardInterrupt:
    on_closing()
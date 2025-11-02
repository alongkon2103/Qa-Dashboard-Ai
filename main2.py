import cv2
import numpy as np
import os
import time
import requests
import json
from pathlib import Path
import subprocess
import platform
import base64
import asyncio
import websockets
import threading

class NetworkShareManager:
    """จัดการการเชื่อมต่อ Network Share"""
    
    @staticmethod
    def connect_network_share(share_path, username, password):
        """
        เชื่อมต่อกับ Network Share (Windows)
        share_path: เช่น '\\\\203.159.94.6\\SharedFolder'
        username: ชื่อผู้ใช้
        password: รหัสผ่าน
        """
        if platform.system() != 'Windows':
            print("⚠ การเชื่อมต่อ Network Share รองรับเฉพาะ Windows")
            return False
        
        try:
            # ลบการเชื่อมต่อเดิม (ถ้ามี)
            subprocess.run(['net', 'use', share_path, '/delete'], 
                         capture_output=True, text=True)
            
            # เชื่อมต่อใหม่
            cmd = ['net', 'use', share_path, f'/user:{username}', password]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"✓ เชื่อมต่อ Network Share สำเร็จ: {share_path}")
                return True
            else:
                print(f"✗ เชื่อมต่อ Network Share ล้มเหลว: {result.stderr}")
                return False
                
        except Exception as e:
            print(f"✗ Error: {e}")
            return False
    
    @staticmethod
    def disconnect_network_share(share_path):
        """ตัดการเชื่อมต่อ Network Share"""
        if platform.system() != 'Windows':
            return False
        
        try:
            subprocess.run(['net', 'use', share_path, '/delete'], 
                         capture_output=True, text=True)
            print(f"✓ ตัดการเชื่อมต่อ: {share_path}")
            return True
        except:
            return False


class ProductQualityDetector:
    def __init__(self, product_name, data_folder="data", use_network=False):
        """
        สร้าง Product Quality Detector
        product_name: ชื่อสินค้าที่ต้องการตรวจจับ
        data_folder: โฟลเดอร์หลักที่เก็บข้อมูล (รองรับ UNC path)
        use_network: ถ้า True จะใช้ data_folder โดยตรง (สำหรับ network share)
        """
        self.product_name = product_name
        self.data_folder = data_folder
        self.use_network = use_network
        self.good_images = []
        self.bad_images = []
        
        # ใช้ ORB detector - เพิ่มจำนวน features
        self.detector = cv2.ORB_create(nfeatures=2000, scaleFactor=1.2, nlevels=8)
        
        # สร้าง Brute Force Matcher
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        
        # โหลดรูปอ้างอิง
        self.load_reference_images()
    
    def load_reference_images(self):
        """โหลดรูปอ้างอิงจากโฟลเดอร์ good และ bad"""
        # ถ้าใช้ network share ให้ใช้ path โดยตรง
        if self.use_network:
            product_path = self.data_folder
        else:
            # Local folder - เพิ่มชื่อสินค้า
            if isinstance(self.data_folder, str) and self.data_folder.startswith('\\\\'):
                product_path = os.path.join(self.data_folder, self.product_name)
            else:
                product_path = Path(self.data_folder) / self.product_name
        
        # เช็คว่า path มีอยู่จริง
        if isinstance(product_path, Path):
            if not product_path.exists():
                print(f"✗ ไม่พบโฟลเดอร์สินค้า: {product_path}")
                return False
        else:
            if not os.path.exists(product_path):
                print(f"✗ ไม่พบโฟลเดอร์สินค้า: {product_path}")
                return False
        
        # โหลดรูป Good
        good_path = os.path.join(product_path, "good") if isinstance(product_path, str) else product_path / "good"
        bad_path = os.path.join(product_path, "bad") if isinstance(product_path, str) else product_path / "bad"
        
        image_extensions = ['.jpg', '.jpeg', '.png', '.bmp']
        
        # โหลด Good images
        if os.path.exists(good_path):
            files = os.listdir(good_path) if isinstance(good_path, str) else list(good_path.iterdir())
            for file_item in files:
                if isinstance(good_path, str):
                    file_path = os.path.join(good_path, file_item)
                    file_ext = os.path.splitext(file_item)[1].lower()
                    file_name = os.path.splitext(file_item)[0]
                else:
                    file_path = str(file_item)
                    file_ext = file_item.suffix.lower()
                    file_name = file_item.stem
                
                if file_ext in image_extensions:
                    img = cv2.imread(file_path)
                    if img is not None:
                        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                        kp, des = self.detector.detectAndCompute(gray, None)
                        
                        if des is not None:
                            self.good_images.append({
                                'name': file_name,
                                'keypoints': kp,
                                'descriptors': des,
                                'image': img
                            })
                            print(f"✓ โหลดรูป Good: {file_name}")
        
        # โหลด Bad images
        if os.path.exists(bad_path):
            files = os.listdir(bad_path) if isinstance(bad_path, str) else list(bad_path.iterdir())
            for file_item in files:
                if isinstance(bad_path, str):
                    file_path = os.path.join(bad_path, file_item)
                    file_ext = os.path.splitext(file_item)[1].lower()
                    file_name = os.path.splitext(file_item)[0]
                else:
                    file_path = str(file_item)
                    file_ext = file_item.suffix.lower()
                    file_name = file_item.stem
                
                if file_ext in image_extensions:
                    img = cv2.imread(file_path)
                    if img is not None:
                        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                        kp, des = self.detector.detectAndCompute(gray, None)
                        
                        if des is not None:
                            self.bad_images.append({
                                'name': file_name,
                                'keypoints': kp,
                                'descriptors': des,
                                'image': img
                            })
                            print(f"✓ โหลดรูป Bad: {file_name}")
        
        print(f"\n=== สรุปการโหลดรูปอ้างอิง ===")
        if self.use_network:
            print(f"Network Path: {self.data_folder}")
        else:
            print(f"สินค้า: {self.product_name}")
        print(f"รูป Good: {len(self.good_images)} รูป")
        print(f"รูป Bad: {len(self.bad_images)} รูป")
        
        if len(self.good_images) == 0 and len(self.bad_images) == 0:
            print("✗ ไม่มีรูปอ้างอิงเลย!")
            return False
        
        return True
    
    def detect_and_classify(self, frame, min_matches=15):
        """
        ตรวจจับและจำแนกสินค้าว่าเป็น Good หรือ Bad
        Returns: (quality, confidence, match_count, bbox)
        quality: 'good', 'bad', หรือ None
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        kp, des = self.detector.detectAndCompute(gray, None)
        
        if des is None:
            return None, 0, 0, None
        
        # เช็คกับรูป Good
        best_good_score = 0
        best_good_matches = None
        best_good_kp = None
        
        for ref in self.good_images:
            matches = self.matcher.match(ref['descriptors'], des)
            matches = sorted(matches, key=lambda x: x.distance)
            good_matches = [m for m in matches[:30] if m.distance < 40]
            
            if len(good_matches) > best_good_score:
                best_good_score = len(good_matches)
                best_good_matches = good_matches
                best_good_kp = ref['keypoints']
        
        # เช็คกับรูป Bad
        best_bad_score = 0
        best_bad_matches = None
        best_bad_kp = None
        
        for ref in self.bad_images:
            matches = self.matcher.match(ref['descriptors'], des)
            matches = sorted(matches, key=lambda x: x.distance)
            good_matches = [m for m in matches[:30] if m.distance < 40]
            
            if len(good_matches) > best_bad_score:
                best_bad_score = len(good_matches)
                best_bad_matches = good_matches
                best_bad_kp = ref['keypoints']
        
        # ตัดสินใจว่าเป็น Good หรือ Bad
        quality = None
        confidence = 0
        match_count = 0
        bbox = None
        selected_matches = None
        selected_kp = None
        
        if best_good_score >= min_matches or best_bad_score >= min_matches:
            if best_good_score > best_bad_score:
                quality = 'good'
                match_count = best_good_score
                confidence = (best_good_score / (best_good_score + best_bad_score + 0.001)) * 100
                selected_matches = best_good_matches
                selected_kp = best_good_kp
            elif best_bad_score > best_good_score:
                quality = 'bad'
                match_count = best_bad_score
                confidence = (best_bad_score / (best_good_score + best_bad_score + 0.001)) * 100
                selected_matches = best_bad_matches
                selected_kp = best_bad_kp
            else:
                quality = None
        
        # คำนวณ bounding box
        if quality and selected_matches and selected_kp and len(selected_matches) >= 4:
            src_pts = np.float32([selected_kp[m.queryIdx].pt for m in selected_matches])
            dst_pts = np.float32([kp[m.trainIdx].pt for m in selected_matches])
            
            if len(dst_pts) >= 4:
                x_min, y_min = np.int32(dst_pts.min(axis=0))
                x_max, y_max = np.int32(dst_pts.max(axis=0))
                
                padding = 20
                x_min = max(0, x_min - padding)
                y_min = max(0, y_min - padding)
                x_max = min(frame.shape[1], x_max + padding)
                y_max = min(frame.shape[0], y_max + padding)
                
                bbox = (x_min, y_min, x_max, y_max)
        
        return quality, confidence, match_count, bbox


class TaskAPIManager:
    def __init__(self, base_url="http://203.159.94.6:3000"):
        """
        จัดการการเชื่อมต่อกับ API
        base_url: URL ของ API server
        """
        self.base_url = base_url
        self.task_id = None
        self.task_data = None
        self.last_sync_time = 0
        self.sync_interval = 5
        self.username = 'aiqc'
        self.password = 'aiqc3110'
    
    def _get_auth_headers(self):
        """สร้าง headers พร้อม Basic Authentication"""
        credentials = f"{self.username}:{self.password}"
        encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
        
        return {
            'Authorization': f'Basic {encoded_credentials}',
            'accept': 'application/json',
            'Content-Type': 'application/json'
        }
    
    def get_current_task(self):
        """ดึงข้อมูล task ปัจจุบันจาก API"""
        try:
            url = f"{self.base_url}/task/"
            headers = self._get_auth_headers()
            response = requests.get(url, headers=headers, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                if data and len(data) > 0:
                    current_tasks = [t for t in data if t.get('state') == 'Current']
                    if current_tasks:
                        self.task_data = current_tasks[0]
                    else:
                        self.task_data = data[0]
                    
                    self.task_id = self.task_data.get('id')
                    print(f"✓ ดึงข้อมูล Task สำเร็จ: {self.task_data.get('name')} (Count: {self.task_data.get('count')})")
                    return self.task_data
                else:
                    print("! ไม่พบ Task ในระบบ")
                    return None
            else:
                print(f"✗ Error: API response code {response.status_code}")
                print(f"Response: {response.text}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"✗ ไม่สามารถเชื่อมต่อ API ได้: {e}")
            return None
    
    def update_task_count(self, total_count, good_count, bad_count):
        """อัพเดท count ไปยัง API"""
        if not self.task_id or not self.task_data:
            print("✗ ไม่มีข้อมูล Task ให้อัพเดท")
            return False
        
        try:
            url = f"{self.base_url}/task/{self.task_id}"
            
            # Payload ตามที่ API ต้องการ
            payload = {
                "count": total_count,
                "good_count": good_count,
                "bad_count": bad_count
            }
            
            headers = self._get_auth_headers()
            
            response = requests.put(url, json=payload, headers=headers, timeout=5)
            
            if response.status_code == 200:
                self.task_data['count'] = total_count
                self.task_data['good_count'] = good_count
                self.task_data['bad_count'] = bad_count
                print(f"✓ อัพเดท Count สำเร็จ - Total: {total_count}, Good: {good_count}, Bad: {bad_count}")
                return True
            else:
                print(f"✗ Error: API response code {response.status_code}")
                print(f"Response: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"✗ ไม่สามารถอัพเดท API ได้: {e}")
            return False
    
    def should_sync(self):
        """เช็คว่าถึงเวลาที่ควร sync ข้อมูลกับ API หรือยัง"""
        current_time = time.time()
        if current_time - self.last_sync_time >= self.sync_interval:
            self.last_sync_time = current_time
            return True
        return False
    
    def check_should_stop(self):
        """
        ตรวจสอบว่าควรหยุดโปรแกรมหรือไม่
        Returns: (should_stop, reason)
        """
        if not self.task_data:
            return False, None
        
        if self.task_data.get('status') == 'Stop':
            return True, "Task status is 'Stop'"
        
        count = self.task_data.get('count', 0)
        goal = self.task_data.get('goal', 0)
        if goal > 0 and count >= goal:
            try:
                url = f"{self.base_url}/task/{self.task_id}"
                    
                payload = {
                    "status": "Stop",
                    "state": "Completed"
                }
                
                headers = self._get_auth_headers()
                    
                response = requests.put(url, json=payload, headers=headers, timeout=5)
                
                if response.status_code != 200:
                    print(f"✗ Error updating task status: {response.status_code}")
                    print(f"Response: {response.text}")
                        
            except requests.exceptions.RequestException as e:
                print(f"✗ ไม่สามารถอัพเดท API ได้: {e}")
                return False
            return True, f"Goal reached (Count: {count}, Goal: {goal})"
        
        return False, None


class WebSocketServer:
    """จัดการ WebSocket Server สำหรับส่งข้อมูล Real-time"""
    
    def __init__(self, host="localhost", port=8765):
        self.host = host
        self.port = port
        self.clients = set()
        self.server = None
        self.loop = None
        self.server_thread = None
        
    async def handler(self, websocket):
        """จัดการ Client ที่เชื่อมต่อเข้ามา"""
        self.clients.add(websocket)
        print(f"✓ Client เชื่อมต่อ: {websocket.remote_address}")
        try:
            async for message in websocket:
                pass  # รับข้อมูลจาก client (ถ้ามี)
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.remove(websocket)
            print(f"✗ Client ตัดการเชื่อมต่อ: {websocket.remote_address}")
    
    async def broadcast(self, data):
        """ส่งข้อมูลไปยัง Client ทั้งหมด"""
        if self.clients:
            websockets.broadcast(self.clients, json.dumps(data))
    
    def send_detection_result(self, quality, confidence, match_count, frame):
        """ส่งผลการตรวจจับผ่าน WebSocket"""
        if self.loop and self.clients:
            try:
                # Encode frame เป็น base64
                _, buffer = cv2.imencode('.jpg', frame)
                frame_b64 = base64.b64encode(buffer).decode('utf-8')
                
                data = {
                    "quality": quality,
                    "confidence": confidence,
                    "match_count": match_count,
                    "frame": frame_b64,
                    "timestamp": time.time()
                }
                
                asyncio.run_coroutine_threadsafe(
                    self.broadcast(data),
                    self.loop
                )
            except Exception as e:
                print(f"✗ Error sending WebSocket data: {e}")
    
    async def start_server_async(self):
        """เริ่ม WebSocket Server (async)"""
        self.loop = asyncio.get_event_loop()
        async with websockets.serve(self.handler, self.host, self.port):
            print(f"✓ WebSocket Server เริ่มทำงานที่ ws://{self.host}:{self.port}")
            await asyncio.Future()  # รันตลอด
    
    def start_server(self):
        """เริ่ม WebSocket Server ใน Thread แยก"""
        def run_server():
            asyncio.run(self.start_server_async())
        
        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()
        time.sleep(1)  # รอให้ server เริ่มทำงาน


def open_camera(camera_source):
    """เปิดกล้องจากแหล่งต่างๆ"""
    cap = cv2.VideoCapture(camera_source)
    
    if isinstance(camera_source, str):
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    
    return cap


def list_available_products(data_folder="data"):
    """แสดงรายการสินค้าที่มีในโฟลเดอร์"""
    # รองรับ UNC path
    if isinstance(data_folder, str) and data_folder.startswith('\\\\'):
        if not os.path.exists(data_folder):
            return []
        
        products = []
        for item in os.listdir(data_folder):
            item_path = os.path.join(data_folder, item)
            if os.path.isdir(item_path):
                good_path = os.path.join(item_path, "good")
                bad_path = os.path.join(item_path, "bad")
                if os.path.exists(good_path) or os.path.exists(bad_path):
                    products.append(item)
        return products
    else:
        data_path = Path(data_folder)
        if not data_path.exists():
            return []
        
        products = []
        for item in data_path.iterdir():
            if item.is_dir():
                good_path = item / "good"
                bad_path = item / "bad"
                if good_path.exists() or bad_path.exists():
                    products.append(item.name)
        
        return products


def main():
    print("\n" + "="*50)
    print("  PRODUCT QUALITY DETECTION SYSTEM")
    print("="*50)
    
    # ===== เลือกแหล่งข้อมูล =====
    print("\n=== เลือกแหล่งข้อมูล ===")
    print("1. Local folder (data/)")
    print("2. Network Share (\\\\203.159.94.6\\SharedFolder\\task\\6903904725d93baa2219118b)")
    
    data_choice = input("\nเลือก (1-2) [Enter = 1]: ").strip() or "1"
    
    data_folder = "data"
    network_share = None
    use_network = False
    product_name = "unknown"
    
    if data_choice == "2":
        print("\n=== กำลังเชื่อมต่อ Network Share ===")
        network_share = r"\\203.159.94.6\SharedFolder"
        username = "root"
        password = "Alongkon2103!"
        data_folder = r"\\203.159.94.6\SharedFolder\task\6903904725d93baa2219118b"
        use_network = True
        
        # เชื่อมต่อ Network Share
        if not NetworkShareManager.connect_network_share(network_share, username, password):
            print("✗ ไม่สามารถเชื่อมต่อ Network Share - กลับไปใช้ local folder")
            data_folder = "data"
            network_share = None
            use_network = False
    
    # ถ้าใช้ Local folder ให้เลือกสินค้า
    if not use_network:
        # แสดงรายการสินค้าที่มี
        print("\n=== รายการสินค้าที่มีในระบบ ===")
        print(f"Data Folder: {data_folder}")
        available_products = list_available_products(data_folder)
        
        if len(available_products) == 0:
            print(f"✗ ไม่พบสินค้าในโฟลเดอร์ {data_folder}")
            print("\nโครงสร้างโฟลเดอร์ที่ต้องการ:")
            print("data/")
            print("  └── product_name/")
            print("      ├── good/")
            print("      │   ├── good1.jpg")
            print("      │   └── good2.jpg")
            print("      └── bad/")
            print("          ├── bad1.jpg")
            print("          └── bad2.jpg")
            return
        
        for i, product in enumerate(available_products, 1):
            print(f"{i}. {product}")
        
        # ให้ผู้ใช้เลือกสินค้า
        print("\n" + "-"*50)
        product_name = input("กรุณาใส่ชื่อสินค้าที่ต้องการตรวจสอบ: ").strip()
        
        if not product_name:
            print("✗ ไม่ได้ระบุชื่อสินค้า!")
            return
        
        if product_name not in available_products:
            print(f"⚠ สินค้า '{product_name}' ไม่อยู่ในระบบ แต่จะลองโหลดต่อไป...")
    else:
        # ใช้ Network Share - ดึงชื่อจาก path
        product_name = os.path.basename(data_folder)
        print(f"\n✓ ใช้ Network Share: {data_folder}")
    
    print("\n" + "="*50)
    print(f"  กำลังโหลดข้อมูลสินค้า: {product_name}")
    print("="*50)
    
    # สร้าง Product Quality Detector
    detector = ProductQualityDetector(product_name, data_folder, use_network)
    
    if len(detector.good_images) == 0 and len(detector.bad_images) == 0:
        print("\n✗ ไม่สามารถโหลดรูปอ้างอิงได้!")
        if network_share:
            NetworkShareManager.disconnect_network_share(network_share)
        return
    
    # ===== เลือกแหล่งวิดีโอ =====
    print("\n=== เลือกแหล่งกล้อง ===")
    print("1. Webcam (0)")
    print("2. OBS Virtual Camera (1)")
    print("3. IP Camera / RTSP")
    print("4. ไฟล์วิดีโอ")
    
    camera_choice = input("\nเลือก (1-4) [Enter = 1]: ").strip() or "1"
    
    if camera_choice == "1":
        CAMERA_SOURCE = 0
    elif camera_choice == "2":
        CAMERA_SOURCE = 1
    elif camera_choice == "3":
        url = input("ใส่ URL (RTSP/HTTP): ").strip()
        CAMERA_SOURCE = url if url else 0
    elif camera_choice == "4":
        path = input("ใส่ path ไฟล์: ").strip()
        CAMERA_SOURCE = path if path else 0
    else:
        CAMERA_SOURCE = 0
    
    print(f"\n=== กำลังเชื่อมต่อกับกล้อง: {CAMERA_SOURCE} ===")
    
    # เชื่อมต่อ API (Optional)
    print("\nต้องการเชื่อมต่อกับ API? (y/n) [Enter = n]: ", end="")
    use_api = input().strip().lower() == 'y'
    
    api_manager = None
    api_connected = False
    
    if use_api:
        print("\n=== กำลังเชื่อมต่อกับ API ===")
        api_manager = TaskAPIManager()
        task_data = api_manager.get_current_task()
        if task_data:
            should_stop, reason = api_manager.check_should_stop()
            if should_stop:
                print(f"\n⚠ {reason}")
                print("ไม่สามารถเริ่มงานได้ - กรุณาแก้ไขสถานะใน API ก่อนเริ่มงาน")
                if network_share:
                    NetworkShareManager.disconnect_network_share(network_share)
                return

            api_connected = True
            print("✓ เชื่อมต่อ API สำเร็จ - จะอัพเดททันทีเมื่อมีการนับ")
        else:
            print("✗ ไม่สามารถเชื่อมต่อ API - ทำงานในโหมด Offline")
            use_api = False
    
    # เปิด WebSocket Server
    print("\nต้องการเปิด WebSocket Server? (y/n) [Enter = y]: ", end="")
    use_websocket = input().strip().lower() != 'n'
    
    websocket_server = None
    if use_websocket:
        print("\n=== เริ่ม WebSocket Server ===")
        websocket_server = WebSocketServer()
        websocket_server.start_server()
    
    # เปิดกล้อง
    cap = open_camera(CAMERA_SOURCE)
    
    if not cap.isOpened():
        print("✗ ไม่สามารถเปิดกล้องได้!")
        if network_share:
            NetworkShareManager.disconnect_network_share(network_share)
        return
    
    print("\n" + "="*50)
    print("  เริ่มระบบตรวจจับคุณภาพสินค้า")
    print("="*50)
    print("กด 'q' เพื่อออก")
    print("กด 's' เพื่อบันทึกภาพ")
    print("กด 'r' เพื่อรีเซ็ตตัวนับ")
    if use_api:
        print("กด 'u' เพื่อ sync ข้อมูลกับ API")
    print("-"*50)
    
    # ตัวแปรสำหรับนับ
    frame_count = 0
    current_quality = None
    current_confidence = 0
    current_matches = 0
    current_bbox = None
    
    good_count = 0
    bad_count = 0
    
    detection_start_time = None
    is_detecting = False
    last_quality = None
    
    try:
        while True:
            ret, frame = cap.read()
            
            if not ret:
                print("✗ ไม่สามารถอ่านภาพจากกล้องได้!")
                cap.release()
                cap = open_camera(CAMERA_SOURCE)
                continue
            
            frame_count += 1
            
            if use_api and api_connected and api_manager and api_manager.should_sync():
                sync_data = api_manager.get_current_task()
                if sync_data:
                    api_connected = True
                    
                    should_stop, reason = api_manager.check_should_stop()
                    if should_stop:
                        print("\n" + "="*50)
                        print(f"⚠ {reason}")
                        print("กำลังปิดโปรแกรม...")
                        print("="*50)
                        break
                else:
                    api_connected = False
            
            if frame_count % 2 == 0:
                current_quality, current_confidence, current_matches, current_bbox = detector.detect_and_classify(frame)
            
            current_time = time.time()
            
            if current_quality:
                if not is_detecting or last_quality != current_quality:
                    detection_start_time = current_time
                    is_detecting = True
                    last_quality = current_quality
                else:
                    elapsed = current_time - detection_start_time
                    if elapsed >= 1.0:
                        if current_quality == 'good':
                            good_count += 1
                            print(f"✓ ตรวจพบสินค้า GOOD! (รวม: {good_count})")
                        else:
                            bad_count += 1
                            print(f"✗ ตรวจพบสินค้า BAD! (รวม: {bad_count})")
                        
                        # ส่งข้อมูลผ่าน WebSocket
                        if websocket_server:
                            print(f"📡 ส่งข้อมูลผ่าน WebSocket: {current_quality}")
                            websocket_server.send_detection_result(
                                current_quality,
                                current_confidence,
                                current_matches,
                                frame
                            )
                        
                        if use_api and api_connected and api_manager:
                            print(f"📤 กำลังส่งข้อมูลไป API...")
                            if api_manager.update_task_count(good_count + bad_count, good_count, bad_count):
                                should_stop, reason = api_manager.check_should_stop()
                                if should_stop:
                                    print("\n" + "="*50)
                                    print(f"⚠ {reason}")
                                    print("กำลังปิดโปรแกรม...")
                                    print("="*50)
                                    break
                            else:
                                print("✗ การส่ง API ล้มเหลว")
                        
                        detection_start_time = current_time
            else:
                is_detecting = False
                last_quality = None
            
            # วาด UI
            display_frame = frame.copy()
            
            if current_bbox:
                x_min, y_min, x_max, y_max = current_bbox
                if current_quality == 'good':
                    color = (0, 255, 0)
                    label = "GOOD"
                else:
                    color = (0, 0, 255)
                    label = "BAD"
                
                cv2.rectangle(display_frame, (x_min, y_min), (x_max, y_max), color, 3)
                
                label_text = f"{label} ({current_confidence:.1f}%)"
                (w, h), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
                cv2.rectangle(display_frame, (x_min, y_min - h - 10), (x_min + w, y_min), color, -1)
                cv2.putText(display_frame, label_text, (x_min, y_min - 5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            
            # แสดงสถานะ
            if current_quality:
                if current_quality == 'good':
                    status_text = "GOOD PRODUCT"
                    status_color = (0, 255, 0)
                else:
                    status_text = "BAD PRODUCT"
                    status_color = (0, 0, 255)
                
                cv2.putText(display_frame, status_text, (10, 60),
                           cv2.FONT_HERSHEY_SIMPLEX, 2, status_color, 3)
                
                if is_detecting and detection_start_time:
                    elapsed = current_time - detection_start_time
                    cv2.putText(display_frame, f"Time: {elapsed:.1f}s", (10, 110),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
            else:
                cv2.putText(display_frame, "NO PRODUCT", (10, 60),
                           cv2.FONT_HERSHEY_SIMPLEX, 2, (128, 128, 128), 3)
            
            # แสดงตัวนับ
            y_pos = display_frame.shape[0] - 200
            cv2.putText(display_frame, f"Good Count: {good_count}", (10, y_pos),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
            
            cv2.putText(display_frame, f"Bad Count: {bad_count}", (10, y_pos + 40),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
            
            total_detected = good_count + bad_count
            cv2.putText(display_frame, f"Total: {total_detected}", (10, y_pos + 80),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 0), 2)
            
            # แสดง API status
            if use_api and api_connected:
                api_text = f"API: Connected"
                cv2.putText(display_frame, api_text, (10, y_pos + 120),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            
            # แสดง WebSocket status
            if websocket_server and websocket_server.clients:
                ws_text = f"WS: {len(websocket_server.clients)} clients"
                cv2.putText(display_frame, ws_text, (10, y_pos + 160),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            
            # แสดงชื่อสินค้า
            cv2.putText(display_frame, f"Product: {product_name}", (10, display_frame.shape[0] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            
            cv2.imshow('Product Quality Detection', display_frame)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q'):
                break
            elif key == ord('s'):
                filename = f'captured_{product_name}_{current_quality or "none"}_{frame_count}.jpg'
                cv2.imwrite(filename, frame)
                print(f"✓ บันทึกภาพ: {filename}")
            elif key == ord('r'):
                good_count = 0
                bad_count = 0
                print("\n✓ รีเซ็ตตัวนับแล้ว")
            elif key == ord('u') and use_api:
                print("\n=== Manual Sync with API ===")
                if api_connected and api_manager:
                    if api_manager.update_task_count(good_count + bad_count, good_count, bad_count):
                        print("✓ Sync สำเร็จ")
                    else:
                        print("✗ Sync ล้มเหลว")
                else:
                    print("✗ ไม่สามารถ Sync ได้ - ทำงานในโหมด Offline")
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        
        # ตัดการเชื่อมต่อ Network Share
        if network_share:
            NetworkShareManager.disconnect_network_share(network_share)
    
    print("\n" + "="*50)
    print("  สรุปผลการตรวจจับ")
    print("="*50)
    print(f"สินค้า: {product_name}")
    print(f"Good Products: {good_count}")
    print(f"Bad Products: {bad_count}")
    print(f"Total Detected: {good_count + bad_count}")
    print("="*50)

if __name__ == "__main__":
    main()
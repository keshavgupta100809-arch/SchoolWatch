import os
import cv2
import time
import sqlite3
import threading
from datetime import datetime

import numpy as np
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics.texture import Texture
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.camera import Camera
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.utils import platform

APP_TITLE = "SchoolWatch"
MOTION_PIXEL_THRESHOLD = 1800
MIN_CONTOUR_AREA = 900
COOLDOWN_SECONDS = 8

class SchoolWatch(App):
    def build(self):
        self.title = APP_TITLE
        self.running = False
        self.source_mode = "phone"
        self.capture = None
        self.worker = None
        self.previous_gray = None
        self.last_alert = 0
        self.latest_frame = None
        self.db_path = os.path.join(self.user_data_dir, "schoolwatch.db")
        self.photo_dir = os.path.join(self.user_data_dir, "captures")
        os.makedirs(self.photo_dir, exist_ok=True)
        self.init_db()

        root = BoxLayout(orientation="vertical", padding=8, spacing=6)
        header = Label(text="[b]SCHOOLWATCH[/b]  |  Consent-based monitoring",
                       markup=True, size_hint_y=None, height=38)
        root.add_widget(header)

        self.preview = Image()
        root.add_widget(self.preview)

        self.status = Label(text="Status: stopped", size_hint_y=None, height=28)
        root.add_widget(self.status)

        mode_row = BoxLayout(size_hint_y=None, height=44, spacing=6)
        self.phone_btn = Button(text="Phone camera")
        self.phone_btn.bind(on_release=lambda *_: self.choose_phone())
        self.cctv_btn = Button(text="CCTV / RTSP")
        self.cctv_btn.bind(on_release=lambda *_: self.choose_cctv())
        mode_row.add_widget(self.phone_btn)
        mode_row.add_widget(self.cctv_btn)
        root.add_widget(mode_row)

        self.rtsp_input = TextInput(
            hint_text="RTSP URL, e.g. rtsp://user:password@192.168.1.20:554/stream1",
            multiline=False, size_hint_y=None, height=44)
        root.add_widget(self.rtsp_input)

        action_row = BoxLayout(size_hint_y=None, height=48, spacing=6)
        self.start_btn = Button(text="Start monitoring")
        self.start_btn.bind(on_release=lambda *_: self.start_monitoring())
        self.stop_btn = Button(text="Stop", disabled=True)
        self.stop_btn.bind(on_release=lambda *_: self.stop_monitoring())
        action_row.add_widget(self.start_btn)
        action_row.add_widget(self.stop_btn)
        root.add_widget(action_row)

        bottom = BoxLayout(size_hint_y=None, height=44, spacing=6)
        snap_btn = Button(text="Save snapshot")
        snap_btn.bind(on_release=lambda *_: self.save_snapshot())
        log_btn = Button(text="Recent events")
        log_btn.bind(on_release=lambda *_: self.show_events())
        bottom.add_widget(snap_btn)
        bottom.add_widget(log_btn)
        root.add_widget(bottom)

        privacy = Label(
            text="Use only with school approval and visible notice. No audio, face recognition, or covert recording.",
            size_hint_y=None, height=42, font_size="11sp")
        root.add_widget(privacy)

        self.camera_widget = Camera(play=False, resolution=(640, 480))
        self.camera_widget.opacity = 0
        self.camera_widget.size_hint = (None, None)
        self.camera_widget.size = (1, 1)
        root.add_widget(self.camera_widget)  # Keep the camera provider active while previewing via OpenCV
        Clock.schedule_interval(self.phone_frame_tick, 1 / 8)
        self.choose_phone()
        return root

    def init_db(self):
        with sqlite3.connect(self.db_path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS events
                (id INTEGER PRIMARY KEY AUTOINCREMENT,
                 timestamp TEXT NOT NULL, source TEXT NOT NULL,
                 event TEXT NOT NULL, image_path TEXT)""")

    def choose_phone(self):
        if self.running:
            self.stop_monitoring()
        self.source_mode = "phone"
        self.status.text = "Source: phone camera (not running)"
        self.rtsp_input.disabled = True

    def choose_cctv(self):
        if self.running:
            self.stop_monitoring()
        self.source_mode = "cctv"
        self.status.text = "Source: CCTV / RTSP (not connected)"
        self.rtsp_input.disabled = False

    def start_monitoring(self):
        if self.running:
            return
        self.previous_gray = None
        self.running = True
        self.start_btn.disabled = True
        self.stop_btn.disabled = False
        if self.source_mode == "phone":
            self.camera_widget.play = True
            self.status.text = "Status: phone camera active"
        else:
            url = self.rtsp_input.text.strip()
            if not url.startswith("rtsp://"):
                self.running = False
                self.start_btn.disabled = False
                self.stop_btn.disabled = True
                self.show_message("Enter a valid RTSP URL beginning with rtsp://")
                return
            self.status.text = "Status: connecting to CCTV..."
            self.worker = threading.Thread(target=self.cctv_loop, args=(url,), daemon=True)
            self.worker.start()

    def stop_monitoring(self):
        self.running = False
        self.start_btn.disabled = False
        self.stop_btn.disabled = True
        if self.source_mode == "phone":
            self.camera_widget.play = False
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        self.status.text = "Status: stopped"

    def phone_frame_tick(self, _dt):
        if not self.running or self.source_mode != "phone":
            return
        texture = self.camera_widget.texture
        if texture is None:
            return
        try:
            w, h = texture.size
            rgba = np.frombuffer(texture.pixels, dtype=np.uint8).reshape(h, w, 4)
            frame = cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)
            frame = cv2.flip(frame, 0)
            self.process_frame(frame, "Phone camera")
        except Exception as exc:
            self.status.text = "Camera frame error: " + str(exc)[:70]

    def cctv_loop(self, url):
        cap = cv2.VideoCapture(url)
        self.capture = cap
        if not cap.isOpened():
            Clock.schedule_once(lambda dt: self.cctv_failed(), 0)
            return
        Clock.schedule_once(lambda dt: setattr(self.status, "text", "Status: CCTV connected"), 0)
        while self.running and self.source_mode == "cctv":
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.2)
                continue
            self.latest_frame = frame.copy()
            Clock.schedule_once(lambda dt, f=frame.copy(): self.process_frame(f, "CCTV"), 0)
            time.sleep(0.08)
        cap.release()

    def cctv_failed(self):
        self.status.text = "Could not open CCTV stream. Check URL, network and camera RTSP support."
        self.stop_monitoring()

    def process_frame(self, frame, source):
        if not self.running:
            return
        self.latest_frame = frame.copy()
        small = cv2.resize(frame, (320, 240))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)
        motion = False
        if self.previous_gray is not None:
            delta = cv2.absdiff(self.previous_gray, gray)
            thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
            thresh = cv2.dilate(thresh, None, iterations=2)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            large = [c for c in contours if cv2.contourArea(c) >= MIN_CONTOUR_AREA]
            motion = len(large) > 0
        self.previous_gray = gray
        if motion and time.time() - self.last_alert >= COOLDOWN_SECONDS:
            self.last_alert = time.time()
            self.record_event(source, frame)
            self.status.text = "MOTION DETECTED - event saved"
        elif self.status.text.find("MOTION DETECTED") < 0:
            self.status.text = "Monitoring: " + source

        display = cv2.resize(frame, (640, 360))
        if motion:
            cv2.putText(display, "MOTION DETECTED", (15, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        display = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
        buf = display.tobytes()
        tex = Texture.create(size=(display.shape[1], display.shape[0]), colorfmt="rgb")
        tex.blit_buffer(buf, colorfmt="rgb", bufferfmt="ubyte")
        tex.flip_vertical()
        self.preview.texture = tex

    def record_event(self, source, frame):
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = os.path.join(self.photo_dir, f"motion_{stamp}.jpg")
        cv2.imwrite(path, frame)
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT INTO events(timestamp, source, event, image_path) VALUES(?,?,?,?)",
                       (datetime.now().isoformat(timespec="seconds"), source, "Motion detected", path))

    def save_snapshot(self):
        if self.latest_frame is None:
            self.show_message("No camera frame available yet.")
            return
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = os.path.join(self.photo_dir, f"snapshot_{stamp}.jpg")
        cv2.imwrite(path, self.latest_frame)
        self.show_message("Snapshot saved in the app's private storage.")

    def show_events(self):
        with sqlite3.connect(self.db_path) as db:
            rows = db.execute("SELECT timestamp, source, event FROM events ORDER BY id DESC LIMIT 15").fetchall()
        body = "\n".join([f"{r[0]} | {r[1]} | {r[2]}" for r in rows]) or "No events recorded."
        label = Label(text=body, halign="left", valign="top")
        label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        popup = Popup(title="Recent motion events", content=label, size_hint=(0.92, 0.75))
        popup.open()

    def show_message(self, message):
        popup = Popup(title="SchoolWatch", content=Label(text=message),
                      size_hint=(0.85, 0.35))
        popup.open()

    def on_stop(self):
        self.stop_monitoring()

if __name__ == "__main__":
    SchoolWatch().run()

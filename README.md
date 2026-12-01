# SchoolWatch — Android school surveillance prototype

A Class 12-level, consent-based computer-vision project. It supports:
- Android phone camera preview
- RTSP IP CCTV stream input
- OpenCV frame-difference motion detection
- Motion-event timestamps in SQLite
- Snapshot capture and event images in app-private storage

It deliberately does **not** include face recognition, identity tracking, audio recording,
hidden operation, cloud upload, or automatic disciplinary decisions.

## Important limitations
1. Use only with written school approval, visible camera notices, and appropriate access controls.
2. The Android camera and CCTV feed are alternatives in this prototype (one active source at a time).
3. CCTV requires an IP camera/NVR that provides an RTSP stream reachable on the same network.
4. OpenCV's RTSP support in Android builds depends on the OpenCV/FFmpeg recipe and camera codec.
   If your device cannot open RTSP, use a small local gateway/server to convert RTSP to an MJPEG
   or HLS stream, or build the CCTV viewer as a separate native Android module.
5. This is a school-project prototype, not a certified security product. Test in a controlled,
   consented environment.

## Build an APK (recommended: Ubuntu Linux or Google Colab)
Buildozer is not officially supported on Windows directly. Use Ubuntu or WSL2 Ubuntu.

### 1. Install build tools (Ubuntu)
```bash
sudo apt update
sudo apt install -y python3-pip python3-venv git zip unzip openjdk-17-jdk \
  build-essential autoconf libtool pkg-config zlib1g-dev libncurses5-dev \
  libncursesw5-dev libtinfo6 cmake libffi-dev libssl-dev
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install buildozer cython==0.29.36
```

### 2. Build
Copy this project folder to Ubuntu, then:
```bash
cd school_watch_android
buildozer android debug
```
The first build downloads Android SDK/NDK and can take a while. The APK will appear in `bin/`.
If the build fails at the OpenCV recipe, see the troubleshooting notes below.

### 3. Install on Android
Enable installation from the source you use, transfer the APK to your phone, and install it.
Grant camera permission when Android asks. Phone camera mode does not require CCTV details.

## Using the app
1. Open SchoolWatch.
2. Select **Phone camera** or **CCTV / RTSP**.
3. For CCTV, enter the RTSP URL supplied by the authorized camera administrator.
   Example format only:
   `rtsp://username:password@192.168.1.20:554/stream1`
4. Tap **Start monitoring**.
5. Motion events are saved in the app's private storage and listed under **Recent events**.
6. Tap **Stop** before changing camera source.

Do not put real camera passwords in screenshots, reports, or source-control repositories.

## Computer-vision method
1. Resize each frame to 320×240.
2. Convert BGR to grayscale.
3. Apply Gaussian blur to reduce sensor noise.
4. Compute absolute difference between consecutive frames.
5. Threshold the difference image and dilate it.
6. Treat sufficiently large contours as motion.
7. Apply an 8-second alert cooldown to avoid repeated event spam.

This detects **motion**, not whether a person is an intruder. Fans, shadows, moving curtains,
lighting changes, and camera vibration can trigger it.

## Tuning
In `main.py`:
- `MIN_CONTOUR_AREA = 900`: increase to ignore small movement; decrease for sensitivity.
- `COOLDOWN_SECONDS = 8`: minimum seconds between saved events.
- `MOTION_PIXEL_THRESHOLD = 1800`: reserved tuning constant; contour area currently controls detection.

## Project viva points
- Computer vision: extracting useful information from image/video frames.
- OpenCV: image processing library used to manipulate frames.
- Grayscale: reduces three colour channels to one intensity channel.
- Gaussian blur: reduces noise before comparison.
- Frame differencing: highlights changes between consecutive frames.
- Thresholding: converts a difference image into a binary mask.
- Contours: outlines of connected regions in the binary mask.
- SQLite: local relational database for event history.

## Troubleshooting
- **No phone preview:** check Android camera permission and close other apps using the camera.
- **CCTV won't connect:** confirm the phone and camera/NVR are on the same Wi-Fi/LAN, RTSP is enabled,
  credentials are correct, and the URL works in VLC on another device.
- **APK build fails on OpenCV:** Android packaging of OpenCV/FFmpeg can vary by Buildozer/python-for-android
  version. Pin a tested OpenCV recipe or replace RTSP capture with a native Android RTSP player module.
- **Black preview:** try a supported camera resolution/codec and test with a basic stream first.

[app]
title = SchoolWatch
package.name = schoolwatch
package.domain = org.schoolproject
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,txt,md
version = 1.0
requirements = python3,kivy,numpy,opencv
orientation = portrait
fullscreen = 0

# Android permissions. Camera is used only after the user taps Start.
android.permissions = CAMERA,INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 23
android.archs = arm64-v8a
android.accept_sdk_license = True
android.private_storage = True

[buildozer]
log_level = 2
warn_on_root = 1

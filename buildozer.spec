[app]
title = Lymo Tycoon
package.name = lymotycoon
package.domain = com.lymo
version = 1.0

source.dir = .
source.include_exts = py,png,json,ttf
source.exclude_dirs = pc,tools,build,dist,bin,.git,.buildozer,__pycache__
source.exclude_patterns = assets/icon/*.ico,assets/icon/*.icns,assets/icon/game_icon_1024.png,assets/icon/game_icon_512.png,assets/brand/lymo_logo.png.bak

# Проверенная связка для pygame на Android: Python 3.10.12 + Cython 0.29.x + JDK 17 + p4a v2024.01.21.
requirements = python3==3.10.12,hostpython3==3.10.12,pygame
p4a.branch = v2024.01.21
p4a.bootstrap = sdl2

orientation = portrait
fullscreen = 1

icon.filename = %(source.dir)s/android/res/icon.png
icon.adaptive_foreground.filename = %(source.dir)s/android/res/icon_foreground.png
icon.adaptive_background.filename = %(source.dir)s/android/res/icon_background.png
presplash.filename = %(source.dir)s/android/res/presplash.png
android.presplash_color = #0E1016

android.api = 33
android.minapi = 21
android.ndk = 25b
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a
android.permissions =
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1

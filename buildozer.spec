[app]
title = Кванта воли
package.name = habitquanta
package.domain = ru.kvantavoli
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,db
source.include_patterns = assets/*,modes/*,submodes/*,ui/*
version = 0.1.0
requirements = python3,kivy==2.3.2,kivymd==1.2.0
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon/app_icon.png
android.permissions = READ_MEDIA_IMAGES
android.archs = arm64-v8a
android.allow_backup = True
p4a.branch = master
android.api = 34
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1

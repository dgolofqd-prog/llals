[app]
title = LeadFinder
package.name = leadfinder
package.domain = ru.leadfinder
source.dir = .
source.include_exts = py,txt,json,png,jpg,kv
version = 1.0.0
requirements = python3,kivy,requests,pyjnius
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 35
android.build_tools_version = 35.0.0
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a
android.allow_cleartext_connections = True
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1

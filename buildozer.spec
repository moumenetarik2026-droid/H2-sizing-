[app]
title = H2 Sizing
package.name = h2sizing
package.domain = org.sonatrach.h2
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,xlsx
version = 1.0.0
requirements = python3,kivy==2.3.0,openpyxl,et_xmlfile
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.archs = arm64-v8a
android.api = 33
android.minapi = 24
android.ndk = 25b
android.ndk_api = 24
android.accept_sdk_license = True
android.build_tools_version = 33.0.2
android.skip_update = True
[buildozer]
log_level = 2
warn_on_root = 

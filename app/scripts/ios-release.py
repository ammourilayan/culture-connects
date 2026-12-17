"""Finishes the iPhone project after `npx cap add ios`.
Run from the app/ folder. Sets the version, the build number and the settings Apple asks for.
"""
import os, plistlib, re

VERSION = os.environ.get("APP_VERSION", "1.0.0")
BUILD = os.environ.get("BUILD_NUMBER", "1")

path = "ios/App/App/Info.plist"
with open(path, "rb") as f:
    info = plistlib.load(f)
# Attaching a photo to a lesson can open the camera. Without this text the app would close.
info["NSCameraUsageDescription"] = "Take a photo to attach to a lesson you share in the Teachers' Lounge."
info["NSPhotoLibraryAddUsageDescription"] = "Save a lesson or welcome letter to your photos when you choose to."
# The app only uses standard secure web connections, so no export paperwork is needed.
info["ITSAppUsesNonExemptEncryption"] = False
info["UIRequiredDeviceCapabilities"] = ["arm64"]
info["UISupportedInterfaceOrientations"] = ["UIInterfaceOrientationPortrait"]
with open(path, "wb") as f:
    plistlib.dump(info, f)

path = "ios/App/App.xcodeproj/project.pbxproj"
s = open(path, encoding="utf-8").read()
s, a = re.subn(r"MARKETING_VERSION = [^;]+;", f"MARKETING_VERSION = {VERSION};", s)
s, b = re.subn(r"CURRENT_PROJECT_VERSION = [^;]+;", f"CURRENT_PROJECT_VERSION = {BUILD};", s)
if not a or not b:
    raise SystemExit("Couldn't find the version settings in the iPhone project")
open(path, "w", encoding="utf-8").write(s)
print(f"iPhone project ready: version {VERSION}, build {BUILD}")

"""Prepare the generated Capacitor Android project for a signed Google Play release.

Run after `npx cap add android` and `npx cap sync android`, in the app folder.
Needs these environment variables (set from GitHub secrets in the workflow):
  ANDROID_KEYSTORE_PATH, ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, ANDROID_KEY_PASSWORD
  VERSION_CODE (must go up with every upload to Google Play)
"""
import os, re, sys
from pathlib import Path

need = ["ANDROID_KEYSTORE_PATH", "ANDROID_KEYSTORE_PASSWORD", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD", "VERSION_CODE"]
missing = [k for k in need if not os.environ.get(k)]
if missing:
    sys.exit("Missing signing settings: " + ", ".join(missing))

TARGET = "36"  # Google Play requires API 36 for new apps and updates from Aug 31, 2026

root = Path("android")
vars_gradle = root / "variables.gradle"
text = vars_gradle.read_text()
text, n = re.subn(r"(compileSdkVersion\s*=\s*)\d+", r"\g<1>" + TARGET, text)
text, m = re.subn(r"(targetSdkVersion\s*=\s*)\d+", r"\g<1>" + TARGET, text)
if n != 1 or m != 1:
    sys.exit(f"Could not set SDK versions in variables.gradle (found {n} compile, {m} target)")
vars_gradle.write_text(text)

app_gradle = root / "app" / "build.gradle"
text = app_gradle.read_text()

text, n = re.subn(r"versionCode\s+\d+", 'versionCode Integer.parseInt(System.getenv("VERSION_CODE") ?: "1")', text, count=1)
if n != 1:
    sys.exit("Could not find versionCode in app/build.gradle")

signing = '''    signingConfigs {
        release {
            storeFile file(System.getenv("ANDROID_KEYSTORE_PATH"))
            storePassword System.getenv("ANDROID_KEYSTORE_PASSWORD")
            keyAlias System.getenv("ANDROID_KEY_ALIAS")
            keyPassword System.getenv("ANDROID_KEY_PASSWORD")
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release
'''
text, n = re.subn(r"    buildTypes \{\n        release \{\n", signing, text, count=1)
if n != 1:
    sys.exit("Could not find the release build type in app/build.gradle")
app_gradle.write_text(text)
print(f"Set SDK {TARGET}, version code from VERSION_CODE, and release signing.")

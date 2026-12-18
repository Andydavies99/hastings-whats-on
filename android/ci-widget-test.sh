#!/usr/bin/env bash
# Runs on the CI emulator: installs the debug app, runs WidgetTest, saves its screenshots.
set -u
gradle installDebug installDebugAndroidTest || exit 1
adb shell appwidget grantbind --package uk.hastings.whatson
adb shell am instrument -w uk.hastings.whatson.test/androidx.test.runner.AndroidJUnitRunner | tee result.txt
mkdir -p shots
adb pull /sdcard/Android/data/uk.hastings.whatson/files/. shots/
adb logcat -d -s AndroidRuntime:E GlanceAppWidget:* WhatsOn:* > shots/log.txt
grep -q "^OK (" result.txt

#!/bin/sh
# Builds app/build/ledbar-bt.apk without Gradle. The switch page is cut out of firmware/ledbar/page.h;
# the Info pages come from tools/info_pages.py.
# Install: adb install -r app/build/ledbar-bt.apk. debug.keystore is made on first run: keep it, updates need the same key.
set -e
cd "$(dirname "$0")"
SDK=${ANDROID_HOME:-$HOME/Android/Sdk}
BT=$SDK/build-tools/36.0.0
JAR=$SDK/platforms/android-35/android.jar
JDK=${JAVA_HOME:-$HOME/.local/jdks/jdk-21.0.13+9}
export PATH="$JDK/bin:$PATH" JAVA_HOME="$JDK"
rm -rf build; mkdir -p build/classes build/dex build/assets
node check.mjs
cp boxfix.js build/assets/   # patched into the box's own page on Wi-Fi (Main.onPageFinished)
python3 tools/info_pages.py build/assets
[ ! -f vendor/three.min.js ] || cp vendor/three.min.js build/assets/info/
python3 - <<'EOF'
from pathlib import Path
page = Path('../firmware/ledbar/page.h').read_text().split('R"HTML(')[1].split(')HTML"')[0]
for script in ('boxfix.js', 'bt.js'):
    page += '<script>' + Path(script).read_text() + '</script>\n'
Path('build/assets/box.html').write_text(page)
EOF
[ -f debug.keystore ] || keytool -genkeypair -keystore debug.keystore -storepass android -keypass android \
  -alias ledbar -keyalg RSA -keysize 2048 -validity 10000 -dname CN=ledbar >/dev/null 2>&1
$BT/aapt2 compile --dir res -o build/res.zip
$BT/aapt2 link -o build/base.apk --manifest AndroidManifest.xml -I "$JAR" -A build/assets --java build/gen build/res.zip
javac -nowarn --release 11 -cp "$JAR" -d build/classes src/ledbar/bt/*.java build/gen/ledbar/bt/R.java
$BT/d8 --min-api 26 --lib "$JAR" --output build/dex $(find build/classes -name '*.class')
python3 -c "import zipfile; zipfile.ZipFile('build/base.apk','a').write('build/dex/classes.dex','classes.dex')"
$BT/zipalign -f 4 build/base.apk build/aligned.apk
$BT/apksigner sign --ks debug.keystore --ks-pass pass:android \
  --v1-signing-enabled true --v2-signing-enabled true --out build/ledbar-bt.apk build/aligned.apk
ls -l build/ledbar-bt.apk

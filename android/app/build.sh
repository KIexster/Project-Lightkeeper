#!/bin/bash
# build.sh OUT.apk: the app (arm64 for phones, x86_64 for emulators and Chromebooks)
# It needs what android/README.md lists, and first native code of python/ and server/build.sh. The key that signs it is LK_KEYSTORE
# (its password LK_KEYSTORE_PASS); without one it makes a key of its own, and then the app cannot replace one with another key.
# LK_RES: another folder with the pictures of java/res, for a copy with an icon of your own.
set -e; OUT=$(realpath -m "$1"); . "$(dirname "$0")/../env.sh"; J=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}; unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS
W=$(mktemp -d); cd $AND/app
$AND/app/native/build.sh $WORK/so 2>&1 | grep -E "error" && exit 1
mkdir -p $W/classes $W/assets $W/srv/runtime $W/apk
javac -nowarn -source 8 -target 8 -bootclasspath $J -d $W/classes $(find java/src -name '*.java') 2>&1 | grep -vE "^(Note|warning|[0-9]+ warning)" || true
dalvik-exchange --dex --min-sdk-version=26 --output=$W/apk/classes.dex $W/classes
cp $WORK/srv/python.zip $W/assets/
cp server/{phone,pages}.py server/{settings,graphics}.json $W/srv/; cp server/settings.json $W/assets/; rsync -a --exclude __pycache__ $ROOT/server $W/srv/
cp $ROOT/LICENSE $ROOT/NOTICE.md $W/srv/
(cd $W/srv; zip -q -r $W/assets/server.zip .)
[ -d licences ] && cp -r licences $W/assets/
aapt package -f -M java/AndroidManifest.xml -S ${LK_RES:-java/res} -A $W/assets -I $J -F $W/a.apk
# "density" among the configuration changes: this aapt is older than the word
(cd $W; unzip -q -o a.apk AndroidManifest.xml; python3 -c "
b = open('AndroidManifest.xml', 'rb').read(); o, n = (0x40002fff).to_bytes(4, 'little'), (0x40003fff).to_bytes(4, 'little'); assert b.count(o) >= 2; open('AndroidManifest.xml', 'wb').write(b.replace(o, n))"; zip -q a.apk AndroidManifest.xml)
for p in arm64:arm64-v8a x86_64:x86_64; do
  mkdir -p $W/apk/lib/${p##*:}; cp $WORK/so/${p%%:*}/liblightkeeper.so $WORK/srv/${p%%:*}/liblkserver.so $W/apk/lib/${p##*:}/
  $LLVM/llvm-strip --strip-debug $W/apk/lib/${p##*:}/liblightkeeper.so
done
(cd $W/apk; zip -q -r $W/a.apk classes.dex lib)
K=${LK_KEYSTORE:-$WORK/own.keystore}; export LK_KEYSTORE_PASS=${LK_KEYSTORE_PASS:-lightkeeper}
[ -e $K ] || keytool -genkeypair -keystore $K -storepass "$LK_KEYSTORE_PASS" -keypass "$LK_KEYSTORE_PASS" -alias app -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Lightkeeper own build" 2>/dev/null
zipalign -f 4 $W/a.apk $W/b.apk
apksigner sign --ks $K --ks-pass env:LK_KEYSTORE_PASS --min-sdk-version 30 --v2-signing-enabled true --v3-signing-enabled true --out $OUT $W/b.apk
rm -rf $W; ls -la $OUT; apksigner verify -v --min-sdk-version 30 $OUT | head -6

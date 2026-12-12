#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VERSION="${1:-1.1.0}"
OUT_DIR="${2:-$ROOT_DIR/dist}"

if [ -n "${PREFIX:-}" ] && [ -d "$PREFIX/lib/jvm/java-17-openjdk/bin" ]; then
  export PATH="$PREFIX/lib/jvm/java-17-openjdk/bin:$PATH"
fi

ANDROID_JAR="${ANDROID_JAR:-/data/user/0/com.agy/files/usr/share/java/android.jar}"
if [ ! -f "$ANDROID_JAR" ]; then
  echo "[ERROR] android.jar not found at $ANDROID_JAR (set ANDROID_JAR env var)."
  exit 1
fi

BUILD_DIR="$SCRIPT_DIR/build"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/res_flat" "$BUILD_DIR/gen" "$BUILD_DIR/classes" "$BUILD_DIR/dex" "$BUILD_DIR/assets/www" "$OUT_DIR"

echo "[1/6] Syncing frontend assets into APK..."
cp -r "$ROOT_DIR/frontend/"* "$BUILD_DIR/assets/www/"

echo "[2/6] Compiling Android resources with aapt2..."
AAPT_INCLUDE="$ANDROID_JAR"
if ! python3 -c "import zipfile,sys; sys.exit(0 if 'resources.arsc' in zipfile.ZipFile(sys.argv[1]).namelist() else 1)" "$ANDROID_JAR" 2>/dev/null; then
  if [ -r "/system/framework/framework-res.apk" ]; then
    AAPT_INCLUDE="/system/framework/framework-res.apk"
  fi
fi
aapt2 compile --dir "$SCRIPT_DIR/res" -o "$BUILD_DIR/res.zip"
aapt2 link \
  -I "$AAPT_INCLUDE" \
  --manifest "$SCRIPT_DIR/AndroidManifest.xml" \
  -A "$BUILD_DIR/assets" \
  --java "$BUILD_DIR/gen" \
  -o "$BUILD_DIR/unsigned.apk" \
  "$BUILD_DIR/res.zip"

echo "[3/6] Compiling Java sources..."
find "$SCRIPT_DIR/src" "$BUILD_DIR/gen" -name "*.java" > "$BUILD_DIR/sources.txt"
javac -source 1.8 -target 1.8 -encoding UTF-8 \
  -classpath "$ANDROID_JAR" \
  -d "$BUILD_DIR/classes" \
  @"$BUILD_DIR/sources.txt"

echo "[4/6] Converting bytecode to DEX with d8..."
find "$SCRIPT_DIR/classes" -name "*.class" > "$BUILD_DIR/classes.txt"
d8 --lib "$ANDROID_JAR" --min-api 24 --output "$BUILD_DIR/dex" $(cat "$BUILD_DIR/classes.txt")

echo "[5/6] Packaging classes.dex into APK..."
python3 - "$BUILD_DIR/unsigned.apk" "$BUILD_DIR/dex/classes.dex" "$BUILD_DIR/merged.apk" <<'PY'
import sys, zipfile
src_apk, dex_path, out_apk = sys.argv[1], sys.argv[2], sys.argv[3]
with zipfile.ZipFile(src_apk, "r") as zin, zipfile.ZipFile(out_apk, "w") as zout:
    for info in zin.infolist():
        zout.writestr(info, zin.read(info.filename))
    zout.write(dex_path, "classes.dex", compress_type=zipfile.ZIP_DEFLATED)
PY

if command -v zipalign >/dev/null 2>&1; then
  zipalign -f -p 4 "$BUILD_DIR/merged.apk" "$BUILD_DIR/aligned.apk"
else
  cp "$BUILD_DIR/merged.apk" "$BUILD_DIR/aligned.apk"
fi

echo "[6/6] Signing APK..."
KEYSTORE="$BUILD_DIR/debug.keystore"
keytool -genkeypair -keystore "$KEYSTORE" -storepass android -keypass android \
  -alias tavernhub -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Tavern-Hub, OU=Mobile, O=110we, L=Starport, ST=Net, C=CN"

FINAL_APK="$OUT_DIR/Tavern-Hub-${VERSION}-android.apk"
apksigner sign --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
  --ks-key-alias tavernhub --out "$FINAL_APK" "$BUILD_DIR/aligned.apk"
apksigner verify --verbose "$FINAL_APK" >/dev/null

echo "✅ APK built and verified: $FINAL_APK ($(wc -c < "$FINAL_APK") bytes)"

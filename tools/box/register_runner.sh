#!/usr/bin/env bash
# تسجيل مشغّلٍ ذاتي مؤقّت باسم mushafak-box لمستودع mwqwf/QuranRafiq الخاص، وتثبيت ما يحتاجه سير نشر Play.
# لدبيان/أوبنتو (وعلى ويندوز: داخل WSL). مجاني: لا يُحسب على دقائق Actions. لا أسرار فيه.
# الاستعمال: bash register_runner.sh <رمز-التسجيل>   (الرمز من صفحة المشغّلات في المستودع، صالح ساعة)
set -euo pipefail
TOKEN="${1:?ضع رمز التسجيل بعد اسم السكريبت}"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl git unzip zip python3 python3-pip openjdk-17-jdk-headless ffmpeg build-essential ca-certificates
export JAVA_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")"
export ANDROID_HOME="$HOME/android-sdk"; export ANDROID_SDK_ROOT="$ANDROID_HOME"
if [ ! -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" ]; then
  mkdir -p "$ANDROID_HOME/cmdline-tools" && cd "$ANDROID_HOME/cmdline-tools"
  curl -fsSL -o t.zip https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip
  unzip -q t.zip && mv cmdline-tools latest && rm t.zip
fi
yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses >/dev/null || true
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "platform-tools" "platforms;android-36" "build-tools;36.0.0" "cmake;3.22.1" "ndk;27.0.12077973"
VER=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | grep -m1 '"tag_name"' | sed -E 's/.*"v([^"]+)".*/\1/')
ARCH=x64; case "$(uname -m)" in aarch64|arm64) ARCH=arm64;; esac
mkdir -p "$HOME/mushafak-runner" && cd "$HOME/mushafak-runner"
curl -fsSL -o r.tgz "https://github.com/actions/runner/releases/download/v${VER}/actions-runner-linux-${ARCH}-${VER}.tar.gz"
tar xzf r.tgz
./config.sh --unattended --url https://github.com/mwqwf/QuranRafiq --token "$TOKEN" --name mushafak-box --labels mushafak-box --replace
printf 'JAVA_HOME=%s\nANDROID_HOME=%s\nANDROID_SDK_ROOT=%s\n' "$JAVA_HOME" "$ANDROID_HOME" "$ANDROID_HOME" >> .env
echo "المشغّل يعمل الآن في الخلفية. بعد النشر أوقفه بـ: pkill -f Runner.Listener"
nohup ./run.sh >runner.log 2>&1 &

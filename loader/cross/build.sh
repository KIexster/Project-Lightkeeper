#!/bin/bash
# build.sh OUT.exe: builds drloader.exe on Linux, with zig's clang for Windows (pip install ziglang) and windres (mingw-w64).
# The sources, definitions and warnings are those of loader/CMakeLists.txt. VK_HEADERS: the include folder of KhronosGroup/Vulkan-Headers.
set -e; OUT=$(realpath -m "$1"); L=$(cd "$(dirname "$0")/.." && pwd); O=${LK_OBJ:-$L/../build/cross}; mkdir -p $O; cd $L
: ${VK_HEADERS:?the include folder of Vulkan-Headers}
T="-target x86_64-windows.win10-gnu"; P="-ffile-prefix-map=$L=loader"
DEF="-DWIN32_LEAN_AND_MEAN -DNOMINMAX -D_CRT_SECURE_NO_WARNINGS -DUNICODE -D_UNICODE -DDR_FSR3 -DNDEBUG"
W="-Wall -Wextra -Wno-unused-parameter -Wno-unused-function -Wno-sign-compare -Wno-missing-field-initializers"
F="-O2 -fno-strict-aliasing -fno-sanitize=all -fno-stack-protector $P"
I="-I$VK_HEADERS -Ifsr3 -Ifsr3/amd -Ifsr3/amd/src"
SRC=$(sed -n '/^add_executable(drloader/,/^)/p' CMakeLists.txt | grep -oE 'src/[^ ]+')
FSR=$(grep -oE 'fsr3/[a-z0-9_/]+\.cpp' CMakeLists.txt | grep -v test | sort -u)
for f in $SRC $FSR; do o=$O/$(echo $f | tr / _).o
  case $f in
  *.c) echo "python3 -m ziglang cc $T -include cross/compat.h -std=gnu17 -mcx16 $F $DEF $W $I -c $f -o $o";;
  *.S) echo "python3 -m ziglang cc $T -Iassets -c $f -o $o";;
  *.cpp) echo "python3 -m ziglang c++ $T -std=c++17 $F -fno-exceptions -fno-rtti -w -D_CRT_SECURE_NO_WARNINGS -DNDEBUG $I -c $f -o $o";;
  esac; done > $O/commands
xargs -P$(nproc) -I{} sh -c '{} || echo "FAILED: {}"' < $O/commands | tee $O/said; ! grep -q "^FAILED" $O/said
D=$(python3 -c "import ziglang, os; print(os.path.dirname(ziglang.__file__))")
for u in mfuuid uuid; do python3 -m ziglang cc $T -O2 -w -c $D/lib/libc/mingw/libsrc/$u.c -o $O/lib_$u.o; done
echo "1 ICON \"$L/../launcher/assets/icon.ico\"" > $O/icon.rc; x86_64-w64-mingw32-windres $O/icon.rc -O coff -o $O/icon.o
python3 -m ziglang c++ $T -s -o $OUT $(for f in $SRC $FSR; do echo $O/$(echo $f | tr / _).o; done) $O/lib_*.o $O/icon.o \
  -lbcrypt -lws2_32 -luser32 -lgdi32 -lpsapi -lwinmm -lavrt -lole32 -lkernel32 -lapi-ms-win-core-synch-l1-2-0 -Wl,--stack,16777216
ls -la $OUT

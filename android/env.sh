# Where things are, for the build scripts of this folder. LK_WORK is the folder for what is downloaded and built (about 2 GB).
AND=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); ROOT=$(cd "$AND/.." && pwd); WORK=${LK_WORK:-$ROOT/build/android}; export LK_WORK=$WORK
CCA=$AND/toolchain/cc.sh; LLVM=$(ls -d /usr/lib/llvm-*/bin | tail -1)

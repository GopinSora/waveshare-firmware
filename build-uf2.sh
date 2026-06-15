#!/usr/bin/env bash
# Build the Waveshare RP2350-Touch-LCD-3.49 MicroPython UF2 with bug fixes.
# Runs inside WSL Ubuntu. Pinned to the same MicroPython commit as the
# original prebuilt UF2 (v1.27.0-preview.388.g27544a2d81) so the only
# difference between the two firmware files is the driver fixes.
set -ex

BUILD="$HOME/waveshare-build"
SRC_WIN="/mnt/c/Users/gopin/Downloads/Waveshare-master/Waveshare-master/RP2350-Touch-LCD-3.49/src/MicroPython"
OUT_WIN="/mnt/c/Users/gopin/Downloads/Waveshare-master/Waveshare-master/flash"
MP_COMMIT=27544a2d81

mkdir -p "$BUILD"
cd "$BUILD"

# 1. Standalone ARM cross-toolchain (no sudo needed)
if [ ! -x "$BUILD/arm-toolchain/bin/arm-none-eabi-gcc" ]; then
  (curl -fL --retry 3 -o toolchain.tar "https://developer.arm.com/-/media/Files/downloads/gnu/14.2.rel1/binrel/arm-gnu-toolchain-14.2.rel1-x86_64-arm-none-eabi.tar.xz" \
   || curl -fL --retry 3 -o toolchain.tar "https://github.com/xpack-dev-tools/arm-none-eabi-gcc-xpack/releases/download/v14.2.1-1.1/xpack-arm-none-eabi-gcc-14.2.1-1.1-linux-x64.tar.gz")
  mkdir -p arm-toolchain
  tar -xf toolchain.tar -C arm-toolchain --strip-components=1
  rm -f toolchain.tar
fi
export PATH="$BUILD/arm-toolchain/bin:$PATH"
arm-none-eabi-gcc --version | head -1

# 2. MicroPython at the pinned commit
if [ ! -d micropython ]; then
  git clone --filter=blob:none https://github.com/micropython/micropython.git
fi
cd micropython
git checkout "$MP_COMMIT"

# 3. Cross-compiler for .py -> .mpy (host build)
make -C mpy-cross -j"$(nproc)"

# 4. Pico SDK + friends
cd ports/rp2
make BOARD=RPI_PICO2 submodules

# 5. Patched Waveshare modules from the Windows checkout
rm -rf "$BUILD/modules"
mkdir -p "$BUILD/modules"
cp -r "$SRC_WIN"/. "$BUILD/modules/"

# 6. Build firmware with the user C modules
make BOARD=RPI_PICO2 USER_C_MODULES="$BUILD/modules/waveshare_modules.cmake" -j"$(nproc)"

# 7. Deliver as a separate file next to the original
cp build-RPI_PICO2/firmware.uf2 "$OUT_WIN/Waveshare-RP2350-Touch-LCD-3.49-bugfixed.uf2"
echo "BUILD_COMPLETE"

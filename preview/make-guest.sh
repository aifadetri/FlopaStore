#!/bin/bash
# Local ARM Mac builder. All system changes run in a disposable QEMU guest.
set -euo pipefail
cd "$(dirname "$0")/.."
project=$PWD
base=$(cd ../.. && pwd)
d="$base/work/flopaNX-dev/bench"
lab="$base/outputs/FlopaLab/dist/assets"
led="$base/work/led-apps"
mkdir -p dist/lite
tmp=$(mktemp -d "$project/dist/lite/build.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir qa
cat "$lab"/root-{0,1,2,3,4,5}.bin >base.img
cp "$lab"/{app-runtime-v1.tar.gz,flipctl-24.tar.gz} "$led/python3-led-runtime.tar.gz" qa/
cp "$led/python-runtime-aarch64.fap.AppImage" qa/python.AppImage
cp -R "$d/qa/mods" qa/
head -11 "$d/qa/load" >qa/load
for mod in erofs libcrc32c; do
  xzcat "$(find "$d/dk" -name "$mod.ko.xz" -print -quit)" >"qa/mods/$mod.ko"
done
cp "$project/preview/assemble.guest" qa/prepare
cp "$project/preview/runtime.guest" qa/inspect
pool=https://deb.debian.org/debian/pool/main
curl -fsSL "$pool/e/erofs-utils/erofs-utils_1.8.6-1_arm64.deb" -o erofs.deb
curl -fsSL "$pool/s/squashfs-tools/squashfs-tools_4.6.1-1+b1_arm64.deb" -o sq.deb
curl -fsSL "$pool/l/lzo2/liblzo2-2_2.10-3+b1_arm64.deb" -o lzo.deb
shasum -a256 -c - <<'HASH'
dee4655b1f46d6bda9bbc82e52e6dc60bcb98c3801ead160e32cb9f697030af9  erofs.deb
ee0f990bef6693c8249d7a3de4b17f65d549beae84b6d1413421618ac6427914  lzo.deb
c074f409b735b80ca5dbbf415436aef49a162e2daf148de007ffceabf0332304  sq.deb
a67508f1e9446e381df51344c420f9f5fd954f7d14210216969c99d8eca3b3d8  base.img
45215ef23057180bec97de6ff8f2118a5e1d399262f2702ddfdbad744bf50a9b  qa/app-runtime-v1.tar.gz
0759032ecaf88ee3a13bffa60f76690ad81ceedec5eb3a43fe481b631b35d253  qa/flipctl-24.tar.gz
c126fabb10c91e053646d2b12e4c330d5ade818895371053b77aff9f974b0f09  qa/python3-led-runtime.tar.gz
0ae388565a282d71f7cc1db1c0272f8c1d5302bd3cea1a0e82fe4b5aec82170a  qa/python.AppImage
HASH
tar -xOf erofs.deb 'data.tar.*' |tar -xOf - ./usr/bin/mkfs.erofs >qa/mkfs
tar -xOf sq.deb 'data.tar.*' |tar -xOf - ./usr/bin/mksquashfs >qa/mksquashfs
tar -xOf lzo.deb 'data.tar.*' |tar -xOf - '*liblzo2.so.2.0.0' >qa/liblzo2.so.2
chmod +x qa/{mkfs,mksquashfs,python.AppImage,prepare}
(cd qa;find . ! -name '.DS_Store'|cpio -o -H newc >../temp.cpio)
cat "$d/alpine.cpio" temp.cpio >qa.init
mkfile -n 180m out.img
qemu-system-aarch64 -machine virt,accel=hvf -cpu host -smp 4 -m 3100 -display none -nodefaults -serial stdio -monitor none -no-reboot \
 -kernel "$d"/dk/boot/vmlinuz-* -initrd qa.init -append 'console=ttyAMA0 rdinit=/prepare panic=1 quiet' \
 -drive file=base.img,format=raw,if=virtio,readonly=on -drive file=out.img,format=raw,if=virtio >compile.log 2>&1
grep -q 'bytes .* copied,' compile.log || { tail -45 compile.log;exit 1; }
mv out.img ../out.img
cd "$project"
python3 -B preview/pack.py

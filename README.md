<center><img src="OnnTabletUbuntuTouch.png" width="300" /></center>

# Ubuntu Touch for the Onn 8-inch Kids Tablet

This community port boots Ubuntu Touch 24.04.5 LTS with the Lomiri touch interface directly from internal storage on the **onn 100135794 (WM891S)**. On the tested tablet, powering on with USB disconnected started Ubuntu Touch, a finger tap advanced the setup wizard, and the completed setup survived a second reboot. The owner also verified brightness adjustment and sound. [Physical installation record](docs/physical-install.log)

**If your tablet already boots this port, keep your existing installation.** The instructions below provision a fresh device. The first step erases Android user data on a locked tablet. The installer overwrites `boot_b` and initializes an 8 GiB allocation in internal storage. Back up your personal files separately.

## Images

| File | Purpose |
| --- | --- |
| [Ubuntu Touch system image](images/ubuntu.ext4.gz) | Clean, pre-setup ext4 root filesystem with Bluetooth stereo, the Camera launcher settings and the Lomiri flashlight service. The USB installer expands this file inside the dedicated volume. Flashing it directly to an Android partition would overwrite that partition. |
| [Storage seed](images/storage.img.gz) | Fresh 8 GiB ext4 volume with the updated Halium 12 camera recorder and an empty Bluetooth pairing directory. Install it together with the matching system image. |
| [Installer runtime](images/ubuntu.squashfs) | Temporary Ubuntu environment used to write and verify the seed. |
| [Allocation reader](images/allocation-reader.img) | Temporary slot B boot image that reads Android's allocation record over USB. |
| [Tested slot B boot image](images/tested-boot_b.img) | Exact image from the successful unplugged boot. The builder extracts the original kernel, device tree and base ramdisk from it. Its storage map belongs to the original installation. **Always build the final boot image for your own allocation**, even on the same tablet after a reset. |
| [Bluetooth stereo runtime](images/bluetooth-audio-runtime.tar.gz) | In-place audio update for an existing installation. Includes the Bluetooth kernel and services used by the tablet's physical MediaTek radio. |

The installation images and Bluetooth runtime use Git LFS. A source ZIP or a checkout containing small `version https://git-lfs.github.com/spec/v1` files is missing the image data. [SHA-256 checksums](images/SHA256SUMS)

## Hardware and software

| Component | Status on the tested tablet |
| --- | --- |
| Display, touch and storage | Lomiri on the internal 800 × 1280 panel, Mali-G52 rendering, brightness control, touchscreen setup and persistent home verified. |
| microSD | A 4 GB FAT32 card mounted automatically after physical reinsertion. Lomiri showed its storage notification and the tablet user could save, read and remove a file. A separate 8 GB card timed out during SD initialization. |
| Sound and sensors | Owner reports working sound. The fuel gauge, charging, accelerometer and ambient-light sensor reported data. Microphone and long-duration suspend remain unverified. |
| Wi-Fi | NetworkManager detected up to 30 access points in the port tests. Those tests covered scanning only. |
| Bluetooth | Stereo support is included. Ubuntu's Bluetooth controls power the MediaTek radio and discover nearby devices. The SBC audio path passed a simulated-speaker test. Playback on a physical accessory awaits confirmation. |
| Cameras and rear torch | On the test tablet, the rear and front cameras produced decodable 2560 × 1920 and 1600 × 1200 JPEGs. Lomiri’s flashlight control switched the physical enable line on and off. |
| USB-C monitor | The portable monitor displayed **No signal** on the shipped kernel and again with the generic DisplayPort Alt Mode driver loaded on December 1, 2026. The tablet detected the monitor’s USB hub on the second test. |

From 16:25:45 to 16:28:46 EST, the tablet recorded 36 Type-C events, zero DRM events and zero graphics events. After reconnection to the PC, Mir listed the internal 800 × 1280 panel as active and DisplayPort as disconnected. The shipped kernel disables USB Power Delivery, DisplayPort Alt Mode and both MediaTek DisplayPort mux drivers.

The tablet uses a Hynetek HUSB320 for cable detection. This chip lacks the USB Power Delivery messaging required to enter DisplayPort Alt Mode. The bound onsemi FSA4480 switch can route the DisplayPort AUX control channel. Video also requires a transmitter and high-speed lanes to the receptacle. A read of the identity register at each of the two additional addresses declared in the board firmware (`5-0035` and `6-0060`) received no I²C acknowledgement. [HUSB320 driver description](https://lkml.iu.edu/hypermail/linux/kernel/2607.2/06827.html) · [USB-IF Alternate Mode requirements, §4.36](https://www.usb.org/sites/default/files/USB%20Type%20C%20Functional%20Test%20Specification%202024%2003%2003.pdf#page=42) · [FSA4480 block diagram](https://www.onsemi.com/download/data-sheet/pdf/fsa4480-d.pdf#page=1)

For the second test, the generic Linux `typec_displayport` driver was temporarily loaded on the running 4.19.191 kernel. Between 17:03:40 and 17:04:44 EST, including reconnection to the PC, the kernel recorded 24 Type-C events and 16 USB events. It enumerated a class-09 USB hub (`1a40:0101`) twice. It registered no alternate-mode device and reported zero DRM or graphics events. The owner saw **No signal**. Mir subsequently reported DisplayPort disconnected. The test module was unloaded.

Both MediaTek mux variants compiled for ARM64 in separate MT6768 reference configurations with USB Power Delivery enabled. Neither mux's `mediatek,usb_dp` binding nor the reference transmitter's `mediatek,mt6885-dp_tx` binding appears in the stock base device tree or its board overlay. The on-device test used the generic driver only. The `/type_c_port0/displayport` node lists candidate pin assignments. The shared MediaTek configuration also contains that node. The PCB routing remains unverified. [MediaTek mux sources](https://github.com/techyminati/android_kernel_gigaset_mt6768/tree/4fcf681f1778a92c9bc53800046f046af2f135be/drivers/misc/mediatek/typec/dp) · [DisplayPort transmitter driver](https://github.com/techyminati/android_kernel_gigaset_mt6768/blob/4fcf681f1778a92c9bc53800046f046af2f135be/drivers/gpu/drm/mediatek/mtk_dp.c#L3949-L3952)

Hunan Greatwall requested confidentiality for the WM891S schematics under FCC ID 2APUQWM891S. Public exhibit 7915419 is indexed under “Schematics” but contains a 50-page radio compliance report. The internal photos show the USB daughterboard. They do not resolve where the high-speed pairs go through the board and its ribbon connector. Confirming the physical routing requires the schematic or connector pinout for the matching board revision, or continuity measurements on an unpowered board. USB-C video output remains unsupported on this port. [Manufacturer’s confidentiality request](https://fccid.io/2APUQWM891S/Letter/Confidentiality-request-letter-7915514) · [RF test report](https://fccid.io/2APUQWM891S/Schematics/Test-report-7915419) · [Internal photos, page 17](https://fccid.io/2APUQWM891S/Internal-Photos/Internal-photos-7915518)

Stock Android stays on A. Ubuntu starts on B using the stock 4.19.191 kernel and reads the original B vendor filesystem for the board drivers. Halium 12 matches the vendor API level (31). Android allocates storage once through its Dynamic System Updates (DSU) service. On startup, the Ubuntu ramdisk checks the live allocation against its own copy before creating a device-mapper volume. Ubuntu mounts its system read-only and its home read-write. No microSD is required. [Board startup scripts](build/ramdisk/onn) · [Upstream Ubuntu and Halium artifacts](docs/upstream-images.json)

## microSD on an existing installation

The current storage image includes the microSD hotplug fix. On earlier installations, the kernel can identify a card while its device files are missing from `/dev`. The kernel was built without devtmpfs. This board-specific rule creates the external reader's device files during insertion so Ubuntu Touch can recognize and mount the filesystem. To install the fix on an earlier version, run these commands with Developer Mode enabled, then reinsert the card. Ubuntu Touch mounts recognized volumes under `/media/phablet`. [microSD rule](port/hardware/55-onn-microsd.rules)

```sh
adb -s "$SERIAL" push port/hardware/55-onn-microsd.rules /home/phablet/.cache/
adb -s "$SERIAL" shell -t 'sudo install -m 0644 /home/phablet/.cache/55-onn-microsd.rules /etc/udev/rules.d/55-onn-microsd.rules && sudo udevadm control --reload-rules'
```

## Camera and flashlight update for installed tablets

Fresh installs from the current system and storage images already include these fixes. Use this procedure to update a tablet installed from the earlier images. Close Camera first. With Developer Mode enabled, run these commands from the repository on the connected computer. The privileged steps prompt for the tablet user's password or PIN. Reboot Ubuntu Touch after the recorder update.

```sh
SERIAL=your_tablet_serial
adb -s "$SERIAL" shell mkdir -p /home/phablet/.cache/onn-hardware
adb -s "$SERIAL" push port/hardware/. /home/phablet/.cache/onn-hardware/
adb -s "$SERIAL" shell sh /home/phablet/.cache/onn-hardware/install.sh
adb -s "$SERIAL" shell -t sudo sh /home/phablet/.cache/onn-hardware/wait-for-bluetooth.sh
adb -s "$SERIAL" shell -t sudo sh /home/phablet/.cache/onn-hardware/update-recorder.sh
```

If the tablet exposes its USB network interface, the same update can be installed over SSH. The tested Ubuntu Touch USB connection used the address and port below. Run these commands on the computer with the tablet connected.

```sh
TABLET=phablet@10.15.19.82
ssh -p 8022 "$TABLET" 'mkdir -p ~/.cache/onn-hardware'
scp -P 8022 port/hardware/* "$TABLET:.cache/onn-hardware/"
ssh -t -p 8022 "$TABLET" 'sh ~/.cache/onn-hardware/install.sh && sudo sh ~/.cache/onn-hardware/wait-for-bluetooth.sh && sudo sh ~/.cache/onn-hardware/update-recorder.sh'
```

Open **Camera** from the app drawer. The Camera 4.2.1 launcher now selects the installed GStreamer player for playback. The Android camera backend still supplies the viewfinder and captures. The previous crash occurred when the shutter sound's player tried to create a video buffer for the camera preview. This setting applies only to Camera 4.2.1. Check the launcher unit name before carrying it forward to a new Camera version.

Open the **Battery** indicator and toggle **Flashlight**. The indicator sends the request to a user service that calls the MediaTek camera provider on the rear camera. On the tested tablet, GPIO 6 on the AW3641E flash driver changed from low to high and back to low. The in-place installer stores its session overrides in the Ubuntu user's home directory. The current system image supplies them to the session at first boot. [Camera and flashlight installer](port/hardware/install.sh) · [Torch service implementation](port/hardware/onn-torch.py)

Both sensors produced decodable photos after a normal reboot, and the flashlight enable pin repeated the same on/off transition. Optical flash intensity has not been measured.

**Video recording.** Halium uses PulseAudio and skips acquiring an Android audio session. When Camera stopped recording, the Android recorder still tried to release that session and waited for the absent AudioFlinger service. The recorder update loads a small compatibility library only in the 32-bit camera service. After reboot, both cameras recorded and stopped on repeated tests. The H.264 frames and AAC audio decoded on the tablet, and the decoded audio reproduced a 440 Hz test signal. The 720p rear clips had shorter audio tracks. One measured 9.51 seconds of video and 8.15 seconds of audio, and the longer clip measured 19.34 and 16.82 seconds. Expect audio sync issues on this build. These tests used a synthetic audio source. The acoustic microphone still needs a physical test. [Halium recorder source patch](https://github.com/Halium/hybris-patches/blob/halium-12.0/frameworks/av/0005-halium-Enable-video-and-audio-recording-from-camera.patch) · [Camera service compatibility source](port/hardware/camera-session.cpp)

The recorder installer checks the original Halium image hash, prepares a copy on internal storage, runs an ext4 check and selects the new file atomically. Allow roughly 460 MiB of free space. It keeps the original alongside the update. To rebuild the bundled library with Android NDK r28c, run this command from the repository root with the NDK LLVM bin directory on your PATH.

```sh
clang --target=armv7a-linux-androideabi31 -Oz -fPIC -shared -nostdlib -fno-exceptions -fno-rtti -fuse-ld=lld -Wl,-soname,libonn-camera-session.so -Wl,--no-undefined -o port/hardware/libonn-camera-session.so port/hardware/camera-session.cpp
```

The native bridge waits for a compatible kernel to provide `/dev/vhci`. The stereo update uses the board's existing MediaTek firmware. [Native bridge configuration](port/hardware/wait-for-bluetooth.sh) and [Bluetooth stereo installation and tests](port/bluetooth-audio/README.md).

On a tablet upgraded using the in-place installer, restore the original recorder from its saved backup with `sudo sh update-recorder.sh --restore` from the tablet-side update directory and reboot. To remove the camera launcher, flashlight and Bluetooth settings, run `sh install.sh --remove` and `sudo sh wait-for-bluetooth.sh --remove` in that directory.

## 1. Get the package and check compatibility

Commands below use Bash (Git Bash on Windows), Python 3.11+, OpenSSL, Git LFS and Android SDK Platform Tools. Windows needs working ADB, bootloader fastboot and USB serial drivers. Connect only the target tablet. Allow at least 20 GB free on the host for the LFS checkout and firmware backup, and more than 8 GiB free on the tablet for Android's allocation. [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) · [Git LFS](https://git-lfs.com/)

```sh
git lfs install
git clone http://localhost:3000/admin/OnnTabletUbuntuTouch.git
cd OnnTabletUbuntuTouch
git lfs pull
(cd images && sha256sum -c SHA256SUMS)
mkdir -p local
python -m venv local/venv
# Git Bash on Windows
source local/venv/Scripts/activate
# On Linux use: source local/venv/bin/activate
python -m pip install pyserial==3.5
```

Enable USB debugging in Android's Developer options and accept the computer's authorization prompt. Set `SERIAL` to the tablet's identifier. On Git Bash, `export MSYS2_ARG_CONV_EXCL='*'` prevents translation of Android paths passed to ADB. If connecting from another computer, replace `localhost:3000` in the clone URL with your Gitea server address.

```sh
adb devices -l
SERIAL=your_tablet_serial
adb -s "$SERIAL" shell getprop ro.product.model
adb -s "$SERIAL" shell getprop ro.build.display.id
adb -s "$SERIAL" shell getprop ro.build.fingerprint
adb -s "$SERIAL" shell getprop ro.boot.slot_suffix
```

The tested combination is `100135794`, build `100135794_20260331`, fingerprint `onn/100135794/100135794:14/UP1A.231005.007/1774941999:user/release-keys` and slot `_a`. Stock B contained an older incremental build, `1768803333`. The installer depends on this A/B firmware combination. The backup step below verifies the exact partition contents. Other onn 8-inch models and firmware combinations need their own port.

## 2. Unlock and save stock firmware

If the bootloader is already unlocked, skip the unlock. Otherwise enable **OEM unlocking** in Android Developer options, copy your personal files off the tablet, then run:

```sh
adb -s "$SERIAL" reboot bootloader
fastboot -s "$SERIAL" getvar product
# Expect tb8786p1_64_k419 before continuing.
fastboot -s "$SERIAL" flashing unlock
```

Confirm the factory reset on the tablet. Start stock Android again, complete its initial setup, re-enable USB debugging and authorize the computer again. The Ubuntu port uses the unlocked bootloader.

The original readback used Andy Yan's ARM64 vanilla TrebleDroid LineageOS 21 as a temporary DSU guest. Its developer ADB service can read the physical partitions. If you already have a verified backup from this exact stock layout, retain it and proceed to step 3. Otherwise download `lineage-21.0-20261109-UNOFFICIAL-arm64_bvN.img.gz` into `local/guest/`. [Guest download](https://sourceforge.net/projects/andyyan-gsi/files/lineage-21-pre-qpr2-td/lineage-21.0-20261109-UNOFFICIAL-arm64_bvN.img.gz/download)

```sh
guest=lineage-21.0-20261109-UNOFFICIAL-arm64_bvN.img.gz
echo "7e56f0ea7a58e7bda51801b36d946e7751daf2203a4536e263f277f70781c75e  local/guest/$guest" | sha256sum -c -
adb -s "$SERIAL" reverse tcp:8765 tcp:8765
# In a second host terminal, from the repository root, serve the verified file:
# python -m http.server 8765 --bind 127.0.0.1 --directory local/guest
adb -s "$SERIAL" shell am start -n com.android.dynsystem/.VerificationActivity \
  -a android.os.image.action.START_INSTALL -d "http://127.0.0.1:8765/$guest" \
  --el KEY_SYSTEM_SIZE 2548965376 --el KEY_USERDATA_SIZE 4294967296
```

Approve the temporary installation. When Android says the dynamic system is ready, tap **Restart** in that notification. The LineageOS setup screen is expected here. Enable USB debugging and rooted debugging in the developer guest if needed, and authorize this host. From the repository root:

```sh
adb -s "$SERIAL" root
adb -s "$SERIAL" wait-for-device
adb -s "$SERIAL" shell id -u       # expect 0
python tools/backup-stock.py --serial "$SERIAL" local/stock-backup
```

The reader checks 30 partitions, including the full `super` image, against the tablet and the pinned manifest. Keep this backup outside Git. For an interrupted capture, remove only the incomplete `.partial` file for the affected partition, then retry. A hash mismatch indicates different firmware. The stock backup was verified by readback. A full-device restore has not been tested. [Stock partition manifest](docs/stock-partitions.json)

Return to stock Android by disabling the temporary guest and rebooting. Confirm the stock fingerprint and `_a` again. Stop the temporary HTTP server.

```sh
adb -s "$SERIAL" shell gsi_tool disable
adb -s "$SERIAL" reboot
```

## 3. Allocate storage and build boot images for this tablet

While running **stock Android on A**, request a single, data-only 8 GiB allocation. Android replaces its previous guest. Wait for the installation to finish; keep this new allocation **installed and disabled**. Selecting Restart in the DSU notification at this stage would attempt to boot the empty guest.

```sh
adb -s "$SERIAL" shell am start -n com.android.dynsystem/.VerificationActivity \
  -a android.os.image.action.START_INSTALL --el KEY_USERDATA_SIZE 8589934592 \
  --ez KEY_ENABLE_WHEN_COMPLETED false
# After installation completes, enter bootloader fastboot.
adb -s "$SERIAL" reboot bootloader
fastboot devices
python tools/start-slot-b.py --serial "$SERIAL" images/allocation-reader.img
python port/send-usb-test.py --read-allocation local/lp_metadata
python port/inspect-dsu-storage.py local/lp_metadata --volume-table
openssl genrsa -out local/boot-signing.pem 2048
python tools/build-boot.py local/lp_metadata local/boot-signing.pem local/boot
```

Keep the signing key private. Use a fresh output directory for each build. The builder accepts a single writable 8 GiB `userdata_gsi` partition on the expected backing device, inserts its metadata and extents into the ramdisk, signs each boot image, and verifies its Android Verified Boot footer and payload. The reader returns to the bootloader. The prebuilt reference uses 78 extents; another allocation can have a different layout.

## 4. Install and boot Lomiri

Run each pair in order. Keep USB connected until the final boot. Each installer returns to bootloader fastboot. Wait for its confirmation and for `fastboot devices` to list the tablet before starting the next stage.

```sh
python tools/start-slot-b.py --serial "$SERIAL" local/boot/seed-install.img
python port/send-usb-test.py --install-volume images/ubuntu.squashfs images/storage.img.gz
# Expect ONN-UT VOLUME VERIFIED

python tools/start-slot-b.py --serial "$SERIAL" local/boot/root-install.img
python port/send-usb-test.py --install-kernel-root images/ubuntu.ext4.gz
# Expect ONN-UT ROOT VERIFIED

python tools/start-slot-b.py --serial "$SERIAL" local/boot/ubuntu-boot.img
```

Finish Ubuntu Touch setup and reboot once. Open **Camera** from the app drawer, **Battery → Flashlight** for the rear light, or **System Settings → Bluetooth** to pair a stereo accessory. The port records the first Lomiri boot and marks B successful through the boot-control HAL after a second boot with a writable home and a working graphical session. To verify the result yourself, disconnect USB, power the tablet off and back on, and check that your setup is retained. The tested installation had about 3.07 GB available after setup. The normal boot image has no USB loader or diagnostic restart timer.

If a hash, slot, filesystem or allocation check fails, record the first error and return to A. Recreating the DSU, discarding it, resetting Android or changing the stock layout invalidates the saved mapping and can erase Ubuntu data. Preserve the allocation while using Android. Leave the bootloader unlocked while custom images are installed.

## Return to stock Android

From **bootloader fastboot** with this tablet connected:

```sh
fastboot -s "$SERIAL" getvar product             # tb8786p1_64_k419
fastboot -s "$SERIAL" getvar slot-successful:a   # yes
fastboot -s "$SERIAL" set_active a
fastboot -s "$SERIAL" reboot bootloader
fastboot -s "$SERIAL" getvar current-slot       # wait for a
fastboot -s "$SERIAL" reboot
```

To return to an intact Ubuntu installation, use the same sequence with `set_active b` and confirm `current-slot: b`. Android system updates can replace the inactive boot slot. Keep a separate backup of files you create in Ubuntu.

## Port sources and verification

[Host tools](tools) cover stock readback, boot image assembly and slot B flashing. [Installer scripts](port) validate the DSU mapping and USB transfers. The [ramdisk overlay](build/ramdisk) configures the vendor mount, touchscreen firmware, Wi-Fi, compositor and boot confirmation. The [board profile](build/100135794.yaml), [upstream archive manifest](docs/upstream-images.json), [userspace assembly script](build/build-rootfs.sh) and [original seed assembly script](build/build-storage-volume.sh) document how the Linux build VM produced the intermediate filesystems. Normal installation uses the checksummed images above.

The working unit first ran a RAM-based Alpine test, then Ubuntu Touch with Halium and Lomiri. Those exploratory steps are unnecessary for installing the published images. The original unit's first storage seed needed an ext4 repair after online growth. This package ships a clean seed already expanded offline to 8 GiB. Its installer completed a full write and readback on a fresh disk image. With the original allocation metadata the builder reproduced the tested kernel, device tree, base ramdisk and contents of every final overlay file. The three rebuilt images passed AVB verification. The owner verified a physical cold boot of the original port. The device tests above used its in-place hardware updates. The integrated images were built and checked offline without copying a tablet home, passcode or pairing database.

To rebuild the integrated filesystems on a Linux machine, start with disposable copies of the system and storage images from commit `dd44d4c`. Decompress each gzip file and loop-mount the two ext4 filesystems read/write at separate empty directories. With the current checkout and its Git LFS files present, run the following as root. The script checks the board profile, clean seed and component versions before applying the hardware updates. Unmount the two filesystems, run `e2fsck -fn` on each image, then gzip them for distribution. New ext4 builds can differ at the byte level. The host sender and both installer ramdisks must use the sizes and hashes of the distributed artifacts. [Offline hardware integration script](build/apply-hardware.sh)

```sh
sudo bash build/apply-hardware.sh /mnt/onn-root /mnt/onn-seed
```

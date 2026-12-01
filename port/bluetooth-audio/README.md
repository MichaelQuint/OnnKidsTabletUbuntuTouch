# Bluetooth stereo on the onn 100135794

This update adds Bluetooth headphone and speaker output to the Ubuntu Touch 24.04 port for the WM891S. Open **System Settings → Bluetooth**, put the accessory in pairing mode and select its name. Confirm any pairing prompt. A connected stereo accessory becomes the **Bluetooth Stereo** sound output. Disconnecting it restores the previous output.

## Install on the existing port

Fresh installs from the current system and storage images already include Bluetooth stereo. Their program files reside on the system image and pairing records live on the writable volume. To update an earlier installation in place, use the following procedure.

From the repository root on the computer, with the tablet's developer connection available, run the following commands. The runtime is a 47 MiB Git LFS download. The tablet uses internal storage for the update and pairing records.

```sh
git lfs pull --include="images/bluetooth-audio-runtime.tar.gz"
TABLET=phablet@10.15.19.82
ssh -p 8022 "$TABLET" 'mkdir -p ~/.cache/bluetooth-audio'
scp -r -P 8022 port/bluetooth-audio "$TABLET:.cache/"
scp -P 8022 port/hardware/wait-for-bluetooth.sh images/bluetooth-audio-runtime.tar.gz "$TABLET:.cache/bluetooth-audio/"
ssh -t -p 8022 "$TABLET" 'cd ~/.cache/bluetooth-audio && sudo sh wait-for-bluetooth.sh && sudo sh install.sh'
```

The installer checks the board, the Ubuntu indicator package version and the file checksums. It installs the services under `/etc/systemd/system` and in the graphical user's session. The runtime lives under `/userdata/onn-bluetooth-audio`. The pairing database lives in a private 16 MiB filesystem in its `state` directory. Installation takes effect during the current session. [Installer](install.sh)

## What was tested

| Test | Result |
| --- | --- |
| Physical MediaTek radio | The vendor controller initialized and received 422 LE advertising events during an eight-second scan. |
| Ubuntu Touch controls | The actual indicator action powered the adapter off and on. The Lomiri Settings panel backend started discovery, populated its available-device model and stopped discovery. |
| Sound routing on the tablet | A 440 Hz stereo test signal reached the bridge's PCM output. Disconnecting the test output restored the tablet speaker. |
| Bluetooth audio protocol | With two simulated Bluetooth Classic controllers, the Linux source and receiver negotiated stereo SBC at 44.1 kHz. The receiver decoded 489,984 bytes of PCM, including the two-second tone. |
| Physical headphones or speaker | Owner playback and reconnection test pending. The shipped profile is stereo A2DP output. |

The helper used about 268 MiB of resident memory and 3.9% of one CPU core in a ten-second idle sample on this tablet. Battery life and sustained playback latency still need measurement.

To repeat discovery using the same backend as the Settings panel, run the following on the tablet over the developer connection. It prints device counts and stops its scan after twelve seconds.

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software qmlscene \
  -I /usr/lib/aarch64-linux-gnu/lomiri-system-settings/private \
  ~/.cache/bluetooth-audio/check-settings.qml
```

## How the board works

The stock 4.19 kernel has both `CONFIG_BT` and `CONFIG_RFKILL` disabled. MediaTek's Android HAL still initializes the physical radio and loads its firmware. A small Linux guest supplies the missing Bluetooth kernel interfaces. BlueZ and BlueALSA run together in that guest so they can exchange the media socket. The guest has no network adapter. The board bridge carries HCI commands, events and data between the controller and guest. This firmware advertises the Synchronization Train feature and rejects its parameter command, so the board bridge clears the corresponding advertised bit. [Board transport](bridge.py) · [BlueZ](https://github.com/bluez/bluez) · [BlueALSA](https://github.com/arkq/bluez-alsa/tree/v4.3.1)

A limited service exposes adapter, device and pairing operations to the tablet's normal system bus. Ubuntu's own pairing agent handles prompts. PulseAudio sends the selected stereo output to BlueALSA. The board's indicator build uses the upstream BlueZ power-setting path when opening the kernel rfkill interface fails. [Settings service](settings-service.py) · [Audio routing](audio-output.py) · [Indicator patch](indicator-rfkill.patch)

## Rebuild

The runtime build uses an x86_64 Linux host with root access, curl, tar, cpio, gzip, kmod, binutils and Python 3. It verifies the Alpine 3.24.4 bootstrap tarballs and Linux 6.18.66 package, then installs the ARM64 programs with Alpine's signed package manager. The prebuilt archive digest is recorded in the installer manifest. Repository updates can change transitive package availability. [Runtime build](build-runtime.sh) · [Alpine package sources](https://gitlab.alpinelinux.org/alpine/aports/-/tree/3.24-stable)

```sh
sudo bash port/bluetooth-audio/build-runtime.sh "$PWD/bluetooth-audio-runtime.tar.gz"
```

For the indicator cross-build, use x86_64 Ubuntu 22.04 with Git, valac, pkg-config, gcc-aarch64-linux-gnu, binutils-aarch64-linux-gnu, libglib2.0-dev, libnotify-dev and libayatana-common-dev. Pass the mount point of the port's system squashfs to the script. It uses the runtime libraries from that image and pins the source commit behind release 26.6.1. [Indicator build](build-indicator.sh) · [Upstream source](https://github.com/AyatanaIndicators/ayatana-indicator-bluetooth/tree/a4c9d40d00c2d4821210651a105d7d4a4b814c06) · [Indicator license](COPYING.indicator)

```sh
bash port/bluetooth-audio/build-indicator.sh /mnt/onn-ubuntu "$PWD/onn-bluetooth-indicator"
```

## Remove the update

Run `sudo sh ~/.cache/bluetooth-audio/install.sh --remove` on the tablet to disable the services and restore the distro's Bluetooth indicator. The pairing database is retained for a later reinstall.

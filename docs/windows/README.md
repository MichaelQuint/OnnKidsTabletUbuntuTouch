# Windows USB drivers for the WM891S

Use a USB data cable. If Android, the bootloader, or fastbootd fails to appear in Android Platform Tools, open **Device Manager → device properties → Details → Hardware Ids**. Check while the tablet is in the mode you want to use.

| Tablet mode | Driver on the test PC |
| --- | --- |
| Bootloader fastboot (`USB\VID_0E8D&PID_201C`) | Signed MediaTek WinUSB driver from Windows Update. Check **Windows Update → Advanced options → Optional updates → Driver updates**, or use the [matching Microsoft Update Catalog package](https://www.catalog.update.microsoft.com/Search.aspx?q=67446b50-e7f8-454a-9155-f48ddf362d01). |
| Android userspace fastbootd (`USB\VID_18D1&PID_4EE0`) | Signed Google USB Driver r13. Download the driver from [Android Developers](https://developer.android.com/studio/run/win-usb). |
| Ubuntu installer USB serial (`USB\VID_1D6B&PID_0104`) | Windows USB serial class driver. Look for **USB Serial Device (COM…)** under **Ports (COM & LPT)** after the installer stage boots. |

For a downloaded driver, extract its package, then select **Update driver → Browse my computer for drivers** in Device Manager and choose the extracted folder containing `android_winusb.inf`. Approve the Windows administrator prompt. Reconnect the tablet and check `fastboot devices` in that mode. For the unlock, use the bootloader with the MediaTek driver. [Microsoft driver catalog details](https://www.catalog.update.microsoft.com/ScopedViewInline.aspx?updateid=67446b50-e7f8-454a-9155-f48ddf362d01) · [Android Windows driver installation](https://developer.android.com/studio/run/oem-usb)

## Google USB Driver r13 publisher certificate

The repository includes the public Google LLC code-signing certificate extracted from the verified r13 catalog. It applies to the Google driver used for fastbootd. The r13 x64 and x86 catalogs have the same signer. Windows can validate the original timestamped catalog after the certificate's expiration date. [Download the Google driver publisher certificate](google-usb-driver-r13-publisher.cer)

- Subject `Google LLC`
- Issuer `DigiCert Assured ID Code Signing CA-1`
- SHA-256 `5f2f2840c6e51d17f09334ada05d9dcdd9aeeb11af0ae163816757d539abe3ee`

Install the official driver first. If you need to pretrust the publisher for that package, check the extracted catalog with PowerShell. The expected status is `Valid` and the signer thumbprint is `A3958AE522F3C54B878B20D7B0F63711E08666B2`.

```powershell
$driverFolder = Read-Host 'Folder containing the extracted Google USB driver'
$catalog = Get-AuthenticodeSignature (Join-Path $driverFolder 'androidwinusba64.cat')
$catalog.Status
$catalog.SignerCertificate.Thumbprint
Get-FileHash .\docs\windows\google-usb-driver-r13-publisher.cer -Algorithm SHA256
```

After verifying the signature and the certificate hash, open the included `.cer` and select **Install Certificate → Local Machine → Place all certificates in the following store → Trusted Publishers**. Approve the administrator prompt, then retry the driver installation. Keep Windows driver signature enforcement enabled. [Microsoft Trusted Publishers documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/trusted-publishers-certificate-store)

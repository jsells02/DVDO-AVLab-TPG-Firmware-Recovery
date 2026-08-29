# Recovering a DVDO AVLab TPG Stuck in Firmware-Update Mode

## Summary

This documents a successful recovery of a DVDO AVLab TPG that stopped booting normally after a firmware update attempt. On every power-up, all front-panel lights remained illuminated and the unit mounted on macOS as a removable drive named `AVLab TPG`.

The drive contained this file:

```text
avfw0000.sii
```

Deleting that file and copying the official firmware back—as described by the normal update procedure—failed with:

```text
fcopyfile failed: No space left on device
```

The successful recovery was to overwrite `avfw0000.sii` **in place**, without deleting, truncating, or recreating it. This reused the file's existing FAT12 cluster chain and required no additional free space.

After the in-place write and a power cycle, the AVLab TPG booted normally. Returning it manually to firmware-update mode showed:

```text
avfw0103.sii
```

This confirmed that the bootloader recognized the restored firmware as version 1.03.

## Affected device and firmware

- Device: DVDO AVLab TPG
- Recovery computer: macOS
- Firmware package: `AVLab_TPG_FW_01_03_769.sii`
- Firmware file size: 516,096 bytes
- SHA-256 of the file used in this recovery:

```text
45331d25d7e688e73e1cdb833caf7c19aaeac30ced930f3ccc82086a308efebd
```

DVDO identifies AVLab TPG software 1.03.8 as the final software on its [legacy-products page](https://dvdo.com/pages/legacy-products). Obtain firmware from an official or otherwise trusted source and verify that it is intended for this exact device.

## Symptoms

The failed update produced all of the following:

- All front-panel lights stayed on after power-up.
- The device did not start in its normal operating mode.
- It automatically appeared as an external USB drive.
- The drive contained `avfw0000.sii` instead of a versioned filename.
- Attempts to replace the file using Finder, `cp`, `cp -X`, or shell redirection failed.
- macOS reported that the writable FAT12 volume was completely full.

Example diagnostic output:

```text
File System Personality:   MS-DOS FAT12
Disk Size:                 518.1 KB (518144 Bytes)
Volume Total Space:        517.1 KB (517120 Bytes)
Volume Free Space:         0 B
Media Read-Only:           No
Volume Read-Only:          No
```

Both the exposed `avfw0000.sii` file and the replacement firmware were exactly 516,096 bytes.

## Root cause

The AVLab bootloader exposes a very small FAT12 volume that behaves more like a firmware mailbox than a conventional flash drive. The existing firmware object occupies essentially the entire usable data area.

Normal file-replacement methods delete, truncate, or recreate the destination file. That requires the filesystem or bootloader to free and reassign clusters. In this failed-update state, the volume continued to report zero free space, so those methods could not install the replacement—even though it was exactly the same size as the existing file.

The working method opened the existing file with read/write access only:

- no `O_CREAT`;
- no `O_TRUNC`;
- no deletion; and
- no new cluster allocation.

It then replaced all 516,096 bytes at their existing offsets and forced the write to storage with `fsync()`.

## Recovery procedure

### Important precautions

- Use this only when the device still mounts as `AVLab TPG` and contains a 516,096-byte `avfw0000.sii` file.
- Confirm that the replacement firmware is for the DVDO AVLab TPG.
- Do **not** delete `avfw0000.sii` before running the script.
- Do **not** format the volume.
- Do **not** run `newfs_msdos`, Disk Utility erase operations, or write the firmware directly over the raw disk device with `dd`.
- Keep the TPG powered and connected throughout the write.

### 1. Verify the mounted file

With the AVLab TPG mounted in firmware-update mode, run:

```bash
ls -l "/Volumes/AVLab TPG/avfw0000.sii"
```

For this recovery, the expected size was:

```text
516096
```

Also verify the downloaded firmware:

```bash
stat -f "%z bytes" "/path/to/AVLab_TPG_FW_01_03_769.sii"
shasum -a 256 "/path/to/AVLab_TPG_FW_01_03_769.sii"
```

Do not proceed if the file size is unexpected or the firmware came from an untrusted source.

### 2. Create the recovery script

Save the following as `dvdo_avlab_recover.py`:

```python
import hashlib
import os
from pathlib import Path

# Change this to the actual location of the official firmware file.
SOURCE = Path("/path/to/AVLab_TPG_FW_01_03_769.sii")
DESTINATION = Path("/Volumes/AVLab TPG/avfw0000.sii")
EXPECTED_SIZE = 516_096

image = SOURCE.read_bytes()
source_hash = hashlib.sha256(image).hexdigest()

print(f"Firmware size: {len(image)} bytes")
print(f"Source SHA256: {source_hash}")

if len(image) != EXPECTED_SIZE:
    raise SystemExit(
        f"Unexpected firmware size: {len(image)} bytes; "
        f"expected {EXPECTED_SIZE}."
    )

if not DESTINATION.exists():
    raise SystemExit(f"Destination does not exist: {DESTINATION}")

if DESTINATION.stat().st_size != EXPECTED_SIZE:
    raise SystemExit(
        f"Unexpected destination size: {DESTINATION.stat().st_size} bytes; "
        f"expected {EXPECTED_SIZE}."
    )

# Critical: open the existing file without O_CREAT or O_TRUNC.
fd = os.open(DESTINATION, os.O_RDWR)

try:
    offset = 0

    while offset < len(image):
        written = os.pwrite(fd, image[offset:], offset)

        if written <= 0:
            raise OSError("Write returned zero bytes")

        offset += written

    os.fsync(fd)
finally:
    os.close(fd)

print(f"Wrote {offset} bytes in place.")

# Read the file back and verify it byte for byte.
check = DESTINATION.read_bytes()
device_hash = hashlib.sha256(check).hexdigest()

print(f"Source SHA256: {source_hash}")
print(f"Device SHA256: {device_hash}")

if check != image:
    raise SystemExit("VERIFY FAILED: device contents differ from the firmware.")

print("VERIFY OK: device file exactly matches firmware.")
```

### 3. Set the firmware path

Edit this line in the script so it points to the downloaded `.sii` file:

```python
SOURCE = Path("/path/to/AVLab_TPG_FW_01_03_769.sii")
```

Do not change the destination unless the mounted volume or recovery filename is genuinely different:

```python
DESTINATION = Path("/Volumes/AVLab TPG/avfw0000.sii")
```

### 4. Run the script

```bash
python3 dvdo_avlab_recover.py
```

The successful result from this recovery was:

```text
Firmware size: 516096 bytes
Source SHA256: 45331d25d7e688e73e1cdb833caf7c19aaeac30ced930f3ccc82086a308efebd
Wrote 516096 bytes in place.
Source SHA256: 45331d25d7e688e73e1cdb833caf7c19aaeac30ced930f3ccc82086a308efebd
Device SHA256: 45331d25d7e688e73e1cdb833caf7c19aaeac30ced930f3ccc82086a308efebd
VERIFY OK: device file exactly matches firmware.
```

The matching hashes prove that the file exposed by the device contains an exact copy of the replacement firmware.

### 5. Power-cycle the TPG

After `VERIFY OK`:

1. Allow a few seconds for all writes to settle.
2. Disconnect power from the AVLab TPG.
3. Reconnect it normally, without pressing the firmware-update button.

In the successful case documented here, the unit returned to normal operation immediately after this power cycle.

### 6. Confirm the recovery

After confirming normal operation, manually enter firmware-update mode again and list the volume:

```bash
ls -la "/Volumes/AVLab TPG"
```

The recovered unit showed:

```text
-rwx------  1 user  staff  516096 Jan 11  2008 avfw0103.sii
```

The change from `avfw0000.sii` to `avfw0103.sii`, together with a normal boot, confirmed that the bootloader recognized firmware version 1.03.

## Why the script works

The difference is the way the destination is opened:

```python
os.open(DESTINATION, os.O_RDWR)
```

There is deliberately no `O_TRUNC` flag and no `O_CREAT` flag. The script writes over the file's existing bytes with `os.pwrite()`, preserving the already-allocated FAT12 cluster chain.

By contrast:

- Finder replacement normally creates or stages a new file.
- `cp` normally replaces the destination through filesystem operations that may truncate, create, and copy metadata.
- `cat firmware.sii > avfw0000.sii` opens the destination with truncation.

Those approaches depend on normal free-space and allocation behavior. The non-truncating script does not.

## If recovery does not succeed

Stop if any of the following occurs:

- the mounted recovery file is not exactly the expected size;
- the source firmware size is different;
- the script reports an input/output error;
- the source and device hashes do not match; or
- the device no longer enumerates over USB.

Do not escalate to formatting or raw-disk writes without a verified map of the bootloader's virtual-disk layout. Those actions could overwrite filesystem or bootloader-controlled structures and make recovery more difficult.

This procedure records one successful real-world recovery. It is not an official DVDO recovery procedure and should be used carefully and at the owner's risk.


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

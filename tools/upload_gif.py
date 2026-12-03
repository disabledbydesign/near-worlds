"""Upload one GIF to the AK980 screen over the USB cable (Windows). One attempt, no retries.

    python tools/upload_gif.py preview/test-card.gif          # rehearsal: sends nothing
    python tools/upload_gif.py preview/test-card.gif --send   # writes the keyboard's flash once

Every --send is a flash write. See docs/memory-wear.md and docs/protocol.md.

Our own code. The packet layout follows facts documented by j0p3s/AK980-Manager
(docs/PROTOCOL.md at 9d9b257) for USB ID 0C45:8009; d991d/ajazz-control describes
a similar sequence. No code was copied from either.
"""
import argparse
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes as w
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageSequence

WIDTH, HEIGHT, MAX_FRAMES = 240, 135, 140
BLOCK = 4096
HARDWARE = "vid_0c45&pid_8009"  # the cable connection only, never the dongle
DRIVER_EXE = "DeviceDriver.exe"
LOG = Path(__file__).resolve().parent.parent / "preview" / "uploads.log"

hid = ctypes.WinDLL("hid")
setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class GUID(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]


class InterfaceData(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("guid", GUID), ("flags", w.DWORD), ("reserved", ctypes.c_void_p)]


class Caps(ctypes.Structure):
    _fields_ = [("usage", w.USHORT), ("usage_page", w.USHORT), ("input_len", w.USHORT),
                ("output_len", w.USHORT), ("feature_len", w.USHORT), ("rest", w.USHORT * 27)]


setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, w.LPCWSTR, w.HWND, w.DWORD]
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                                 w.DWORD, ctypes.c_void_p]
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                                      w.DWORD, ctypes.c_void_p, ctypes.c_void_p]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
k32.CreateFileW.restype = w.HANDLE
k32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
k32.CloseHandle.argtypes = [w.HANDLE]
k32.WriteFile.argtypes = [w.HANDLE, ctypes.c_char_p, w.DWORD, ctypes.c_void_p, ctypes.c_void_p]
hid.HidD_SetFeature.argtypes = [w.HANDLE, ctypes.c_char_p, w.ULONG]
hid.HidD_GetFeature.argtypes = [w.HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_GetPreparsedData.argtypes = [w.HANDLE, ctypes.c_void_p]
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.c_void_p]


def open_device(path, access):
    handle = k32.CreateFileW(path, access, 3, None, 3, 0, None)
    if handle == w.HANDLE(-1).value:
        raise OSError(f"cannot open the keyboard (Windows error {ctypes.get_last_error()})")
    return handle


def hid_paths():
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    devices = setupapi.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)
    try:
        index = 0
        while True:
            data = InterfaceData()
            data.size = ctypes.sizeof(data)
            if not setupapi.SetupDiEnumDeviceInterfaces(devices, None, ctypes.byref(guid), index,
                                                        ctypes.byref(data)):
                return
            index += 1
            need = w.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(devices, ctypes.byref(data), None, 0,
                                                      ctypes.byref(need), None)
            detail = ctypes.create_string_buffer(need.value)
            ctypes.cast(detail, ctypes.POINTER(w.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if setupapi.SetupDiGetDeviceInterfaceDetailW(devices, ctypes.byref(data), detail, need,
                                                         None, None):
                yield ctypes.wstring_at(ctypes.addressof(detail) + 4)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(devices)


def capabilities(path):
    """Read an interface's report sizes. Sends nothing to the keyboard."""
    handle = open_device(path, 0)
    try:
        parsed = ctypes.c_void_p()
        if not hid.HidD_GetPreparsedData(handle, ctypes.byref(parsed)):
            return None
        caps = Caps()
        hid.HidP_GetCaps(parsed, ctypes.byref(caps))
        hid.HidD_FreePreparsedData(parsed)
        return caps
    finally:
        k32.CloseHandle(handle)


def find_interfaces():
    """Return (command path, picture-data path), checked by usage page and report size."""
    command, data = [], []
    for path in hid_paths():
        if HARDWARE not in path.lower():
            continue
        try:
            caps = capabilities(path)
        except OSError:
            continue
        if caps and caps.usage_page == 0xFF13 and caps.feature_len == 65:
            command.append(path)
        if caps and caps.usage_page == 0xFF68 and caps.output_len == BLOCK + 1:
            data.append(path)
    if len(command) != 1 or len(data) != 1:
        raise OSError(f"expected one command and one data interface, found {len(command)} and {len(data)}. "
                      "Is the keyboard on the USB cable?")
    return command[0], data[0]


def encode_pixel_rgb565(r: int, g: int, b: int, profile: str = "raw") -> int:
    """Convert 8-bit RGB to RGB565.

    Profiles:
      raw   - direct RGB565 truncation (original baseline; best shadow separation)
      ak980 - non-linear compensation tuned from AK980 1.14" calibration card feedback:
              preserves dark indigo shadows (no low-end crush), applies a smooth soft-knee
              midtone red/magenta richness boost (pulling green down in red-dominant hues
              without clipping bright reds or crushing deep pinks together), and uses
              rounded 5-6-5 quantization.
    """
    if profile == "raw":
        return (r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)

    if profile != "ak980":
        raise ValueError(f"unknown color profile: {profile!r}")

    rf, gf, bf = r / 255.0, g / 255.0, b / 255.0
    luma = 0.2126 * rf + 0.7152 * gf + 0.0722 * bf

    # Only compensate mid-to-upper tones; keep darks (luma <= 0.18) untouched so dark
    # indigos stay distinct even at viewing angles.
    mid_weight = max(0.0, min(1.0, (luma - 0.14) / 0.22))
    # Bell curve that peaks in midtones and rolls smoothly back down near 1.0 so bright
    # reds (#FF0000 vs #E00020) and deep pinks do not clip together.
    bell = 4.0 * rf * (1.0 - rf)

    red_excess = max(0.0, rf - max(gf, bf * 0.75))
    if rf > gf and rf > 0.18:
        # Gentle midtone red deepening + soft-knee purity boost (no hard clip)
        rf = rf * (1.0 + 0.10 * bell * mid_weight)
        # Pull green strongly down in red/magenta hues to remove TFT chalky washout,
        # scaling smoothly with how red-dominant the pixel is.
        g_pull = 0.34 * mid_weight * min(1.0, (rf - gf) * 1.8)
        b_pull = 0.14 * mid_weight * min(1.0, red_excess * 1.6)
        gf = gf * (1.0 - g_pull)
        bf = bf * (1.0 - b_pull)
    elif luma > 0.22:
        # Very mild midtone contrast deepen for non-red midtones without touching shadows
        gamma_eff = 1.0 + 0.12 * mid_weight * (1.0 - luma)
        rf = rf ** gamma_eff
        gf = gf ** gamma_eff
        bf = bf ** gamma_eff

    r5 = min(31, max(0, int(round(min(1.0, rf) * 31))))
    g6 = min(63, max(0, int(round(min(1.0, gf) * 63))))
    b5 = min(31, max(0, int(round(min(1.0, bf) * 31))))
    return (r5 << 11) | (g6 << 5) | b5


def build_stream(gif_path, profile: str = "raw"):
    """256-byte frame table, then RGB565 little-endian frames, padded with 0xFF to 4 KiB."""
    frames, delays = [], []
    with Image.open(gif_path) as gif:
        if gif.size != (WIDTH, HEIGHT):
            raise ValueError(f"GIF must be {WIDTH}x{HEIGHT}, not {gif.size[0]}x{gif.size[1]}")
        for frame in ImageSequence.Iterator(gif):
            delays.append(max(1, min(254, (frame.info.get("duration") or 100) // 2)))
            pixels = bytearray()
            rgb = frame.convert("RGB").tobytes()
            for r, g, b in zip(rgb[0::3], rgb[1::3], rgb[2::3]):
                value = encode_pixel_rgb565(r, g, b, profile=profile)
                pixels += value.to_bytes(2, "little")
            frames.append(bytes(pixels))
    if not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError(f"GIF has {len(frames)} frames; the limit is {MAX_FRAMES}")
    table = bytes([len(frames), *delays]).ljust(256, b"\xff")
    stream = table + b"".join(frames)
    return stream + b"\xff" * (-len(stream) % BLOCK), len(frames)


def send_command(handle, payload):
    """Send one 64-byte command and return the reply. Only the two upload commands are allowed."""
    if payload[:2] not in (b"\x04\x18", b"\x04\x72"):
        raise ValueError("refusing to send a command that is not part of a screen upload")
    if not hid.HidD_SetFeature(handle, b"\x00" + payload.ljust(64, b"\x00"), 65):
        raise OSError(f"the keyboard refused a command (Windows error {ctypes.get_last_error()})")
    time.sleep(0.036)
    reply = ctypes.create_string_buffer(65)
    if not hid.HidD_GetFeature(handle, reply, 65):
        raise OSError(f"no reply from the keyboard (Windows error {ctypes.get_last_error()})")
    time.sleep(0.036)
    return reply.raw[1:9].hex(" ")


def upload(stream, command_path, data_path):
    blocks = len(stream) // BLOCK
    command = open_device(command_path, 0xC0000000)
    try:
        data = open_device(data_path, 0xC0000000)
        try:
            print("reply:", send_command(command, b"\x04\x18"))
            header = bytes([0x04, 0x72, 0x02, 0, 0, 0, 0, 0, blocks & 0xFF, blocks >> 8])
            print("reply:", send_command(command, header))
            for i in range(blocks):
                report = b"\x00" + stream[i * BLOCK:(i + 1) * BLOCK]
                written = w.DWORD()
                if not k32.WriteFile(data, report, len(report), ctypes.byref(written), None) \
                        or written.value != len(report):
                    raise OSError(f"stopped at block {i + 1} of {blocks} "
                                  f"(Windows error {ctypes.get_last_error()}). Not retrying.")
                time.sleep(0.14)  # sending faster is reported to stall the keyboard
            time.sleep(1.5)  # let it finish before closing
        finally:
            k32.CloseHandle(data)
    finally:
        k32.CloseHandle(command)


def driver_is_running():
    listing = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {DRIVER_EXE}"],
                             capture_output=True, text=True, errors="replace").stdout
    return DRIVER_EXE.lower() in listing.lower()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("gif", type=Path)
    parser.add_argument("--send", action="store_true", help="actually write to the keyboard")
    parser.add_argument(
        "--profile",
        choices=("raw", "ak980"),
        default="raw",
        help="RGB565 color profile: 'raw' (direct) or 'ak980' (non-linear red richness preserving darks)",
    )
    args = parser.parse_args()

    stream, frame_count = build_stream(args.gif, profile=args.profile)
    blocks = len(stream) // BLOCK
    command_path, data_path = find_interfaces()
    print(f"{args.gif.name}: {frame_count} frames, {blocks} blocks, profile={args.profile}, about {blocks * 0.14 + 2:.0f} s")
    print("keyboard found on the cable; both interfaces match")
    if driver_is_running():
        sys.exit("Close the official keyboard driver first.")
    if not args.send:
        print("rehearsal only: nothing was sent")
        return

    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} started {args.gif.name} {blocks} blocks\n")
        log.flush()
        started = time.monotonic()
        upload(stream, command_path, data_path)
        took = time.monotonic() - started
        log.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} finished in {took:.1f} s\n")
    print(f"all {blocks} blocks sent in {took:.1f} s. Check the screen: this does not prove it displayed.")


if __name__ == "__main__":
    main()

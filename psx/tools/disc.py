"""Access the two-track SLPS-01579 pressing and rebuild changed Mode 2 Form 1 sectors."""
import hashlib
import re
import struct
from pathlib import Path

PSX = Path(__file__).resolve().parents[1]
BUILD = PSX / "build"
EXE = "SLPS_015.79"
DATA_HASH = "53138ce069e18d86e93a10449c3cf6b237636fde"
AUDIO_HASH = "7c8508996d34d2a39fd75a8fab58e2c9b766b09b"
SECTOR = 2352
BLOCK = 2048


def load_disc(cue=None):
    if cue is None:
        candidates = [p for p in PSX.glob("*/*.cue") if BUILD not in p.parents]
        if len(candidates) != 1:
            raise ValueError("Specify the original two-track .cue with --cue")
        cue = candidates[0]
    cue = Path(cue).resolve()
    files = re.findall(r'^FILE\s+"([^"]+)"\s+BINARY\s*$', cue.read_text(encoding="utf-8-sig"), re.M | re.I)
    if len(files) != 2:
        raise ValueError("Expected a split BIN/CUE with two tracks")
    track, audio = (cue.parent / name for name in files)
    data = track.read_bytes()
    if hashlib.sha1(data).hexdigest() != DATA_HASH or hashlib.sha1(audio.read_bytes()).hexdigest() != AUDIO_HASH:
        raise ValueError("The tracks do not match the SLPS-01579 source")
    return data, audio


def payload(data, lba, size):
    if (lba + (size + BLOCK - 1) // BLOCK) * SECTOR > len(data):
        raise ValueError("Extent outside track 1")
    return b"".join(data[i*SECTOR+24:i*SECTOR+24+BLOCK]
                    for i in range(lba, lba + (size + BLOCK - 1) // BLOCK))[:size]


def inventory(data):
    pvd = payload(data, 16, BLOCK)
    if pvd[:7] != b"\x01CD001\x01":
        raise ValueError("Missing ISO 9660 descriptor")
    files = {}

    def walk(record, prefix):
        block = struct.unpack_from("<I", record, 2)[0]
        size = struct.unpack_from("<I", record, 10)[0]
        directory = payload(data, block, size)
        i = 0
        while i < len(directory):
            length = directory[i]
            if not length:
                i = (i // BLOCK + 1) * BLOCK
                continue
            rec = directory[i:i+length]
            i += length
            name = rec[33:33+rec[32]]
            if name in (b"\x00", b"\x01"):
                continue
            path = prefix + name.decode("ascii").split(";")[0]
            if rec[25] & 2:
                walk(rec, path + "/")
            else:
                files[path] = (struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0])

    walk(pvd[156:190], "")
    return files


def ecc_tables():
    forward, backward, crc = [], [0]*256, []
    for i in range(256):
        j = (i << 1) ^ (0x11d if i & 0x80 else 0)
        forward.append(j)
        backward[i ^ j] = i
        edc = i
        for _ in range(8):
            edc = (edc >> 1) ^ (0xd8018001 if edc & 1 else 0)
        crc.append(edc)
    return forward, backward, crc


FORWARD, BACKWARD, CRC = ecc_tables()


def parity(source, major_count, minor_count, major_mult, minor_inc):
    result = bytearray(major_count * 2)
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            value = source[index]
            index = (index + minor_inc) % size
            a = FORWARD[a ^ value]
            b ^= value
        a = BACKWARD[FORWARD[a] ^ b]
        result[major] = a
        result[major + major_count] = a ^ b
    return result


def set_checksums(sector):
    if sector[15] != 2 or sector[16:20] != sector[20:24]:
        raise ValueError("Expected a Mode 2 sector with both XA subheaders")
    end = 2348 if sector[18] & 0x20 else 2072
    edc = 0
    for value in sector[16:end]:
        edc = (edc >> 8) ^ CRC[(edc ^ value) & 255]
    struct.pack_into("<I", sector, end, edc)
    if end == 2348:
        return
    sector[2076:2248] = parity(bytes(4) + sector[16:2076], 86, 24, 2, 86)
    sector[2248:] = parity(bytes(4) + sector[16:2248], 52, 43, 86, 88)


def replace_file(data, lba, old, new):
    if len(old) != len(new):
        raise ValueError("Executable size changed")
    result = bytearray(data)
    changed = []
    for offset in range(0, len(old), BLOCK):
        block = new[offset:offset+BLOCK]
        if block == old[offset:offset+BLOCK]:
            continue
        number = lba + offset // BLOCK
        start = number * SECTOR
        sector = bytearray(data[start:start+SECTOR])
        set_checksums(sector)
        if sector != data[start:start+SECTOR]:
            raise ValueError(f"Original sector {number} failed EDC/ECC round trip")
        sector[24:24+len(block)] = block
        set_checksums(sector)
        result[start:start+SECTOR] = sector
        changed.append(number)
    return result, changed

"""Self-contained u-blox UBX (B5-62) binary protocol scanner + NAV-PVT decoder.

Deliberately zero-dependency (stdlib `struct` + numpy only): a u-blox log is a
stream of framed messages, and pulling the position/velocity solutions out of one
is a ~1-page parse, not worth a third-party dependency (`pyubx2`) for what the book
needs. The tight-coupling chapter (later) reuses `iter_ubx_frames` / `count_messages`
to reach the raw carrier/pseudorange observables in RXM-RAWX; here we decode only
the loosely-coupled EKF measurement, NAV-PVT.

UBX frame layout (u-blox 8 / M8 receiver protocol):

    B5 62 | class(1) id(1) | length(2, little-endian) | payload(length) | ck_a ck_b

The two checksum bytes are an 8-bit Fletcher sum over class+id+length+payload, so a
frame can be validated without knowing its type. We validate every frame and skip
anything that does not check out (a truncated tail, or a 0xB5 that is really payload
data), which makes the scanner robust to the arbitrary byte alignment of a raw log.
"""
from collections import Counter
import struct

import numpy as np

# Known (class, id) -> short name, for message enumeration. Not exhaustive; unknown
# frames are still counted, keyed by their raw hex, so nothing is silently dropped.
UBX_MSG_NAMES = {
    (0x01, 0x07): "NAV-PVT",
    (0x01, 0x04): "NAV-DOP",
    (0x01, 0x35): "NAV-SAT",
    (0x01, 0x43): "NAV-SIG",
    (0x01, 0x21): "NAV-TIMEUTC",
    (0x01, 0x02): "NAV-POSLLH",
    (0x01, 0x12): "NAV-VELNED",
    (0x01, 0x03): "NAV-STATUS",
    (0x02, 0x15): "RXM-RAWX",
    (0x02, 0x13): "RXM-SFRBX",
    (0x0A, 0x04): "MON-VER",
    (0x0A, 0x36): "MON-COMMS",
}

# NAV-PVT (class 0x01, id 0x07): 92-byte payload on u-blox 8 / M8. Field order per
# the receiver protocol spec; `struct` format string decodes the whole record at once.
NAV_PVT_CLASS_ID = (0x01, 0x07)
NAV_PVT_LEN = 92
_NAV_PVT_FMT = "<IHBBBBBBIiBBBBiiiiIIiiiiiIIH"  # up to pDOP (offset 0..78)
# fixType codes (u-blox): 0 no-fix, 1 dead-reckoning only, 2 2D, 3 3D, 4 GNSS+DR, 5 time-only.


def iter_ubx_frames(data):
    """Yield (cls, msg_id, payload_bytes) for every checksum-valid UBX frame in a
    raw byte string, in file order. Frames that fail the Fletcher checksum (or run
    past the end of the buffer) are skipped, so this tolerates a log's raw alignment.
    """
    n = len(data)
    i = 0
    while i < n - 7:
        if data[i] != 0xB5 or data[i + 1] != 0x62:
            i += 1
            continue
        length = data[i + 4] | (data[i + 5] << 8)
        end = i + 6 + length + 2
        if end > n:
            i += 1
            continue
        ck_a = ck_b = 0
        for b in data[i + 2:i + 6 + length]:
            ck_a = (ck_a + b) & 0xFF
            ck_b = (ck_b + ck_a) & 0xFF
        if ck_a == data[i + 6 + length] and ck_b == data[i + 7 + length]:
            yield data[i + 2], data[i + 3], data[i + 6:i + 6 + length]
            i = end
        else:
            i += 1


def count_messages(data):
    """Enumerate the message mix of a UBX log: {name: count}, where `name` is the
    short UBX name when known, else 'cls=0xNN id=0xNN'. Used to expose what a log
    carries (e.g. RXM-RAWX for the later tight-coupling chapter) without decoding it.
    """
    counts = Counter()
    for cls, mid, _ in iter_ubx_frames(data):
        counts[UBX_MSG_NAMES.get((cls, mid), f"cls=0x{cls:02x} id=0x{mid:02x}")] += 1
    return dict(counts)


def parse_nav_pvt(data):
    """Decode every NAV-PVT fix in a UBX byte string into a dict of numpy arrays,
    converted to SI / physical units:

      t_gps_s     (N,)  receiver GPS time of week, seconds (iTOW + nano fraction)
      lat_deg     (N,)  WGS84 latitude, degrees
      lon_deg     (N,)  WGS84 longitude, degrees
      height_m    (N,)  height above the WGS84 ellipsoid, metres
      height_msl_m(N,)  height above mean sea level (geoid), metres
      vel_ned_ms  (N,3) velocity in local NED, m/s  (velN, velE, velD)
      gspeed_ms   (N,)  2-D ground speed, m/s
      hacc_m      (N,)  horizontal position accuracy estimate (1-sigma), metres
      vacc_m      (N,)  vertical position accuracy estimate (1-sigma), metres
      sacc_ms     (N,)  speed accuracy estimate (1-sigma), m/s
      head_mot_deg(N,)  heading of motion, degrees
      head_acc_deg(N,)  heading accuracy estimate, degrees
      fix_type    (N,)  u-blox fix code (0 no-fix, 2 2D, 3 3D, ...)
      num_sv      (N,)  number of satellites used in the solution
      pdop        (N,)  position dilution of precision
      utc0        tuple (year, month, day, hour, min, sec) of the first fix

    The accuracy estimates (hAcc/vAcc/sAcc) are exactly the per-fix measurement
    noise a loosely-coupled EKF wires into its R; fix_type/num_sv/pdop drive the
    outlier gate. No-fix epochs (fix_type 0) are kept, not dropped, so the caller
    sees the real gaps.
    """
    recs = [pl for cls, mid, pl in iter_ubx_frames(data)
            if (cls, mid) == NAV_PVT_CLASS_ID and len(pl) == NAV_PVT_LEN]
    n = len(recs)
    out = {
        "t_gps_s": np.empty(n), "lat_deg": np.empty(n), "lon_deg": np.empty(n),
        "height_m": np.empty(n), "height_msl_m": np.empty(n),
        "vel_ned_ms": np.empty((n, 3)), "gspeed_ms": np.empty(n),
        "hacc_m": np.empty(n), "vacc_m": np.empty(n), "sacc_ms": np.empty(n),
        "head_mot_deg": np.empty(n), "head_acc_deg": np.empty(n),
        "fix_type": np.empty(n, dtype=int), "num_sv": np.empty(n, dtype=int),
        "pdop": np.empty(n),
    }
    utc0 = None
    for k, pl in enumerate(recs):
        (iTOW, year, month, day, hour, minute, sec, _valid, _tAcc, nano, fixType,
         _flags, _flags2, numSV, lon, lat, height, hMSL, hAcc, vAcc,
         velN, velE, velD, gSpeed, headMot, sAcc, headAcc, pDOP) = struct.unpack_from(
            _NAV_PVT_FMT, pl, 0)
        out["t_gps_s"][k] = iTOW * 1e-3 + nano * 1e-9
        out["lat_deg"][k] = lat * 1e-7
        out["lon_deg"][k] = lon * 1e-7
        out["height_m"][k] = height * 1e-3
        out["height_msl_m"][k] = hMSL * 1e-3
        out["vel_ned_ms"][k] = (velN * 1e-3, velE * 1e-3, velD * 1e-3)
        out["gspeed_ms"][k] = gSpeed * 1e-3
        out["hacc_m"][k] = hAcc * 1e-3
        out["vacc_m"][k] = vAcc * 1e-3
        out["sacc_ms"][k] = sAcc * 1e-3
        out["head_mot_deg"][k] = headMot * 1e-5
        out["head_acc_deg"][k] = headAcc * 1e-5
        out["fix_type"][k] = fixType
        out["num_sv"][k] = numSV
        out["pdop"][k] = pDOP * 1e-2
        if k == 0:
            utc0 = (year, month, day, hour, minute, sec)
    out["utc0"] = utc0
    return out

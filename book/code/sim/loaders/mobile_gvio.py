"""Mobile-GVIO -- a multi-sensor GNSS-Visual-Inertial dataset for complex
urban environments (SZU Rob-IPNP Lab, 2026). Zenodo record 20525157,
DOI 10.5281/zenodo.20525157. **CC-BY-4.0**, verified from the Zenodo API's
own structured license field (`metadata.license.id == "cc-by-4.0"`), not
README prose. Cite as `mobilegvio2026` (book/refs.bib).

The book's real GNSS-dropout anchor (Ch7 `sec:mm-case-study` / the
fallback ladder): the three indoor-outdoor sequences walk from open sky
into a building and back out, so the GNSS stream really dies and really
recovers while LiDAR-inertial ground truth continues throughout.
EVALUATION ONLY (MAESTRO RULING CH7-R4.3) -- never a training source.

Sensors, per the record's own description:
  Honor smartphone   1280x720 mono camera @30 Hz + **IMU @100 Hz** (/imu0)
  iPhone 11 Pro Max  WGS-84 **GNSS @1 Hz** (/gnss0), carried alongside
  handheld LiDAR-IMU rig  ground truth via Fast-LIO2, TUM RGB-D text format

Each sequence's Zenodo zip holds exactly two members: a small
`ground_truth.txt` (a few hundred kB) and one ROS bag of 5.8-13.8 GB whose
bulk is raw camera imagery we never use.

**Why this loader streams.** Downloading + extracting a 9 GB zip to hold a
14 GB bag to read 3 MB of inertial data is absurd (and did not fit on the
machine this was first run on). So `fetch_mobile_gvio_streams` streams the
zip over HTTP, inflates it on the fly, parses the ROS bag records as they
arrive, keeps only `/imu0` and `/gnss0`, and writes a small derived `.npz`
(a few MB) into a local cache. Nothing large is ever written to disk, and
nothing raw is ever committed to the repo -- only the small derived arrays
a figure needs land under `book/figures/data/`.

**Clock behaviour (measured on Indoor-2, the sequence whose bag was read
with an independent reader).** Within one sequence the truth clock and the
bag clock are minutes apart, not weeks: Indoor-2's truth starts 292 s after
its IMU, and the residual is recovered to about +-0.05 s by cross-correlating
|omega| (see `estimate_truth_time_offset`, which locked at -282.99 s with
correlation 0.75 and a sharp peak). The raw windows still do not OVERLAP, so
naive interpolation silently returns garbage, which is why alignment runs by
default. An apparent multi-DAY offset means a crossed pair, not skew: the
seven sequences come from four separate sessions spanning 2026-03-30 to
2026-05-16, so one sequence's truth sits up to 28 days from another's bag
(`SEQUENCE_TRUTH_T0` + `_check_truth_epoch` guard this).

Frames and units (verified by loading, see `_selftest`): `/imu0` is
`sensor_msgs/Imu` in SI already (linear_acceleration m/s^2, angular_velocity
rad/s) in the phone's own body frame; `/gnss0` is `sensor_msgs/NavSatFix`
(deg, deg, m above the WGS-84 ellipsoid as reported by the phone) with the
covariance the phone reports. Ground truth is TUM format
`timestamp tx ty tz qx qy qz qw` in the Fast-LIO2 map frame (metres),
i.e. its own local frame, NOT ECEF/NED -- align before comparing.
"""
import json
import os
import struct
import urllib.request
import zlib
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple, Union

import numpy as np

from ..schema import IMUSample, DatasetNotFoundError

ZENODO_RECORD_ID = "20525157"
ZENODO_DOI = "10.5281/zenodo.20525157"
LICENSE = "CC-BY-4.0"
CITE_KEY = "mobilegvio2026"

# name -> (zip member basename, published path length m, published duration s, kind)
# Path/duration are the record description's own published figures; the loader
# reports what it MEASURES separately (never trust the description for numbers
# we can compute).
SEQUENCES: Dict[str, Tuple[str, float, float, str]] = {
    "IO-1":      ("IO-1.zip",      1005.0, 836.0, "indoor-outdoor"),
    "IO-2":      ("IO-2.zip",       616.0, 571.0, "indoor-outdoor"),
    "IO-3":      ("IO-3.zip",       720.0, 570.0, "indoor-outdoor"),
    "Outdoor-1": ("Outdoor-1.zip",  501.0, 394.0, "outdoor"),
    "Outdoor-2": ("Outdoor-2.zip",  889.0, 680.0, "outdoor"),
    "Indoor-1":  ("Indoor-1.zip",   137.0, 149.0, "indoor"),
    "Indoor-2":  ("Indoor-2.zip",    91.0,  91.0, "indoor"),
}

IMU_TOPIC = "/imu0"
GNSS_TOPIC = "/gnss0"

# Recording day per sequence, read from the truth files' own Unix stamps. The
# seven sequences span FOUR separate sessions (2026-03-30, 04-27, 04-28,
# 05-16), so a truth file from one sequence sits up to 28 DAYS away from
# another sequence's bag. Comparing across sequences is what makes a clock
# offset look like weeks; WITHIN a sequence the two clocks agree to a few
# minutes (Indoor-2 measured: 292 s). `_check_truth_epoch` guards this.
SEQUENCE_TRUTH_T0: Dict[str, float] = {
    "IO-1": 1774855145.0,       # 2026-03-30
    "IO-2": 1777353703.0,       # 2026-04-28
    "IO-3": 1778905604.0,       # 2026-05-16
    "Indoor-1": 1777274146.0,   # 2026-04-27
    "Indoor-2": 1777276757.7,   # 2026-04-27
    "Outdoor-1": 1778901900.0,  # 2026-05-16
    "Outdoor-2": 1778903947.0,  # 2026-05-16
}
# Largest sane |truth_t0 - imu_t0| within one sequence. Indoor-2 measures
# 292 s; anything beyond an hour means two different sequences got crossed.
MAX_SANE_CLOCK_GAP_S = 3600.0

# A PUBLISHED PACKAGING DEFECT, measured not assumed. The bag inside `IO-3.zip`
# does not belong with the `ground_truth.txt` inside `IO-3.zip`: their clocks are
# 18.0 days apart, and cross-correlating angular-rate magnitude (the frame-free
# signature of one rigid rig) against every truth file in the record locks it to
# IO-2's truth instead --
#     IO-2  truth: offset -0.16 s, correlation 0.650, full 519 s overlap
#     IO-3  truth: offset -384 s,  correlation 0.122  (noise; every other
#                  sequence's truth scores 0.07-0.18 the same way)
# so the pairing below is what the data says. Only IO-3.zip's bag was pulled, so
# the claim is exactly this: IO-3's BAG belongs with IO-2's TRUTH. Whether
# IO-2.zip's own bag is the symmetric half is untested (that is another 9 GB).
# Left unpaired, a case study silently interpolates truth from a different day.
MEASURED_BAG_TRUTH_PAIRING = {"IO-3": "IO-2"}

FETCH_INSTRUCTIONS = """\
Mobile-GVIO derived streams not found in the local cache. Mobile-GVIO is
CC-BY-4.0 (Zenodo 10.5281/zenodo.20525157). The IMU + GNSS streams are
extracted by streaming the sequence zip (no large file is written to disk):

    from sim.loaders import fetch_mobile_gvio_streams
    fetch_mobile_gvio_streams("IO-3")        # ~9 GB of network, ~3 MB on disk

Cache dir defaults to ~/.cache/nvmt/mobile_gvio (override NVMT_GVIO_DIR).
The ground-truth trajectory alone is a cheap ranged read:

    from sim.loaders import fetch_mobile_gvio_ground_truth
    fetch_mobile_gvio_ground_truth("IO-3")   # a few hundred kB
"""


def mobile_gvio_cache_dir() -> Path:
    d = os.environ.get("NVMT_GVIO_DIR")
    p = Path(d) if d else Path.home() / ".cache" / "nvmt" / "mobile_gvio"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _zip_url(seq: str) -> str:
    if seq not in SEQUENCES:
        raise ValueError(f"Unknown Mobile-GVIO sequence '{seq}'. Known: {sorted(SEQUENCES)}")
    return (f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}"
            f"/files/{SEQUENCES[seq][0]}/content")


# --------------------------------------------------------------------------
# HTTP ranged / resumable byte stream
# --------------------------------------------------------------------------
class _RangeStream:
    """Sequential reader over a remote file using HTTP Range requests, with
    resume-on-error at byte granularity. Resuming mid-file is safe for a
    persistent zlib decompressor because the compressed byte stream itself
    is continuous -- we only ever re-open the socket, never rewind."""

    def __init__(self, url: str, start: int = 0, chunk: int = 1 << 22,
                 timeout_s: float = 120.0, max_retries: int = 12):
        self.url, self.pos, self.chunk = url, start, chunk
        self.timeout_s, self.max_retries = timeout_s, max_retries
        self._resp = None
        self.total = self.content_length()

    def content_length(self) -> int:
        req = urllib.request.Request(self.url, method="HEAD")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            n = r.headers.get("Content-Length")
        return int(n) if n else -1

    def _open(self):
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-"})
        self._resp = urllib.request.urlopen(req, timeout=self.timeout_s)

    def read(self, n: int) -> bytes:
        """Read up to n bytes; b"" at EOF. Retries transparently."""
        for attempt in range(self.max_retries):
            try:
                if self._resp is None:
                    self._open()
                b = self._resp.read(n)
                if b:
                    self.pos += len(b)
                return b
            except Exception:
                try:
                    if self._resp is not None:
                        self._resp.close()
                finally:
                    self._resp = None
                if attempt == self.max_retries - 1:
                    raise
        return b""

    def close(self):
        if self._resp is not None:
            self._resp.close()
            self._resp = None


def _read_exact(url: str, start: int, length: int, timeout_s: float = 60.0) -> bytes:
    req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{start + length - 1}"})
    with urllib.request.urlopen(req, timeout=timeout_s) as r:
        return r.read()


# --------------------------------------------------------------------------
# Minimal zip reader (central directory over HTTP; zip64 aware)
# --------------------------------------------------------------------------
def _zip_central_directory(url: str, total: int) -> Dict[str, dict]:
    """Return {member_name: {method, csize, usize, lfh_off}} by reading only
    the zip's tail. Handles zip64 (these archives exceed 4 GB)."""
    tail_len = min(1 << 16, total)
    tail = _read_exact(url, total - tail_len, tail_len)
    i = tail.rfind(b"PK\x05\x06")
    if i < 0:
        raise ValueError("no zip end-of-central-directory found")
    # EOCD: sig(4) disk(2) cdisk(2) nents_disk(2) nents_total(2) cdsize(4) cdoff(4)
    _, nents, cdsize, cdoff = struct.unpack("<HHII", tail[i + 8:i + 20])
    j = tail.rfind(b"PK\x06\x06")
    if j >= 0:                                   # zip64 end of central directory
        z = struct.unpack("<QQQQ", tail[j + 24:j + 56])
        nents, cdsize, cdoff = int(z[0]), int(z[2]), int(z[3])
    cd = _read_exact(url, cdoff, cdsize)
    out, k = {}, 0
    for _ in range(nents):
        if cd[k:k + 4] != b"PK\x01\x02":
            break
        (_, _, _, _, method, _, _, _, csize, usize,
         nlen, elen, clen, _, _, _, lfh_off) = struct.unpack("<IHHHHHHIIIHHHHHII", cd[k:k + 46])
        name = cd[k + 46:k + 46 + nlen].decode("utf-8", "replace")
        extra = cd[k + 46 + nlen:k + 46 + nlen + elen]
        e = 0
        while e + 4 <= len(extra):               # zip64 extended information
            hid, hsz = struct.unpack("<HH", extra[e:e + 4])
            if hid == 1:
                vals = struct.unpack("<" + "Q" * (hsz // 8), extra[e + 4:e + 4 + hsz])
                if len(vals) >= 1:
                    usize = int(vals[0])
                if len(vals) >= 2:
                    csize = int(vals[1])
                if len(vals) >= 3:
                    lfh_off = int(vals[2])
            e += 4 + hsz
        out[name] = {"method": method, "csize": csize, "usize": usize, "lfh_off": lfh_off}
        k += 46 + nlen + elen + clen
    return out


def _lfh_data_offset(url: str, lfh_off: int) -> int:
    """Byte offset of a member's compressed data, given its local header offset."""
    hdr = _read_exact(url, lfh_off, 30)
    if hdr[:4] != b"PK\x03\x04":
        raise ValueError("bad local file header")
    nlen, elen = struct.unpack("<HH", hdr[26:30])
    return lfh_off + 30 + nlen + elen


def _member_bytes(url: str, entry: dict) -> bytes:
    """Fully read a SMALL member (used for ground_truth.txt only)."""
    off = _lfh_data_offset(url, entry["lfh_off"])
    raw = _read_exact(url, off, entry["csize"])
    if entry["method"] == 8:
        return zlib.decompress(raw, -15)
    if entry["method"] == 0:
        return raw
    raise ValueError(f"unsupported zip compression method {entry['method']}")


def _member_stream(url: str, entry: dict, progress_bytes: int = 0) -> Iterable[bytes]:
    """Yield the DEcompressed bytes of a (large) zip member, streaming."""
    off = _lfh_data_offset(url, entry["lfh_off"])
    src = _RangeStream(url, start=off)
    dec = zlib.decompressobj(-15) if entry["method"] == 8 else None
    remaining = entry["csize"]
    done = 0
    next_report = progress_bytes
    try:
        while remaining > 0:
            b = src.read(min(src.chunk, remaining))
            if not b:
                break
            remaining -= len(b)
            done += len(b)
            out = dec.decompress(b) if dec is not None else b
            if out:
                yield out
            if progress_bytes and done >= next_report:
                pct = 100.0 * done / entry["csize"]
                print(f"  ... {done / 1e9:.2f} / {entry['csize'] / 1e9:.2f} GB ({pct:.1f}%)",
                      flush=True)
                next_report += progress_bytes
        if dec is not None:
            tailb = dec.flush()
            if tailb:
                yield tailb
    finally:
        src.close()


class _BufferedStream:
    """read(n)/skip(n) over an iterator of byte blocks, without holding the
    whole stream in memory."""

    def __init__(self, blocks: Iterable[bytes]):
        self._it = iter(blocks)
        self._buf = bytearray()
        self.consumed = 0

    def _fill(self, n: int) -> bool:
        while len(self._buf) < n:
            try:
                self._buf += next(self._it)
            except StopIteration:
                return False
        return True

    def read(self, n: int) -> bytes:
        if not self._fill(n):
            out = bytes(self._buf)
            self._buf = bytearray()
            self.consumed += len(out)
            return out
        out = bytes(self._buf[:n])
        del self._buf[:n]
        self.consumed += n
        return out

    def skip(self, n: int) -> None:
        while n > 0:
            take = min(n, max(len(self._buf), 1 << 20))
            b = self.read(take)
            if not b:
                return
            n -= len(b)


# --------------------------------------------------------------------------
# Minimal ROS bag v2.0 reader (sequential; index at the end is ignored)
# --------------------------------------------------------------------------
def _bag_header_fields(b: bytes) -> Dict[bytes, bytes]:
    fields, i = {}, 0
    while i + 4 <= len(b):
        (flen,) = struct.unpack("<I", b[i:i + 4])
        i += 4
        f = b[i:i + flen]
        i += flen
        k, _, v = f.partition(b"=")
        fields[k] = v
    return fields


def _decompress_chunk(comp: bytes, data: bytes, usize: int) -> bytes:
    if comp == b"none":
        return data
    if comp == b"bz2":
        import bz2
        return bz2.decompress(data)
    if comp == b"lz4":
        try:
            import lz4.frame
        except ImportError as e:                 # pragma: no cover - env dependent
            raise RuntimeError("bag chunk is lz4-compressed; pip install lz4") from e
        return lz4.frame.decompress(data)
    raise ValueError(f"unknown bag chunk compression {comp!r}")


def _parse_imu(data: bytes) -> Tuple[float, np.ndarray, np.ndarray]:
    """sensor_msgs/Imu -> (stamp_s, gyro rad/s (3,), accel m/s^2 (3,))."""
    seq, sec, nsec, flen = struct.unpack("<IIII", data[:16])
    i = 16 + flen
    # orientation (4) + orientation_covariance (9)
    i += 8 * (4 + 9)
    gyro = np.frombuffer(data, dtype="<f8", count=3, offset=i)
    i += 8 * (3 + 9)
    accel = np.frombuffer(data, dtype="<f8", count=3, offset=i)
    return sec + nsec * 1e-9, np.array(gyro), np.array(accel)


def _parse_navsatfix(data: bytes) -> Tuple[float, int, int, float, float, float, np.ndarray, int]:
    """sensor_msgs/NavSatFix -> (stamp_s, status, service, lat, lon, alt, cov(9), cov_type)."""
    seq, sec, nsec, flen = struct.unpack("<IIII", data[:16])
    i = 16 + flen
    (status,) = struct.unpack("<b", data[i:i + 1]); i += 1
    (service,) = struct.unpack("<H", data[i:i + 2]); i += 2
    lat, lon, alt = struct.unpack("<ddd", data[i:i + 24]); i += 24
    cov = np.array(np.frombuffer(data, dtype="<f8", count=9, offset=i)); i += 72
    (cov_type,) = struct.unpack("<b", data[i:i + 1])
    return sec + nsec * 1e-9, status, service, lat, lon, alt, cov, cov_type


def _iter_bag_messages(bs: _BufferedStream, topics: Tuple[str, ...]):
    """Yield (topic, msgtype, bag_time_s, payload) for the wanted topics,
    reading a ROS bag v2.0 sequentially. Records outside chunks (index,
    chunk-info) are skipped; connection records are read wherever they appear."""
    ver = bs.read(13)
    if not ver.startswith(b"#ROSBAG V2.0"):
        raise ValueError(f"not a ROS bag v2.0 stream: {ver!r}")
    conns: Dict[int, Tuple[str, str]] = {}
    wanted = set(topics)
    while True:
        hl = bs.read(4)
        if len(hl) < 4:
            return
        (hlen,) = struct.unpack("<I", hl)
        header = bs.read(hlen)
        dl = bs.read(4)
        if len(dl) < 4:
            return
        (dlen,) = struct.unpack("<I", dl)
        f = _bag_header_fields(header)
        op = f.get(b"op", b"\x00")[0]
        if op == 0x07:                                       # connection
            conn = struct.unpack("<I", f[b"conn"])[0]
            topic = f[b"topic"].decode()
            cf = _bag_header_fields(bs.read(dlen))
            conns[conn] = (topic, cf.get(b"type", b"").decode())
        elif op == 0x05:                                     # chunk
            comp = f.get(b"compression", b"none")
            usize = struct.unpack("<I", f[b"size"])[0] if b"size" in f else 0
            raw = _decompress_chunk(comp, bs.read(dlen), usize)
            i = 0
            while i + 8 <= len(raw):
                (ihlen,) = struct.unpack("<I", raw[i:i + 4]); i += 4
                ih = raw[i:i + ihlen]; i += ihlen
                (idlen,) = struct.unpack("<I", raw[i:i + 4]); i += 4
                idata_start = i
                i += idlen
                inf = _bag_header_fields(ih)
                iop = inf.get(b"op", b"\x00")[0]
                if iop == 0x07:
                    conn = struct.unpack("<I", inf[b"conn"])[0]
                    cf = _bag_header_fields(raw[idata_start:idata_start + idlen])
                    conns[conn] = (inf[b"topic"].decode(), cf.get(b"type", b"").decode())
                elif iop == 0x02:
                    conn = struct.unpack("<I", inf[b"conn"])[0]
                    topic, mtype = conns.get(conn, ("", ""))
                    if topic in wanted:
                        tsec, tnsec = struct.unpack("<II", inf[b"time"])
                        yield (topic, mtype, tsec + tnsec * 1e-9,
                               raw[idata_start:idata_start + idlen])
        else:                                                # bag header, index, chunk info
            bs.skip(dlen)


# --------------------------------------------------------------------------
# Public fetchers
# --------------------------------------------------------------------------
def fetch_mobile_gvio_ground_truth(seq: str, cache_dir: Optional[Union[str, Path]] = None,
                                    force: bool = False) -> Path:
    """Ranged-extract just the small `ground_truth.txt` member (a few hundred
    kB) out of the multi-GB sequence zip. Cheap enough to run for every
    sequence. Returns the local path."""
    cdir = Path(cache_dir) if cache_dir else mobile_gvio_cache_dir()
    out = cdir / f"{seq}_ground_truth.txt"
    if out.exists() and out.stat().st_size > 0 and not force:
        return out
    url = _zip_url(seq)
    total = _RangeStream(url).total
    cdirect = _zip_central_directory(url, total)
    name = next((k for k in cdirect if k.endswith("ground_truth.txt")), None)
    if name is None:
        raise DatasetNotFoundError(out, FETCH_INSTRUCTIONS)
    out.write_bytes(_member_bytes(url, cdirect[name]))
    return out


def fetch_mobile_gvio_streams(seq: str, cache_dir: Optional[Union[str, Path]] = None,
                              force: bool = False, progress_gb: float = 0.5) -> Path:
    """Stream the sequence zip and extract ONLY `/imu0` + `/gnss0` into a
    small local `.npz` (a few MB). Downloads 1-14 GB of network but writes
    nothing large to disk. Also fetches the ground-truth text.

    Returns the path to `<cache>/<seq>_streams.npz` with keys:
      imu_t_s, imu_accel_ms2, imu_gyro_rads, imu_stamp_s,
      gnss_t_s, gnss_stamp_s, gnss_lat_deg, gnss_lon_deg, gnss_alt_m,
      gnss_status, gnss_service, gnss_cov (N,9), gnss_cov_type,
      t0_bag_s, n_imu, n_gnss, imu_msgtype, gnss_msgtype, bag_member
    Timestamps: `*_t_s` are bag record times relative to the first IMU
    record; `*_stamp_s` are the raw message-header stamps (absolute).
    """
    cdir = Path(cache_dir) if cache_dir else mobile_gvio_cache_dir()
    out = cdir / f"{seq}_streams.npz"
    if out.exists() and out.stat().st_size > 0 and not force:
        return out
    url = _zip_url(seq)
    total = _RangeStream(url).total
    cdirect = _zip_central_directory(url, total)
    bag_name = next((k for k in cdirect if k.endswith(".bag")), None)
    if bag_name is None:
        raise DatasetNotFoundError(out, FETCH_INSTRUCTIONS)
    entry = cdirect[bag_name]
    print(f"Mobile-GVIO {seq}: streaming {bag_name} "
          f"({entry['csize'] / 1e9:.2f} GB compressed -> {entry['usize'] / 1e9:.2f} GB bag); "
          f"keeping {IMU_TOPIC} + {GNSS_TOPIC} only", flush=True)
    blocks = _member_stream(url, entry, progress_bytes=int(progress_gb * 1e9))
    out = _collect_streams(_BufferedStream(blocks), seq, cdir, bag_name)
    try:
        fetch_mobile_gvio_ground_truth(seq, cache_dir=cdir)
    except Exception as e:                      # truth is a separate concern
        print(f"  (ground_truth.txt fetch failed: {e})")
    return out


def _collect_streams(bs: "_BufferedStream", seq: str, cdir: Path, bag_name: str) -> Path:
    """Drain a bag byte stream, keeping only /imu0 + /gnss0, and write the
    small derived npz. Shared by the streaming and local-file paths."""
    out = cdir / f"{seq}_streams.npz"
    imu_t, imu_st, imu_a, imu_g = [], [], [], []
    gt, gst, glat, glon, galt, gstat, gsvc, gcov, gct = [], [], [], [], [], [], [], [], []
    types = {}
    for topic, mtype, tbag, payload in _iter_bag_messages(bs, (IMU_TOPIC, GNSS_TOPIC)):
        types[topic] = mtype
        if topic == IMU_TOPIC:
            st, gyro, accel = _parse_imu(payload)
            imu_t.append(tbag); imu_st.append(st); imu_g.append(gyro); imu_a.append(accel)
        else:
            st, status, service, lat, lon, alt, cov, ctype = _parse_navsatfix(payload)
            gt.append(tbag); gst.append(st); glat.append(lat); glon.append(lon)
            galt.append(alt); gstat.append(status); gsvc.append(service)
            gcov.append(cov); gct.append(ctype)

    if not imu_t:
        raise ValueError(f"no {IMU_TOPIC} messages found in {bag_name}")
    imu_t = np.asarray(imu_t, float)
    t0 = float(imu_t[0])
    arrays = {
        "imu_t_s": imu_t - t0,
        "imu_stamp_s": np.asarray(imu_st, float),
        "imu_accel_ms2": np.asarray(imu_a, float),
        "imu_gyro_rads": np.asarray(imu_g, float),
        "gnss_t_s": np.asarray(gt, float) - t0,
        "gnss_stamp_s": np.asarray(gst, float),
        "gnss_lat_deg": np.asarray(glat, float),
        "gnss_lon_deg": np.asarray(glon, float),
        "gnss_alt_m": np.asarray(galt, float),
        "gnss_status": np.asarray(gstat, np.int64),
        "gnss_service": np.asarray(gsvc, np.int64),
        "gnss_cov": (np.asarray(gcov, float) if gcov else np.zeros((0, 9))),
        "gnss_cov_type": np.asarray(gct, np.int64),
        "t0_bag_s": np.float64(t0),
        "n_imu": np.int64(len(imu_t)),
        "n_gnss": np.int64(len(gt)),
        "imu_msgtype": types.get(IMU_TOPIC, ""),
        "gnss_msgtype": types.get(GNSS_TOPIC, ""),
        "bag_member": bag_name,
        "sequence": seq,
        "license": LICENSE,
        "cite_key": CITE_KEY,
    }
    tmp = out.with_suffix(".part.npz")          # np.savez appends .npz itself
    np.savez(tmp, **arrays)
    tmp.replace(out)
    print(f"Mobile-GVIO {seq}: {len(imu_t)} IMU + {len(gt)} GNSS messages -> {out} "
          f"({out.stat().st_size / 1e6:.1f} MB)", flush=True)
    return out


def extract_streams_from_bag_file(bag_path: Union[str, Path], seq: str,
                                  cache_dir: Optional[Union[str, Path]] = None) -> Path:
    """Same extraction as `fetch_mobile_gvio_streams`, but from a ROS bag
    already on local disk (someone unzipped it). Useful offline and for
    testing the bag parser without the network."""
    p = Path(bag_path)
    if not p.exists():
        raise DatasetNotFoundError(p, FETCH_INSTRUCTIONS)
    cdir = Path(cache_dir) if cache_dir else mobile_gvio_cache_dir()

    def blocks():
        with open(p, "rb") as fh:
            while True:
                b = fh.read(1 << 22)
                if not b:
                    return
                yield b

    return _collect_streams(_BufferedStream(blocks()), seq, cdir, str(p))


def load_mobile_gvio_ground_truth(path: Union[str, Path]) -> dict:
    """Parse a TUM RGB-D format trajectory: `timestamp tx ty tz qx qy qz qw`.
    Returns t_s (absolute sensor stamps), pos_m (N,3), quat_xyzw (N,4)."""
    a = np.genfromtxt(str(path), comments="#")
    a = np.atleast_2d(a)
    return {"t_s": a[:, 0], "pos_m": a[:, 1:4], "quat_xyzw": a[:, 4:8],
            "frame": "Fast-LIO2 map frame (local, metres) -- NOT ECEF/NED"}


def _check_truth_epoch(seq: str, imu_t0: float, truth_t0: float) -> Optional[str]:
    """Guard against pairing one sequence's truth with another's bag.

    That mistake is easy to make (only some sequences are cached at any time)
    and it presents as an absurd clock offset: the sessions are up to 28 days
    apart, so a cross-sequence pair looks like weeks of skew while a correct
    pair is minutes. Returns a warning string, or None when the pair is sane.
    """
    gap = abs(truth_t0 - imu_t0)
    if gap <= MAX_SANE_CLOCK_GAP_S:
        return None
    culprit = min(SEQUENCE_TRUTH_T0,
                  key=lambda k: abs(SEQUENCE_TRUTH_T0[k] - truth_t0))
    return (f"Mobile-GVIO {seq}: truth t0 and IMU t0 are {gap:.0f} s "
            f"({gap / 86400:.1f} days) apart, far beyond the few minutes seen "
            f"within a sequence. The truth file looks like sequence "
            f"'{culprit}'. Sequences were recorded on four different days, so "
            f"this is almost certainly a CROSSED PAIR, not real clock skew. "
            f"Alignment was NOT applied.")


def truth_angular_speed(t_s: np.ndarray, quat_xyzw: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Angular speed |omega| (rad/s) from a truth quaternion series, on the
    midpoints of `t_s`. Magnitude only, which is what makes it comparable to a
    gyro on a DIFFERENT body frame of the same rigid rig."""
    q = np.asarray(quat_xyzw, float)
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    dot = np.abs(np.sum(q[1:] * q[:-1], axis=1)).clip(-1.0, 1.0)
    dt = np.diff(np.asarray(t_s, float))
    w = 2.0 * np.arccos(dot) / np.maximum(dt, 1e-9)
    return 0.5 * (t_s[1:] + t_s[:-1]), w


def estimate_truth_time_offset(imu_stamp_s: np.ndarray, gyro_rads: np.ndarray,
                               truth_t_s: np.ndarray, truth_quat_xyzw: np.ndarray,
                               *, search_s: Tuple[float, float] = (-600.0, 600.0),
                               coarse_step_s: float = 0.1, fine_step_s: float = 0.01,
                               grid_hz: float = 50.0,
                               min_overlap_s: float = 40.0) -> dict:
    """Recover the constant offset between the truth clock and the IMU clock.

    **Mobile-GVIO ships NO time alignment between the two**, and on the
    sequence measured here the raw stamp windows do not overlap at all (the
    LiDAR rig and the phone were started independently), so a naive
    `interp(imu.t, truth["t_s"], ...)` silently returns garbage. Rotation-rate
    MAGNITUDE is frame-independent for one rigid rig, so cross-correlating
    |omega| from the gyro against |omega| from the truth quaternions recovers
    the shift. Two-stage search: `coarse_step_s` over `search_s`, then
    `fine_step_s` around the winner.

    Returns {offset_s, corr, overlap_s, second_best_corr, peak_sharpness}
    where `offset_s` maps truth stamps onto the IMU clock:
    `t_imu = truth_t_s + offset_s`. Check `corr`: a genuine lock is a sharp
    peak (this dataset gave 0.75 at 0.01 s resolution, falling below 0.5 within
    0.1 s); a low or flat maximum means the files do not belong together.
    """
    tw, wt = truth_angular_speed(np.asarray(truth_t_s, float), truth_quat_xyzw)
    gm = np.linalg.norm(np.asarray(gyro_rads, float), axis=1)
    ts = np.asarray(imu_stamp_s, float)
    g_grid = np.arange(tw[0], tw[-1], 1.0 / grid_hz)
    wg = np.interp(g_grid, tw, wt)
    i_grid = np.arange(ts[0], ts[-1], 1.0 / grid_hz)
    wi = np.interp(i_grid, ts, gm)
    need = int(min_overlap_s * grid_hz)

    def score(lag: float) -> Tuple[float, int]:
        tt = g_grid + lag
        sel = (tt >= i_grid[0]) & (tt <= i_grid[-1])
        if int(sel.sum()) < need:
            return -np.inf, 0
        a = wg[sel]
        b = np.interp(tt[sel], i_grid, wi)
        a = (a - a.mean()) / (a.std() + 1e-12)
        b = (b - b.mean()) / (b.std() + 1e-12)
        return float((a * b).mean()), int(sel.sum())

    def best_over(lags) -> Tuple[float, float, int]:
        bl, bc, bn = np.nan, -np.inf, 0
        for L in lags:
            c, n = score(float(L))
            if c > bc:
                bl, bc, bn = float(L), c, n
        return bl, bc, bn

    lag, corr, n = best_over(np.arange(search_s[0], search_s[1], coarse_step_s))
    if not np.isfinite(corr):
        return {"offset_s": np.nan, "corr": -np.inf, "overlap_s": 0.0,
                "second_best_corr": -np.inf, "peak_sharpness": 0.0,
                "note": "no lag gave the required overlap -- sequences may not pair"}
    lag, corr, n = best_over(np.arange(lag - 2 * coarse_step_s, lag + 2 * coarse_step_s,
                                      fine_step_s))
    near = max(score(lag - 0.1)[0], score(lag + 0.1)[0])
    return {"offset_s": lag, "corr": corr, "overlap_s": n / grid_hz,
            "second_best_corr": near, "peak_sharpness": corr - near,
            "note": "t_imu = truth_t_s + offset_s; estimated by |omega| "
                    "cross-correlation (the dataset ships no alignment)"}


def load_mobile_gvio_sequence(seq: str = "IO-3",
                              cache_dir: Optional[Union[str, Path]] = None,
                              auto_fetch: bool = False,
                              align_truth: bool = True) -> dict:
    """Load one Mobile-GVIO sequence from the local derived cache.

    Returns {"imu": IMUSample, "gnss": dict, "truth": dict|None, "meta": dict}.
    `auto_fetch=True` will stream the multi-GB zip on a cache miss; the
    default is False so an offline build fails loudly with instructions
    instead of silently pulling 9 GB.

    TWO TIMING TRAPS this loader handles for you, both found by loading
    (Indoor-2 numbers quoted; re-measure per sequence, do not assume):

    1. The truth clock is NOT the IMU clock. On Indoor-2 the raw stamp
       windows do not even overlap (IMU covers 102.5 s ending at ...568.0,
       truth covers 91.2 s starting at ...757.7). With `align_truth`,
       `truth["t_imu_s"]` carries the truth on the IMU's relative clock and
       `truth["time_offset_s"]` / `["align_corr"]` record the estimate, so a
       consumer never interpolates across unaligned clocks. ALWAYS check
       `align_corr` before trusting a comparison.
    2. The GNSS log is far longer than the inertial recording (Indoor-2:
       3663.6 s of 1 Hz fixes against a 102.5 s IMU window, of which only 10
       fixes fall inside). `gnss["in_imu_window"]` is the usable mask.
    """
    cdir = Path(cache_dir) if cache_dir else mobile_gvio_cache_dir()
    npz = cdir / f"{seq}_streams.npz"
    if not npz.exists():
        if not auto_fetch:
            raise DatasetNotFoundError(npz, FETCH_INSTRUCTIONS)
        npz = fetch_mobile_gvio_streams(seq, cache_dir=cdir)
    z = np.load(npz, allow_pickle=True)
    t = z["imu_t_s"]
    dt = np.diff(t)
    fs = float(1.0 / np.median(dt)) if dt.size else 0.0
    path_m, dur_s, kind = SEQUENCES[seq][1:]
    imu = IMUSample(
        t=t, accel=z["imu_accel_ms2"], gyro=z["imu_gyro_rads"], fs_hz=fs,
        meta={"source": f"Mobile-GVIO {seq} /imu0", "license": LICENSE,
              "cite_key": CITE_KEY, "sensor": "Honor smartphone IMU (~100 Hz)",
              "units": "accel m/s^2, gyro rad/s (sensor_msgs/Imu, already SI)",
              "frame": "phone body frame (no mag channel in this dataset)",
              "role": "EVALUATION ONLY (CH7-R4.3) -- never a training source"},
    )
    gnss = {k[5:]: z[k] for k in z.files if k.startswith("gnss_")}
    imu_stamp = z["imu_stamp_s"]
    g_stamp = gnss.get("stamp_s")
    if g_stamp is not None and g_stamp.size and imu_stamp.size:
        gnss["in_imu_window"] = (g_stamp >= imu_stamp[0]) & (g_stamp <= imu_stamp[-1])
        gnss["t_imu_s"] = g_stamp - float(imu_stamp[0])
    gnss["meta"] = {"source": f"Mobile-GVIO {seq} /gnss0",
                    "sensor": "iPhone 11 Pro Max, WGS-84, ~1 Hz",
                    "units": "lat/lon deg, alt m; covariance as reported by the phone",
                    "note": "The GNSS log runs far longer than the inertial recording "
                            "(Indoor-2: 3663.6 s vs 102.5 s, only 10 fixes inside) -- use "
                            "`in_imu_window`. CORRECTION to the record's description, which "
                            "says indoor sequences carry 'no valid GNSS data': indoor fixes "
                            "ARE reported, with NavSatStatus.status == 0 (a fix, not NO_FIX) "
                            "and sigma_h 27-79 m on Indoor-2. The indoor failure mode is an "
                            "over-confident BAD fix, not an absent one -- which is exactly "
                            "the case a gate has to catch (cf. Ch6 sec:ot-measurement-practice)."}
    truth = None
    truth_seq = MEASURED_BAG_TRUTH_PAIRING.get(seq, seq)
    gt_path = cdir / f"{truth_seq}_ground_truth.txt"
    if truth_seq != seq and gt_path.exists():
        print(f"NOTE: Mobile-GVIO {seq}'s bag is paired with {truth_seq}'s ground truth "
              f"(measured, see MEASURED_BAG_TRUTH_PAIRING: {seq}'s own truth file is "
              f"18 days off its own bag and correlates at noise level).", flush=True)
    if gt_path.exists():
        truth = load_mobile_gvio_ground_truth(gt_path)
        truth["source"] = "Fast-LIO2 LiDAR-inertial mapping (TUM format)"
        truth["truth_sequence"] = truth_seq
        truth["paired_from_another_sequence"] = bool(truth_seq != seq)
        crossed = _check_truth_epoch(truth_seq, float(imu_stamp[0]), float(truth["t_s"][0])) \
            if imu_stamp.size and truth["t_s"].size else None
        if crossed:
            truth["align_warning"] = crossed
            print("WARNING: " + crossed, flush=True)
        if align_truth and not crossed and imu_stamp.size > 2 and truth["t_s"].size > 2:
            est = estimate_truth_time_offset(imu_stamp, z["imu_gyro_rads"],
                                             truth["t_s"], truth["quat_xyzw"])
            truth.update({f"align_{k}" if k in ("corr", "note") else k: v
                          for k, v in est.items()})
            truth["time_offset_s"] = est["offset_s"]
            if np.isfinite(est["offset_s"]):
                truth["t_imu_s"] = truth["t_s"] + est["offset_s"] - float(imu_stamp[0])
    return {"imu": imu, "gnss": gnss, "truth": truth,
            "meta": {"sequence": seq, "kind": kind, "license": LICENSE,
                     "cite_key": CITE_KEY, "doi": ZENODO_DOI,
                     "published_path_m": path_m, "published_duration_s": dur_s}}


def _selftest(seq: str = "IO-3"):
    try:
        d = load_mobile_gvio_sequence(seq)
    except DatasetNotFoundError as e:
        print("mobile_gvio selftest SKIPPED (not cached):", e.path)
        return
    imu, g, tr = d["imu"], d["gnss"], d["truth"]
    anorm = np.linalg.norm(imu.accel, axis=1)
    assert 8.5 < np.median(anorm) < 11.5, np.median(anorm)      # ~1 g, SI
    assert 80.0 < imu.fs_hz < 130.0, imu.fs_hz                  # ~100 Hz
    assert g["lat_deg"].size > 0
    align = ""
    if tr is not None and "t_imu_s" in tr:
        # the alignment must actually land the truth inside the IMU window,
        # and it must be a sharp peak rather than a flat maximum
        ov = min(tr["t_imu_s"].max(), imu.t.max()) - max(tr["t_imu_s"].min(), imu.t.min())
        assert ov > 0.5 * (tr["t_s"][-1] - tr["t_s"][0]), f"truth/IMU overlap only {ov:.1f} s"
        assert tr["align_corr"] > 0.4, tr["align_corr"]
        assert tr["peak_sharpness"] > 0.05, tr["peak_sharpness"]
        align = (f" truth_offset={tr['time_offset_s']:+.2f}s corr={tr['align_corr']:.2f} "
                 f"overlap={ov:.1f}s")
    if "in_imu_window" in g:
        align += f" gnss_in_window={int(g['in_imu_window'].sum())}/{g['lat_deg'].size}"
    print(f"mobile_gvio selftest OK: {seq} n_imu={len(imu)} fs={imu.fs_hz:.2f} Hz "
          f"median|a|={np.median(anorm):.2f} m/s^2 n_gnss={g['lat_deg'].size} "
          f"truth={'yes' if tr is not None else 'no'}{align}")


if __name__ == "__main__":
    import sys
    seq = sys.argv[1] if len(sys.argv) > 1 else "IO-3"
    if len(sys.argv) > 2 and sys.argv[2] == "fetch":
        fetch_mobile_gvio_streams(seq)
    _selftest(seq)

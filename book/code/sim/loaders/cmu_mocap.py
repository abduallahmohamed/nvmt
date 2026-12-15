"""CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu). Vicon
optical capture at 120 Hz, 108 subject sessions / 2401 trials, of which 789
locomotion trials across 34 subjects.

LICENSE -- the only cleared source in this chapter's pool with real subject
diversity AND real running. Verbatim from the database's own terms page:
"This data is free for use in research projects. You may include this data
in commercially-sold products, but you may not resell this data directly,
even in converted form." Commercial use is therefore permitted (the book is
for sale); redistribution of the data is not, which is why nothing raw is
committed here -- the loader fetches on demand into a local cache. The site
also requests an acknowledgement, which the chapter carries as a citation.

WHAT IT IS AND IS NOT. This is MOTION, not inertial measurement: there is no
IMU in the loop. `sim.mocap_imu` synthesizes accelerometer and gyroscope
signals from the captured kinematics with the book's own documented sensor
model, so every downstream figure is labelled "real motion, modeled sensor"
(MAESTRO RULING CH7-R4.2, which permits this for the motion-distribution
figure and the speed/capacity ablations, and forbids it for uncertainty
numbers and the case study).

FILE FORMAT. Each subject has one ASF skeleton (`NN.asf`) and one AMC motion
file per trial (`NN_TT.amc`). This loader reads the ROOT segment only -- the
`root tx ty tz rx ry rz` line of each frame -- which is the pelvis pose, the
natural mount point for a torso-carried device. The per-joint angles that
follow are not needed for that and are skipped.

UNITS AND FRAME, verified by loading rather than assumed:
  * the ASF declares `:units length 0.45`; ROOT translation is in those
    units and converts to metres by 0.0254/0.45 = 0.056444 m per unit.
    Cross-check that pins it: subject 07's standing pelvis height comes out
    at 0.889 m, and a walk trial's mean speed at a human 1.1-1.5 m/s.
  * the CMU world frame is Y-UP. This loader relabels the axes cyclically to
    an ENU-style Z-UP frame (E = CMU z, N = CMU x, U = CMU y), which is a
    right-handed relabelling (a cyclic permutation, determinant +1) and
    matches the sim engine's convention that a level device reads +g on its
    vertical axis (`sim.scenarios.G_REF_DEFAULT`).
  * root rotation is `axis XYZ` in degrees; the composition is the Acclaim
    extrinsic X-then-Y-then-Z, i.e. scipy `Rotation.from_euler("xyz", ...,
    degrees=True)`. `load_cmu_trial` reports `heading_alignment_deg`, the
    median angle between the body axis it believes is forward and the actual
    direction of travel, so a caller can SEE that the convention holds on
    that trial instead of trusting this docstring.
"""
import os
import re
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Union

import numpy as np

from ..schema import DatasetNotFoundError

CMU_BASE = "http://mocap.cs.cmu.edu"
CMU_FS_HZ = 120.0
CMU_LENGTH_UNITS = 0.45                     # the ASF's own `:units length`
CMU_LENGTH_TO_M = 0.0254 / CMU_LENGTH_UNITS  # = 0.056444 m per ASF length unit
CITE_KEY = "cmumocap"
LICENSE = ("free for research; may be included in commercially-sold products; "
           "may not be resold directly (mocap.cs.cmu.edu terms)")

# CMU -> ENU-style Z-up: E = z_cmu, N = x_cmu, U = y_cmu. A cyclic axis
# relabelling, so the determinant is +1 and no handedness is flipped (the
# obvious y<->z swap would flip it, which scipy rightly refuses).
CMU_TO_ENU = np.array([[0.0, 0.0, 1.0],
                       [1.0, 0.0, 0.0],
                       [0.0, 1.0, 0.0]])

LOCOMOTION_KEYWORDS = ("walk", "run", "jog", "stair", "navigate", "veer", "turn",
                       "stop", "forward", "backward", "sideways", "brisk", "slow")

FETCH_INSTRUCTIONS = """\
CMU mocap trial not in the local cache and could not be fetched. The files
are small (a skeleton ~20 kB, a motion file ~1-5 MB) and served over plain
HTTP from mocap.cs.cmu.edu:

    from sim.loaders import fetch_cmu_trial
    asf, amc = fetch_cmu_trial(7, 1)      # subject 07, trial 01

or manually into the cache dir (default ~/.cache/nvmt/cmu_mocap, override
NVMT_CMU_DIR):

    curl -O http://mocap.cs.cmu.edu/subjects/07/07.asf
    curl -O http://mocap.cs.cmu.edu/subjects/07/07_01.amc
"""


def cmu_cache_dir() -> Path:
    d = os.environ.get("NVMT_CMU_DIR")
    p = Path(d) if d else Path.home() / ".cache" / "nvmt" / "cmu_mocap"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _get(url: str, timeout_s: float = 120.0) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout_s) as r:
        return r.read()


def fetch_cmu_trial(subject: int, trial: int,
                    cache_dir: Optional[Union[str, Path]] = None,
                    timeout_s: float = 120.0):
    """Return (asf_path, amc_path) for one trial, downloading on first use."""
    cdir = Path(cache_dir) if cache_dir else cmu_cache_dir()
    s, tr = f"{int(subject):02d}", f"{int(trial):02d}"
    asf, amc = cdir / f"{s}.asf", cdir / f"{s}_{tr}.amc"
    for path, url in ((asf, f"{CMU_BASE}/subjects/{s}/{s}.asf"),
                      (amc, f"{CMU_BASE}/subjects/{s}/{s}_{tr}.amc")):
        if path.exists() and path.stat().st_size > 0:
            continue
        try:
            path.write_bytes(_get(url, timeout_s))
        except Exception as e:
            if path.exists():
                path.unlink()
            raise DatasetNotFoundError(path, FETCH_INSTRUCTIONS) from e
    return asf, amc


def _parse_search_rows(html_text: str) -> List[dict]:
    """Rows out of a search-result page. The identity of each row comes from its
    own `.amc` link (`/subjects/NN/NN_TT.amc`) rather than from cell positions:
    the page is hand-written 1990s HTML whose first cell is an empty image slot,
    so counting columns is how a scraper of this page silently returns nothing."""
    rows, seen = [], set()
    for m in re.finditer(r"<tr[^>]*>(.*?)(?=</tr>|<tr[^>]*>)", html_text, re.S | re.I):
        block = m.group(1)
        amc = re.search(r"/subjects/(\d+)/(\d+)_(\d+)\.amc", block, re.I)
        if not amc:
            continue
        subject, trial = int(amc.group(2)), int(amc.group(3))
        if (subject, trial) in seen:
            continue
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
                 for c in re.findall(r"<td[^>]*>(.*?)</td>", block, re.S | re.I)]
        # description = the widest cell that is neither a link label nor a number
        cand = [c for c in cells if c and not re.fullmatch(r"\d+", c)
                and c.lower() not in ("tvd", "c3d", "amc", "mpg", "avi", "animated",
                                      "feedback", "framerate", "image", "trial #",
                                      "motion description")]
        fr = [int(c) for c in cells if re.fullmatch(r"\d{2,3}", c) and int(c) >= 60]
        seen.add((subject, trial))
        rows.append({"subject": subject, "trial": trial,
                     "description": max(cand, key=len) if cand else "",
                     "framerate": fr[-1] if fr else 120})
    return rows


def _search_page(url: str, cache: Path, timeout_s: float = 120.0) -> str:
    if not (cache.exists() and cache.stat().st_size > 0):
        try:
            cache.write_bytes(_get(url, timeout_s))
        except Exception as e:
            raise DatasetNotFoundError(cache, FETCH_INSTRUCTIONS) from e
    return cache.read_text(encoding="utf-8", errors="replace")


def cmu_subject_trials(subject: int, cache_dir: Optional[Union[str, Path]] = None,
                       timeout_s: float = 120.0) -> List[dict]:
    """The database's own trial list for one subject, so motion DESCRIPTIONS
    come from the source rather than from memory. Cached as the raw page."""
    cdir = Path(cache_dir) if cache_dir else cmu_cache_dir()
    text = _search_page(f"{CMU_BASE}/search.php?subjectnumber={int(subject)}&motion=%25%25%25",
                        cdir / f"index_{int(subject):02d}.html", timeout_s)
    return [r for r in _parse_search_rows(text) if r["subject"] == int(subject)]


def cmu_motion_search(keyword: str, cache_dir: Optional[Union[str, Path]] = None,
                      timeout_s: float = 120.0) -> List[dict]:
    """Every trial in the database whose description matches `keyword`, across
    all subjects, from the site's own keyword search (one request)."""
    cdir = Path(cache_dir) if cache_dir else cmu_cache_dir()
    safe = re.sub(r"[^a-z0-9_-]", "", keyword.lower())
    text = _search_page(f"{CMU_BASE}/search.php?subjectnumber=%25&motion={safe}",
                        cdir / f"search_{safe}.html", timeout_s)
    return _parse_search_rows(text)


def cmu_locomotion_trials(subjects=None, keywords=LOCOMOTION_KEYWORDS,
                          cache_dir: Optional[Union[str, Path]] = None) -> List[dict]:
    """Trials whose OWN published description mentions locomotion. With
    `subjects` given, walks those subjects' indexes; without, runs the site's
    keyword search for each keyword and merges. Never guesses trial content."""
    out, seen = [], set()
    if subjects is None:
        sources = (cmu_motion_search(k, cache_dir=cache_dir) for k in keywords)
    else:
        sources = (cmu_subject_trials(s, cache_dir=cache_dir) for s in subjects)
    for rows in sources:
        for row in rows:
            d = row["description"].lower()
            key = (row["subject"], row["trial"])
            if key not in seen and any(k in d for k in keywords):
                seen.add(key)
                out.append(row)
    return sorted(out, key=lambda r: (r["subject"], r["trial"]))


def _parse_asf_units(asf_path: Path) -> Dict[str, float]:
    units = {}
    in_units = False
    for line in asf_path.read_text(errors="replace").splitlines():
        s = line.strip()
        if s.startswith(":units"):
            in_units = True
            continue
        if in_units:
            if s.startswith(":"):
                break
            parts = s.split()
            if len(parts) == 2:
                try:
                    units[parts[0]] = float(parts[1])
                except ValueError:
                    units[parts[0]] = parts[1]
    return units


def _parse_amc_root(amc_path: Path) -> np.ndarray:
    """(n,6) root translation + XYZ Euler angles (degrees), one row per frame."""
    rows = []
    for line in amc_path.read_text(errors="replace").splitlines():
        s = line.strip()
        if s.startswith("root"):
            vals = s.split()[1:]
            if len(vals) >= 6:
                rows.append([float(v) for v in vals[:6]])
    if not rows:
        raise ValueError(f"no root frames found in {amc_path}")
    return np.asarray(rows, float)


def load_cmu_trial(subject: int, trial: int,
                   cache_dir: Optional[Union[str, Path]] = None,
                   fs_hz: float = CMU_FS_HZ, auto_fetch: bool = True) -> dict:
    """Load one CMU trial's ROOT (pelvis) trajectory in an ENU-style Z-up frame.

    Returns:
      t_s        (n,)    seconds from 0 at 1/fs_hz spacing
      pos_enu_m  (n,3)   root position, metres (E, N, U)
      quat_xyzw  (n,4)   root orientation as scipy scalar-last quaternions,
                         body -> ENU world
      euler_deg  (n,3)   the raw AMC root angles, unconverted
      speed_ms   (n,)    horizontal speed from a central difference of position
      heading_alignment_deg  float  median angle between the body axis this
                         loader takes as forward and the true direction of
                         travel while moving -- a CHECK on the Euler
                         convention, reported rather than assumed
      meta       dict    license, citation, scale factor, subject/trial
    """
    cdir = Path(cache_dir) if cache_dir else cmu_cache_dir()
    s, tr = f"{int(subject):02d}", f"{int(trial):02d}"
    asf, amc = cdir / f"{s}.asf", cdir / f"{s}_{tr}.amc"
    if not (asf.exists() and amc.exists()):
        if not auto_fetch:
            raise DatasetNotFoundError(amc, FETCH_INSTRUCTIONS)
        asf, amc = fetch_cmu_trial(subject, trial, cache_dir=cdir)

    from scipy.spatial.transform import Rotation

    units = _parse_asf_units(asf)
    length_units = float(units.get("length", CMU_LENGTH_UNITS))
    scale_m = 0.0254 / length_units
    root = _parse_amc_root(amc)
    n = root.shape[0]
    t = np.arange(n) / float(fs_hz)

    pos_enu = (root[:, :3] * scale_m) @ CMU_TO_ENU.T
    R_cmu = Rotation.from_euler("xyz", root[:, 3:6], degrees=True)
    R_enu = Rotation.from_matrix(CMU_TO_ENU @ R_cmu.as_matrix())

    vel = np.gradient(pos_enu, t, axis=0)
    speed = np.linalg.norm(vel[:, :2], axis=1)

    # HELD FRAMES. Some trials repeat a root position bit-for-bit across several
    # consecutive frames and then resume, which a 120 Hz optical solution does
    # not do while the body is moving -- it is a held/duplicated frame from the
    # capture pipeline. Left in place it manufactures a physically impossible
    # transient when the position resumes (subject 56 trial 07: three frozen
    # frames followed by an apparent 12.8 m/s pelvis, faster than the 100 m
    # world record). Genuine running trials in this corpus contain none of these,
    # so the flag separates cleanly; a caller should SPLIT on it rather than
    # interpolate, and this loader only reports it.
    frozen = np.zeros(n, bool)
    frozen[1:] = np.all(np.diff(root[:, :3], axis=0) == 0.0, axis=1)

    # Convention check: which body axis is forward? Compare each body axis,
    # expressed in the world, against the direction of travel while walking.
    moving = speed > 0.5
    align = np.full(3, np.nan)
    if moving.sum() > 10:
        dirw = vel[moving, :2] / np.linalg.norm(vel[moving, :2], axis=1, keepdims=True)
        M = R_enu.as_matrix()[moving]
        for ax in range(3):
            a = M[:, :2, ax]
            nrm = np.linalg.norm(a, axis=1)
            good = nrm > 1e-6
            c = np.clip(np.sum(a[good] * dirw[good], axis=1) / nrm[good], -1, 1)
            align[ax] = float(np.median(np.degrees(np.arccos(np.abs(c)))))
    fwd_axis = int(np.nanargmin(align)) if np.isfinite(align).any() else -1

    return {
        "t_s": t, "pos_enu_m": pos_enu, "quat_xyzw": R_enu.as_quat(),
        "euler_deg": root[:, 3:6], "speed_ms": speed,
        "frozen": frozen, "n_frozen": int(frozen.sum()),
        "forward_body_axis": fwd_axis,
        "heading_alignment_deg": float(align[fwd_axis]) if fwd_axis >= 0 else float("nan"),
        "heading_alignment_all_deg": align,
        "meta": {
            "dataset": "CMU Graphics Lab Motion Capture Database",
            "subject": int(subject), "trial": int(trial), "fs_hz": float(fs_hz),
            "license": LICENSE, "cite_key": CITE_KEY, "asf_units": units,
            "scale_m_per_unit": scale_m,
            "frame": "ENU-style Z-up (E = CMU z, N = CMU x, U = CMU y)",
            "content": "ROOT (pelvis) pose only; per-joint angles skipped",
            "kind": "real motion, NO inertial measurement (see sim.mocap_imu)",
        },
    }


def _selftest():
    try:
        d = load_cmu_trial(7, 1)
    except DatasetNotFoundError as e:
        print("cmu_mocap selftest SKIPPED (offline / not cached):", e.path)
        return
    up = d["pos_enu_m"][:, 2]
    sp = d["speed_ms"]
    assert 0.6 < np.median(up) < 1.3, np.median(up)          # pelvis height, metres
    assert 0.5 < np.median(sp[sp > 0.3]) < 2.5, np.median(sp[sp > 0.3])
    assert abs(d["meta"]["scale_m_per_unit"] - CMU_LENGTH_TO_M) < 1e-9
    print(f"cmu_mocap selftest OK: subject 07 trial 01  n={d['t_s'].size} "
          f"({d['t_s'][-1]:.1f} s)  pelvis height {np.median(up):.3f} m  "
          f"median walking speed {np.median(sp[sp > 0.3]):.2f} m/s  "
          f"forward body axis={d['forward_body_axis']} "
          f"(alignment {d['heading_alignment_deg']:.1f} deg, "
          f"all axes {np.round(d['heading_alignment_all_deg'], 1)})")


if __name__ == "__main__":
    _selftest()

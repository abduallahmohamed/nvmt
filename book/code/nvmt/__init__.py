"""nvmt: track a device from its IMU, GPS, compass and barometer.

    import nvmt
    track = nvmt.run("phone.yaml", imu="imu.csv", gps="gps.csv")
    track.to_csv("track.csv"); print(track.summary())

Live use: see `nvmt.Tracker`. Command line: `nvmt --help`. The filter is the one built in
"The Field Guide to Non-Visual Motion Tracking"; in the book's code folder its code lives in the
packages `sim`, `timing` and `prediction`; `pip install nvmt` ships them inside this package
as `nvmt._sim`, `nvmt._timing` and `nvmt._prediction`.
"""
import os as _os
from pathlib import Path as _Path

# `sim.cache` makes the book's data folder as soon as it is imported. Inside an installed
# copy that folder would land next to site-packages, so point it at the book's usual cache.
if (not (_Path(__file__).resolve().parents[2] / "figures" / "data").is_dir()
        and "NVMT_DATA_DIR" not in _os.environ):
    _os.environ["NVMT_DATA_DIR"] = str(_Path.home() / ".cache" / "nvmt" / "data")

from .calibrate import calibrate_accel, calibrate_gyro, calibrate_mag             # noqa: E402
from .clocks import ClockSync  # noqa: E402
from .check import Report, check                                                  # noqa: E402
from .config import Config                                                        # noqa: E402
from .errors import ConfigError, DataError, DataWarning, NvmtError, TimeOrderError  # noqa: E402
from .files import Track, read_sensor, run                                        # noqa: E402
from .phone import load_sensor_logger                                             # noqa: E402
from .points import FixTracker                                                    # noqa: E402
from .sensors import GPS, IMU, Barometer, Magnetometer, Steering, WheelSpeed      # noqa: E402
from .setups import Setup, setups                                                 # noqa: E402
from .stages import Conditioning                                                  # noqa: E402
from .system import compare_sessions                                              # noqa: E402
from .tight import run_tight                                                      # noqa: E402
from .uncertainty import PositionCalibration  # noqa: E402
from .tracker import Prediction, State, Tracker, Tuning                           # noqa: E402

__version__ = "0.6.1.dev0"
__all__ = ["PositionCalibration", "ClockSync", "IMU", "GPS", "Magnetometer", "Barometer", "WheelSpeed", "Steering", "Conditioning",
           "Tracker", "FixTracker", "Tuning", "State", "Prediction", "Config", "Setup", "setups",
           "Track", "Report", "run", "run_tight", "check", "read_sensor", "load_sensor_logger",
           "calibrate_accel", "calibrate_gyro", "calibrate_mag", "compare_sessions", "NvmtError",
           "ConfigError", "DataError", "DataWarning", "TimeOrderError", "__version__"]

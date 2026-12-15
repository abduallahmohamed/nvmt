"""Real-data loaders returning the common schema (`sim.schema.IMUSample` /
`MagSample`). Every loader:
  - never downloads data itself (per simulation-expert scope) -- it reads
    from a local path the user supplies, and raises `DatasetNotFoundError`
    with exact fetch instructions if the path is missing;
  - documents the verified license of the source dataset;
  - is the ONLY place that knows the real file's on-disk layout, so a
    chapter script can call `load_xxx(path)` and get back the same
    `IMUSample` shape the synthetic generator produces.
"""
from .tumvi import load_tumvi_imu_static, load_tumvi_imu_calib
from .uliss import load_uliss_track, load_uliss_gnss
from .broad import (load_broad_trial, fetch_broad_trial, resolve_trial_name,
                    broad_cache_dir, TRIALS as BROAD_TRIALS)
from .comma2k19 import (load_comma2k19_segment, load_comma2k19_can, fetch_comma2k19_demo,
                        comma2k19_segment_ids, DEFAULT_SEGMENT as COMMA2K19_DEFAULT_SEGMENT)
from .earable import (load_earable_trial, load_earable_ground_truth, earable_trials,
                      earable_second_speed, earable_root, earable_cache_dir,
                      fetch_earable_exported, parse_trial_conditions, normalize_trial,
                      MOUNTS as EARABLE_MOUNTS)
from .mobile_gvio import (load_mobile_gvio_sequence, load_mobile_gvio_ground_truth,
                          fetch_mobile_gvio_streams, fetch_mobile_gvio_ground_truth,
                          extract_streams_from_bag_file, mobile_gvio_cache_dir,
                          estimate_truth_time_offset, truth_angular_speed,
                          SEQUENCES as MOBILE_GVIO_SEQUENCES,
                          SEQUENCE_TRUTH_T0 as MOBILE_GVIO_TRUTH_T0)
from .cmu_mocap import (load_cmu_trial, fetch_cmu_trial, cmu_locomotion_trials,
                        cmu_cache_dir, CMU_FS_HZ, CMU_LENGTH_TO_M)
from .gsdc import (load_gsdc_trace, load_gsdc_truth, load_gsdc_derived, load_gsdc_imu,
                   load_gsdc_baseline, load_gsdc_span_nmea, gsdc_raw_epochs,
                   estimate_device_to_frd, fetch_gsdc_subset, list_gsdc_traces,
                   write_manifest as write_gsdc_manifest,
                   read_manifest as read_gsdc_manifest, gsdc_root, wls_fix as gsdc_wls_fix,
                   TraceRef as GSDCTrace, SUBSET as GSDC_SUBSET)
from . import ubx

__all__ = ["load_tumvi_imu_static", "load_tumvi_imu_calib", "load_uliss_track",
           "load_uliss_gnss", "load_broad_trial", "fetch_broad_trial",
           "resolve_trial_name", "broad_cache_dir", "BROAD_TRIALS",
           "load_comma2k19_segment", "load_comma2k19_can", "fetch_comma2k19_demo",
           "comma2k19_segment_ids",
           "COMMA2K19_DEFAULT_SEGMENT", "ubx",
           "load_earable_trial", "load_earable_ground_truth", "earable_trials",
           "earable_second_speed", "earable_root", "earable_cache_dir",
           "fetch_earable_exported", "parse_trial_conditions", "normalize_trial",
           "EARABLE_MOUNTS",
           "load_mobile_gvio_sequence", "load_mobile_gvio_ground_truth",
           "fetch_mobile_gvio_streams", "fetch_mobile_gvio_ground_truth",
           "extract_streams_from_bag_file", "mobile_gvio_cache_dir",
           "estimate_truth_time_offset", "truth_angular_speed",
           "MOBILE_GVIO_SEQUENCES", "MOBILE_GVIO_TRUTH_T0",
           "load_cmu_trial", "fetch_cmu_trial", "cmu_locomotion_trials",
           "cmu_cache_dir", "CMU_FS_HZ", "CMU_LENGTH_TO_M",
           "load_gsdc_trace", "load_gsdc_truth", "load_gsdc_derived", "load_gsdc_imu",
           "load_gsdc_baseline", "load_gsdc_span_nmea", "gsdc_raw_epochs",
           "estimate_device_to_frd", "fetch_gsdc_subset", "list_gsdc_traces",
           "write_gsdc_manifest", "read_gsdc_manifest", "gsdc_root", "gsdc_wls_fix",
           "GSDCTrace", "GSDC_SUBSET"]

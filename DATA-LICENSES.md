# Datasets and their licences

`book/code/examples/data/` holds four short samples, cut and thinned, from three of these datasets: ULISS (two walks), comma2k19 (one
drive) and BROAD (one trial). `SOURCE.txt` beside them gives the credit, licence and changes. We do not redistribute any other raw
recordings. `book/figures/data/` holds small results derived from them, such as error curves,
filtered tracks and resampled segments or tracks. If you reuse those, credit the original dataset and follow its licence.

| Dataset | Licence | Source |
|---|---|---|
| BROAD (Laidig and others, 2021) | CC BY 4.0 | https://doi.org/10.3390/data6070072 |
| ULISS pedestrian inertial navigation dataset (Fu, 2023) | Etalab Open Licence 2.0 | https://doi.org/10.57745/ZCBIIB |
| comma2k19 (Schafer and others, 2018) | MIT | https://github.com/commaai/comma2k19 |
| TUM VI (Schubert and others, 2018) | CC BY 4.0 | https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset |
| MobileGVIO (2026) | CC BY 4.0 | https://doi.org/10.5281/zenodo.20525157 |
| Earable dataset (2026) | CC BY 4.0 | https://doi.org/10.5281/zenodo.20594004 |
| Google Smartphone Decimeter Challenge 2021 | CC BY 4.0 | https://doi.org/10.33012/2020.17628 |
| CMU Graphics Lab Motion Capture Database | Free to use, including in products; do not resell the data itself | http://mocap.cs.cmu.edu |
| World Magnetic Model 2025 (NOAA/NCEI) | Public domain | https://www.ncei.noaa.gov/products/world-magnetic-model |

**Changes made:** the recordings were resampled, filtered, cut into segments, and combined with our own simulated errors where a
script says so. Each stored result has a `.prov.json` file beside it that names its source and processing.

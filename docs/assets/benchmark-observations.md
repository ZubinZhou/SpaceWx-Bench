# Source observations in the README figure

The image and two time series use the benchmark's registered archives. The panels illustrate separate historical windows and show observations at the archived resolution.

| Panel | Observation window (UTC) | Source and processing |
| --- | --- | --- |
| Solar imagery | 6 May 2024 at 00:00 UTC | SDO/AIA 193 Å synoptic image with a nonlinear display stretch. Courtesy of NASA/SDO and the AIA, EVE, and HMI science teams. Credit Stanford Joint Science Operations Center. [SDO data rules](https://sdo.gsfc.nasa.gov/data/rules.php) [Source FITS](https://jsoc1.stanford.edu/data/aia/synoptic/2024/05/06/H0000/AIA20240506_0000_0193.fits) |
| Geomagnetic index | 9–14 May 2024 | Hourly Dst from the World Data Center for Geomagnetism, Kyoto, via NASA SPDF OMNI2. We acknowledge the contributing observatories and WDC Kyoto. [Dst DOI](https://doi.org/10.17593/14515-74000). The archive fill value is filtered. [OMNI2 annual file](https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_2024.dat) |
| In situ solar wind | 8–24 September 2025 | Hourly spacecraft-local radial speed from Solar Orbiter and Parker Solar Probe. Samples outside the registered speed and density bounds remain gaps. Credit NASA SPDF COHOWeb, the Solar Orbiter SWA/PAS team and the Parker Solar Probe SWEAP/SPC team. [Solar Orbiter annual file](https://spdf.gsfc.nasa.gov/pub/data/solar-orbiter/coho1hr_magplasma/ascii/solo_merged_hr2025.txt) · [Parker Solar Probe annual file](https://spdf.gsfc.nasa.gov/pub/data/psp/coho1hr_magplasma/ascii/psp_merged_hr2025.txt) |

The archived extracts contain 144 of 144 Dst hours, 392 of 408 usable Solar Orbiter hours, and 216 of 408 usable Parker Solar Probe hours within the displayed windows. The two spacecraft sample locally along their own trajectories. [Provider terms and credits](../../SOURCES.md)

| Source file | SHA-256 |
| --- | --- |
| `AIA20240506_0000_0193.fits` | `abf85c09097613aff6978ad0db6e76c8e6e2eae6985313fff583d58cea446361` |
| `omni2_2024.dat` | `41f3b5891ce3f1220719d5c1ea808f3014f28a1704557d3363eefb5ee7c249b1` |
| `solo_merged_hr2025.txt` | `3b539b0eb9f8ae8ac7b04ebb003c1ba6eeca1d87a9dd70bf4af9fae6c4bd61df` |
| `psp_merged_hr2025.txt` | `436dd8e5c76c2054f81c0b91fd4730d97332c32b920372f08a4a975c45815663` |
| `benchmark-observations.png` | `df0930bccd6f27eaf5325ddf6340418c8523bfc788afdb378fa37b1726e1a44a` |

# THE ESCAPE — Dataset-driven world behaviors

Open `Seattle_Dataset_Behaviors.usda` in Composer, or double-click
`Open_Seattle_Dataset.cmd`. The independent layer adds USGS-driven responses
over the latest Cesium rooftop scene. Previous scenes remain separate.

For a self-contained close-up that does not require an online map, open
`Seattle_Dataset_Detail_Preview.usda` or `Open_Seattle_Dataset_Detail.cmd`.
This uses the same animated effects, viewed close enough to see the lamp
switching and fixture motion directly. The streamed map is hidden in this
detail preview; the city version remains a separate entrance.

## Data source

- USGS National Strong-Motion Program: 2001 Nisqually, Washington earthquake.
- Seattle Fire Station 28, station **7027**, K2 recorder **0727**.
- Corrected east / north / vertical acceleration, in **cm/s²**, sampled at
  **200 Hz**. The project CSV contains **4,001 samples**, record seconds 15–35.
- Original channels: `0727c_a.smc` (east), `0727a_a.smc` (north),
  `0727b_a.smc` (vertical).
- Official archive: <https://escweb.wr.usgs.gov/nsmp-data/data_sets/20010228_1.html>
- Station table: <https://escweb.wr.usgs.gov/nsmp-data/recent_events/20010228_1_peaks.html>

The three original SMC files are included in `data/source/usgs7027/`.
`data/usgs_source_verification.json` records file hashes and the numerical
comparison against the official ZIP. All 4,001 CSV rows were checked; the
maximum difference is 0.000005 cm/s² from CSV rounding.

## What the data changes

| Data / derived quantity | Visible response |
|---|---|
| Signed east and north acceleration | Three rooftop service lights and a loose panel rock in opposite directions as the signal changes sign |
| All three acceleration components | Small translations and rotations are added to the rooftop camera |
| Rolling three-axis RMS, smoothed and normalized | Three new dust plumes change density and size |
| Accumulated shaking above the baseline | Emergency lamps change from idle green to flashing amber/red |

The 200 Hz CSV is filtered and sampled onto the **24 fps** USD timeline.
The earthquake begins at screen second **5.75**, starting at recorded second
17.75, with **1.75× time compression**. With the default input, the accumulated
shaking threshold is crossed at screen second **6.625**. This trigger is
calculated from the dataset rather than specified as a fixed event time.

The existing tower release choreography and lighting progression are retained.
The new response gains and threshold are artistic choices, not calibrated
engineering parameters. This scene transfers one station's measured motion
into a fictional disaster environment; it does not recreate measured damage
at Seattle Center or predict structural failure.

## Show causality in class

1. Open the data scene. Use camera `/SeattleQuake/Cameras/DatasetRooftop`.
2. Play from frame **96** to **431** (14 seconds). The added effects become
   active around frames 138–159.
3. Pause around frame **185**. Select `/SeattleQuake` and change the
   `datasetResponse` variant from **enabled** to **bypass**.
4. The new fixture sway, new dust and additional camera shake disappear;
   the lamps return to idle. The pre-existing collapse remains in both modes.
5. Switch back to **enabled**. Alternatively open `Seattle_Dataset_Bypass.usda`
   for the same explicit comparison.

The mapping is in `data/usgs_dataset_mapping.json`; every rendered-frame input
and output is listed in `data/usgs_scene_response.csv`. The signal-to-behavior
implementation is `scripts/seattle_dataset_driver.py`.

`data/usgs_scene_validation.json` also documents two input tests: replacing
all acceleration samples with zero removes the added responses; reversing
the east component reverses the fixture roll while leaving RMS unchanged.

## Presentation wording

“We use corrected acceleration recorded by the USGS during the 2001 Nisqually
earthquake. East, north and vertical motion drive the camera and rooftop
fixtures. A rolling RMS drives dust, and an accumulated-shaking threshold
activates emergency lighting. We translate measured motion into an artistic
scenario; the falling buildings are separately choreographed.”

## Cesium access

The city backdrop is Google Photorealistic 3D Tiles streamed through Cesium
ion. Select an authorized project token through Composer's Cesium panel if
prompted. The new launcher does not read credentials from another project.
No token or streamed Google tile content is included in the source bundle.

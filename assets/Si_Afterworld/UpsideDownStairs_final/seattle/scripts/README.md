# Scripts

- `open_project.py`: optional local Composer launcher; accepts explicit Kit and app paths.
- `open_stage.py`: opens `Seattle_Cinematic.usda`, selects MixedCut and sets `layers/firstworld_jiayue.usda` as the personal authoring layer.
- `validate_project.py`: checks the USD layer/asset closure and unchanged camera/animation timing using a Python installation with `pxr`.

The original generation and rendering scripts remain in `assets/seattle/`, beside the scene files they address. Keeping that original layout preserves their imports and relative paths. Some original launchers contain paths for the source workstation; normal collaboration only requires opening `Seattle_Cinematic.usda` in Composer. The team's shared `main.usda` is maintained separately by the integration lead.

# Two-car collision regression fixture

This directory preserves the historical two-car case for compatibility and regression checks only. It is **not** the default workflow, a generic template, or a recommendation to start new projects from fixed names and coordinates. Core skill files and generic assets do not import or automatically run this example.

`project.json` expresses the case in canonical form. `spec.legacy.json` retains the legacy generator shape and verifies that the original input style still works. Both describe the same 520 x 300 stage and the same five historical objects.

Run from the repository root:

```bash
python scripts/validate_project.py examples/two-car-collision/project.json --json
python scripts/validate_project.py examples/two-car-collision/spec.legacy.json --json
python scripts/make_h5.py examples/two-car-collision/project.json -o build/two-car-canonical
python scripts/make_h5.py examples/two-car-collision/spec.legacy.json -o build/two-car-legacy
node --check examples/two-car-collision/stage-script.js
```

For an authorized Mugeda preview, place `assets/stage-script-template.js` before this directory's `stage-script.js` in the stage script editor. The example uses the generic boot and listener registration API, then preserves the historical behavior: clicking either car moves both by 8 pixels, snaps them to left positions 140 and 255 at the boundary, and locks further movement.

The fixed names `粉车`, `蓝车`, `警示文字`, and `感叹号` are intentionally local to this fixture. Offline generation and syntax checks do not demonstrate Mugeda preview, event dispatch, save, reload, or persistence. Those require a separate authorized online check with runtime readback.

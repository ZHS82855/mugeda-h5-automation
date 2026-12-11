# Interactive card example

This independent synthetic example uses a 320 x 480 single-page stage with a background, title, generated star, message, and button. It does not use the historical two-car case or any real Mugeda work ID.

## Offline checks and generation

Run from the repository root:

```bash
python scripts/validate_project.py examples/interactive-card/project.json --json
python scripts/audit_assets.py examples/interactive-card/assets.json --json
python scripts/make_h5.py examples/interactive-card/project.json -o build/interactive-card
node --check examples/interactive-card/stage-script.js
```

The star deliberately demonstrates two paths. Import the real `assets/star.svg` for the editor workflow and name the stage object `GeneratedStar`. Separately, `drawing.shape: "star"` lets `make_h5.py` generate a local stand-in SVG in the output directory. Both paths retain the logical `assetId` value `star`; generated output is not automatically uploaded.

## Compose with the generic template

In the Mugeda stage script editor, place the complete `assets/stage-script-template.js` before the complete `examples/interactive-card/stage-script.js`. The template defines `bootMugedaRuntime`; the example only supplies names, layout, and an `init` callback. Do not copy the runtime into this example or load the example from core files.

Create the objects named in `project.json`, import the star, and apply the declared size-before-position layout. The example initializes `Message.alpha` to 0. Each `ToggleButton` click toggles it between 0 and 1.

Offline validation, asset audit, SVG parsing, and `node --check` do **not** prove Mugeda preview behavior, script persistence, save, or reload. After pasting the scripts, save and reload the work, open a fresh preview, dispatch the button DOM event, and read back `Message.alpha`. Repeat that check after reload to satisfy the persistence acceptance intent.

# Mugeda H5 General Automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish a reusable Mugeda H5 automation skill and toolkit covering project planning, asset production/auditing, editor operations, runtime interactions, preview verification, save/reload checks, and explicit delivery without binding the core workflow to one example.

**Architecture:** Preserve the newly discovered `make_h5.py`, `probe_ref.py`, selector notes, asset recipes, and interaction recipes as a compatibility baseline. Add a canonical project JSON contract with a legacy adapter, offline standard-library CLIs, a generic JavaScript runtime, progressive references, two independent examples, automated tests, local synchronization, and public GitHub release.

**Tech Stack:** Python 3.12.10 standard library, JavaScript ES5-compatible runtime, Node.js 24.22.3 tests, JSON, SVG, Markdown, Git/GitHub.

**Spec:** `docs/superpowers/specs/2026-12-10-mugeda-h5-automation-design.md`

## Global Constraints

- Scope is arbitrary projects inside Mugeda, not other H5 platforms.
- Import and test all current local skill improvements before overwriting them.
- Runtime Python tools use only the standard library and never install software silently.
- Preserve legacy `make_h5.py` input while supporting the canonical project contract.
- Browser instructions use logical capabilities and host adapters; do not assume a Python `bu` object exists everywhere.
- Never claim live Mugeda verification without actual readback evidence.
- Do not commit credentials, cookies, private assets, real work IDs, or machine-specific absolute paths.
- Work on local `codex/mugeda-h5-automation`; remote is public `ZHS82855/mugeda-h5-automation`, MIT licensed. Public release uses only a newly generated no-parent root on `codex/mugeda-h5-public`; never push the internal `main` or review branch.
- For test failures, use systematic debugging and RED-GREEN-REFACTOR before implementation changes.

## File Map

- `scripts/make_h5.py`, `probe_ref.py`: retained asset generation/reference analysis.
- `scripts/project_model.py`: canonical/legacy normalization, validation, generator conversion.
- `scripts/validate_project.py`, `audit_assets.py`: offline CLIs with text/JSON reports.
- `assets/stage-script-template.js`: generic lifecycle/runtime helper.
- `assets/interaction-recipes.js`: callable interaction helpers, not an auto-running case.
- `references/`: task-specific progressive detail.
- `examples/interactive-card/`: canonical project, real SVG asset, click interaction.
- `examples/two-car-collision/`: legacy regression example and historical logic.
- `tests/`: unit, integration, documentation-link, and JavaScript tests.
- `.github/workflows/test.yml`: public Python/JavaScript CI.

---

### Task 1: Import the Current Skill and Characterize Existing Scripts

**Files:**
- Import: `SKILL.md`, `references/asset-recipes.md`, `references/editor-selectors.md`, `references/mugeda-api.md`, `assets/interaction-recipes.js`, `scripts/make_h5.py`, `scripts/probe_ref.py`
- Create: `tests/__init__.py`, `tests/test_make_h5.py`, `tests/test_probe_ref.py`

**Interfaces:** Preserve `make_h5.build(spec,out_dir)`, `probe_ref.load_png(path)`, and `save_png(path,w,h,rgba)`.

- [ ] **Step 1: Copy every current file into Git.** Run the following from the repository root; never use a mirror or recursive delete. The current source has no `stage-script-template.js`, so none is imported.

```powershell
$source = '<user-skills>/mugeda-h5-automation'
$files = @('SKILL.md','references/asset-recipes.md','references/editor-selectors.md','references/mugeda-api.md','assets/interaction-recipes.js','scripts/make_h5.py','scripts/probe_ref.py')
foreach ($relative in $files) {
  $target = Join-Path (Get-Location) $relative
  New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
  Copy-Item -LiteralPath (Join-Path $source $relative) -Destination $target -Force
}
```
- [ ] **Step 2: Verify hashes and syntax.** Compare SHA-256 for every source/destination pair and throw on mismatch. Run `python -m py_compile scripts/make_h5.py scripts/probe_ref.py` and `node --check assets/interaction-recipes.js`.
- [ ] **Step 3: Add failing generator characterization tests.**

```python
import importlib.util, tempfile, unittest
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def load_script(name):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
class MakeH5Tests(unittest.TestCase):
    def setUp(self): self.module = load_script("make_h5")
    def test_rounded_rect_generates_parseable_svg(self):
        data = {"project":"test", "stage":{"w":100,"h":80,"bg":"#FFFFFF"},
          "elements":[{"name":"button","type":"rect","rx":8,"x":0,"y":0,"w":80,"h":40,"z":1}]}
        with tempfile.TemporaryDirectory() as tmp:
            self.module.build(data, tmp)
            for path in Path(tmp).glob("*.svg"): ET.parse(path)
            for path in (Path(tmp)/"assets").glob("*.svg"): ET.parse(path)
    def test_nonpositive_dimensions_are_rejected(self):
        data = {"stage":{"w":100,"h":80},"elements":[{"name":"bad","type":"rect","w":0,"h":20}]}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "width|宽|w"):
                self.module.build(data, tmp)
```

The rounded-rectangle test should expose malformed `rx`; the dimension test should expose absent validation. If behavior differs, record actual evidence and target the observed defect.
- [ ] **Step 4: Add PNG round-trip coverage.** Generate a 3×2 RGBA buffer containing transparent/red/green/blue/white/black pixels, call `save_png`, then `load_png`, and assert exact dimensions and bytes.
- [ ] **Step 5: Confirm RED.** Run `python -m unittest tests.test_make_h5 tests.test_probe_ref -v`; record passing PNG coverage and concrete generator failures before editing implementation.
- [ ] **Step 6: Apply minimal fixes.** Emit `rx="{value:.1f}"`; before writing files use:

```python
width, height = float(el["w"]), float(el["h"])
if width <= 0 or height <= 0:
    raise ValueError(f"元素 {el.get('name', '?')} 的 w/h 必须大于 0")
```

Use validated values for rendering and do not refactor unrelated drawing functions.
- [ ] **Step 7: Verify GREEN and commit.** Rerun both tests, syntax checks, and `git diff --check`; then `git add SKILL.md references assets scripts tests` and `git commit -m "test: baseline and harden existing H5 asset tools"`.

---

### Task 2: Add the Canonical Project Model and Validation CLI

**Files:** Create `scripts/project_model.py`, `scripts/validate_project.py`, `assets/project.example.json`, `tests/test_validate_project.py`, `tests/fixtures/project-valid.json`, `tests/fixtures/project-legacy.json`; modify `scripts/make_h5.py`.

**Interfaces:**
- `normalize_project(data: dict) -> dict`: deep-copy canonicalization and legacy conversion.
- `validate_project(data: dict, external_assets: list|None = None) -> list[str]`: deterministic errors; empty means valid.
- `to_generator_spec(data: dict) -> dict`: convert either representation to the existing generator shape.
- CLI exit codes: 0 valid, 1 validation/IO failure, 2 argparse usage error.
- `make_h5.py` accepts both representations.

- [ ] **Step 1: Write failing normalization/validation tests.** Use a valid 320×480 canonical fixture with `schemaVersion="1.0"`, assets `[{"id":"star"}]`, one unique element referencing `star`, and an `objectExists` acceptance. Include:

```python
self.assertEqual(validate_project(valid), [])
self.assertTrue(any("width" in e or "宽" in e for e in validate_project(no_stage)))
self.assertTrue(any("unique" in e or "唯一" in e or "重复" in e for e in validate_project(duplicate_names)))
self.assertTrue(any("assetId" in e or "资产" in e for e in validate_project(missing_asset_ref)))
self.assertTrue(any("elementId" in e or "元素" in e for e in validate_project(missing_interaction_target)))
normalized = normalize_project(legacy)
self.assertEqual(normalized["stage"]["width"], 520)
self.assertEqual(normalized["elements"][0]["layout"]["left"], 7)
self.assertEqual(to_generator_spec(valid)["elements"][0]["name"], "star-icon")
```

Assert input is not mutated; reject boolean/non-finite geometry and unsupported schema majors. Validate actions against `setProperty`, `move`, `gotoAndPlay`, `gotoAndPause`, `gotoPage`, `nextPage`, `prevPage`, `show`, `hide`, `toggle`, `playMedia`, `pauseMedia`, `customScript`.
- [ ] **Step 2: Confirm RED.** Run `python -m unittest tests.test_validate_project -v`; observe missing-module import failure first.
- [ ] **Step 3: Implement normalization and complete validation.** Use these exact legacy conversions:

```python
canonical["project"] = {"name":str(legacy.get("project","H5 项目")),"goal":"","editUrl":None}
canonical["stage"] = {"width":legacy_stage["w"],"height":legacy_stage["h"],
                      "background":legacy_stage.get("bg","#FFFFFF"),"fps":legacy.get("fps",12)}
layout = {"left":element.get("x",0),"top":element.get("y",0),
          "width":element.get("w"),"height":element.get("h")}
```

Preserve drawing/style fields under `drawing` so conversion restores them. Assign IDs `element-1`, `element-2`, and default `objectExists` checks. Collect all errors in traversal order; check positive finite dimensions, finite coordinates, unique IDs/names, asset and interaction references, custom script paths, and acceptance types.
- [ ] **Step 4: Implement the CLI report.**

```python
report = {"ok":not errors,"path":str(path),"errors":errors,
 "summary":{"elements":len(elements),"assets":len(assets),
            "interactions":len(interactions),"acceptance":len(acceptance)}}
print(json.dumps(report,ensure_ascii=False,indent=2) if args.json else
      ("项目描述有效" if not errors else "\n".join(errors)))
```

Resolve `assetManifest` relative to the project; missing/malformed external manifests are errors. Never print non-JSON status in `--json` mode.
- [ ] **Step 5: Connect the generator.** At `make_h5.main`, load JSON, call `to_generator_spec`, and pass the result to existing `build`; direct `build` calls stay compatible. Add a canonical CLI test that parses every emitted SVG.
- [ ] **Step 6: Add template, verify, commit.** Use generic background/text/button content, not historical coordinates. Run `python scripts/validate_project.py assets/project.example.json --json`, Task 1–2 tests, then commit `feat: add reusable project manifest validation`.

---
### Task 3: Implement Asset Provenance and File Auditing

**Files:** Create `scripts/audit_assets.py`, `assets/asset-manifest.example.json`, `assets/example-assets/star.svg`, `tests/test_audit_assets.py`.

**Interfaces:**
- `audit_manifest(path: Path) -> dict`: return `ok`, `errors`, `warnings`, per-asset results; ordinary bad input does not raise.
- `read_image_size(path: Path) -> tuple[int,int]|None`: PNG/GIF/JPEG dimensions, otherwise `None`.
- CLI `python scripts/audit_assets.py MANIFEST [--json]`: 0 no errors, 1 audit/IO errors, 2 usage.

- [ ] **Step 1: Create failing self-contained tests.** Generate images using `probe_ref.save_png`; cover:

```python
self.assertTrue(audit_manifest(valid_path)["ok"])
for bad in (missing_file, empty_file, wrong_extension, hash_mismatch,
            absolute_path, escaping_relative_path):
    self.assertFalse(audit_manifest(bad)["ok"])
self.assertEqual(audit_manifest(png_path)["assets"][0]["width"], 3)
self.assertEqual(audit_manifest(png_path)["assets"][0]["height"], 2)
self.assertTrue(any("license" in w.lower() or "许可" in w
                    for w in audit_manifest(unknown_license)["warnings"]))
self.assertTrue(any("duplicate" in w.lower() or "重复" in w
                    for w in audit_manifest(duplicate_content)["warnings"]))
```

Unknown license and duplicate content are warnings; wrong supplied hashes are errors. Invoke `--json` with `subprocess.run`, parse stdout, and assert exit codes.
- [ ] **Step 2: Confirm RED.** Run `python -m unittest tests.test_audit_assets -v` and observe missing-module failure.
- [ ] **Step 3: Implement path/provenance/hash auditing.** Require unique `id`, supported `kind`, relative `localPath`, valid `origin`, and string `license`. Resolve paths with:

```python
root = manifest_path.resolve().parent
candidate = (root / local_path).resolve()
try: candidate.relative_to(root)
except ValueError: errors.append(f"{asset_id}: localPath 离开资产根目录")
```

Reject absolute/missing/empty files; use explicit kind-extension mappings; stream SHA-256; compare supplied hashes case-insensitively; include actual hashes in results. Web assets require `sourceUrl`; generated assets require creator/tool. Warn on unknown license and repeated hashes.
- [ ] **Step 4: Implement dimensions and reporting.** Parse PNG IHDR, GIF logical screen dimensions, and JPEG SOF markers with `struct`; return `None` for other formats. Compare declared dimensions when present. Keep stdout strictly JSON under `--json`; unexpected diagnostics go to stderr.
- [ ] **Step 5: Add valid example, verify, commit.** Use an original SVG star, `origin="generated"`, creator `mugeda-h5-automation`, license `CC0-1.0`, actual SHA-256, path `example-assets/star.svg`. Run the auditor with `--json`, all Python tests, then commit `feat: add local asset provenance auditing`.

---

### Task 4: Generalize the Runtime Template and Interaction Recipes

**Files:** Create `assets/stage-script-template.js`, `tests/js/runtime.test.cjs`, `references/runtime-scripting.md`; modify `assets/interaction-recipes.js`.

**Interfaces:**
- `bootMugedaRuntime(config)` handles already-ready and `renderready` startup.
- `createMugedaRuntime(api, config)` resolves names, applies layout, exposes `on`, `every`, `dispose`, then calls `config.init(scene,objects,runtime)`.
- `config={id,names,layout,init}`; layout rows are `{key,left,top,width,height}`.
- Recipes accept explicit elements/parameters and never auto-run historical logic.

- [ ] **Step 1: Write Node tests against fake Mugeda objects.** Use `node:test`, `assert/strict`, `fs`, `vm`; fake event maps and timers. Core test:

```javascript
test('resolves arbitrary names and applies size before position', () => {
  const order = [], hero = fakeObject('hero', order), scene = fakeScene({Hero:hero});
  const controller = createRuntime(scene, {id:'card', names:{hero:'Hero'},
    layout:[{key:'hero',left:12,top:20,width:100,height:50}],
    init(scene,objects,runtime){runtime.on(objects.hero,'click',()=>{objects.hero.alpha=1;});}});
  assert.deepEqual(order.slice(0,4), ['width','height','left','top']);
  hero.dispatch('click'); assert.equal(hero.alpha,1); controller.dispose();
});
```

Also test missing names prevent `init`, both startup modes, duplicate-runtime disposal, timer cleanup, and absence of `eval`/remote script loading.
- [ ] **Step 2: Confirm RED.** Run `node --test tests/js/runtime.test.cjs`; observe missing generic runtime functions.
- [ ] **Step 3: Implement ES5-compatible runtime.** Track listeners/timers; make disposal idempotent. Resolve every name before layout and return an inert controller after reporting all missing names. Set width, height, left, top in that order. Key instances by `config.id`; reinitialization disposes the previous controller. Retry missing API at 100 ms with a finite 100-attempt diagnostic limit; subscribe to `renderready` once when `api.scene` is absent. No fixed element names/coordinates.
- [ ] **Step 4: Extract interaction helpers.** Implement `clamp`, `fade`, `blink`, `makeDraggable`, `stepProperty`, `sequenceMatcher`, and `countTo` with explicit runtime/element arguments and cleanup through the supplied runtime. Historical executable logic moves to Task 6.
- [ ] **Step 5: Document runtime delivery.** Include API entries, alpha 0–1/radian rotation, listener cleanup, custom `init`, UTF-8 clipboard fallback, preview DOM event dispatch, and save/reload verification. Visible Ace text is not persistence evidence.
- [ ] **Step 6: Verify and commit.** Run `node --check` on both JS assets, Node tests, and all Python tests; commit `feat: generalize Mugeda runtime scripting`.

---

### Task 5: Rewrite the Skill as a Progressive General Workflow

**Files:** Modify `SKILL.md`, `references/asset-recipes.md`, `editor-selectors.md`, `mugeda-api.md`; create `references/project-workflow.md`, `project-manifest.md`, `asset-pipeline.md`, `editor-operations.md`, `troubleshooting.md`, `README.md`, `LICENSE`, `.gitignore`, `tests/test_skill_structure.py`.

**Interfaces:** `SKILL.md` routes to references; CLIs support documented canonical/legacy inputs; public files contain no local absolute paths/private IDs.

- [ ] **Step 1: Add failing structure/portability tests.** Standard-library tests parse frontmatter, require `name: mugeda-h5-automation` and `description` beginning `Use when`, resolve all relative Markdown links, and reject `粉车`, `蓝车`, `警示文字`, `A_STOP`, `B_STOP` in core `SKILL.md` and both generic JS assets. Scan public text for the local profile path and common token assignment patterns without printing matched values.
- [ ] **Step 2: Confirm RED.** Run `python -m unittest tests.test_skill_structure -v`; record missing references/README and fixed-case terms.
- [ ] **Step 3: Write concise core routing.** Route among new/reference/existing/batch/asset/runtime tasks; create and validate a project description before online edits; load asset, editor, runtime references only as needed; finish with preview, save, reload, verification, and explicit manual steps. Retain proven invariants: application browser, semantic refs, Canvas-only normalized clicks, whole-field entry, size-before-position, local iframe/CDP upload, double-click thumbnails, fresh snapshots, runtime readback, persistence checks. Treat selectors as version-sensitive fallbacks, not permanent API promises.
- [ ] **Step 4: Write detailed references with executable operations.**
  - `project-workflow.md`: seven state gates, inputs/outputs, stop rules, existing-work safety, delivery report.
  - `project-manifest.md`: all fields, legacy mapping, actions/acceptance, units, commands, complete generic JSON.
  - `asset-pipeline.md`: user/web/generated/existing sources, provenance, downloads, generation checklist, all four scripts, iframe import, unknown licenses.
  - `editor-operations.md`: new/open, stage, image/audio/video, naming/layers/layout, pages, timeline/keyframes, behaviors, links, preview, save/reload, failure gates.
  - `troubleshooting.md`: existing symptom table plus evidence and three-attempt stop rule.
  - `mugeda-api.md`: retain details, mark version-sensitive behavior, clarify `renderready`, `currentScene` fallback, preview DOM.
  - `asset-recipes.md`, `editor-selectors.md`: preserve useful content and link the canonical schema/browser adapter.
- [ ] **Step 5: Add public metadata.** README covers capabilities, architecture, install, both quickstarts, tests, login/script-paste limits, license risk, online-test disclaimer, and four researched repository links. Add MIT license (2026, `ZHS82855`). Ignore `__pycache__/`, `*.pyc`, `build/`, probe output, and OS metadata.
- [ ] **Step 6: Verify and commit.** Run `python <codex-home>/skills/.system/skill-creator/scripts/quick_validate.py .`, all tests and CLI examples; commit `docs: make Mugeda automation skill project-independent`.

---
### Task 6: Add Two Independent Examples and Public CI

**Files:** Create `examples/interactive-card/project.json`, `assets.json`, `assets/star.svg`, `stage-script.js`, `README.md`; create `examples/two-car-collision/project.json`, `spec.legacy.json`, `stage-script.js`, `README.md`; create `tests/test_examples.py`, `.github/workflows/test.yml`.

**Interfaces:** Both projects pass validation; applicable manifests pass audit; interactive-card is unrelated to the historical case; two-car proves compatibility without being core-loaded.

- [ ] **Step 1: Write failing integration tests.** For each `project.json`, invoke validator `--json`, assert return code 0 and `ok is True`; audit each manifest. Run `make_h5.py` on legacy and canonical inputs in separate temporary directories, parse all SVG, and `node --check` each example script.
- [ ] **Step 2: Confirm RED.** Run `python -m unittest tests.test_examples -v`; observe missing-file failures.
- [ ] **Step 3: Build interactive-card.** Use a 320×480 single page with background, generated star asset, title, and button. Click toggles a message through the generic runtime. Include source/license/hash metadata and acceptance for existence, layout, interaction change, and persistence intent. README distinguishes offline checks from Mugeda preview checks.
- [ ] **Step 4: Preserve two-car as example only.** Extract historical behavior into its script and provide canonical plus legacy inputs. Core templates never import it; README identifies it as a regression fixture.
- [ ] **Step 5: Add CI.** On push/pull request, use `actions/checkout@v4`, `actions/setup-python@v5` (Python 3.12), `actions/setup-node@v4` (Node 24); run unittest discovery, Node tests, JS checks, and both validators. CI needs no Mugeda credentials.
- [ ] **Step 6: Verify and commit.** Run all tests/example commands and commit `test: add reusable examples and CI`.

---

### Task 7: Run Release Verification and Synchronize the Local Skill

**Files:** Modify only files implicated by verified failures; synchronize the original skill directory without deleting unrelated files.

**Interfaces:** Record test/syntax/JSON/link/skill/hash evidence. Online verification remains explicitly unexecuted unless separately authorized and performed.

- [ ] **Step 1: Run the complete offline matrix.**

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
node --test tests/js/runtime.test.cjs
node --check assets/stage-script-template.js
node --check assets/interaction-recipes.js
python -m py_compile scripts/project_model.py scripts/validate_project.py scripts/audit_assets.py scripts/make_h5.py scripts/probe_ref.py
python <codex-home>/skills/.system/skill-creator/scripts/quick_validate.py .
git diff --check
```

Require exit 0, parse every JSON with `json.load`, inspect final diff/stat for personal data and scope regressions.
- [ ] **Step 2: Use verification-before-completion.** Read that skill, report unrun checks as unrun, debug failures with TDD, and rerun the entire matrix.
- [ ] **Step 3: Commit verified source.** Use a focused release-fix commit if needed and confirm `git status --short` is empty.
- [ ] **Step 4: Synchronize safely.** Resolve and verify exact source/target paths. Copy only `SKILL.md`, `README.md`, `LICENSE`, `references/`, `assets/`, `scripts/`, `examples/` using explicit `Copy-Item`; no mirror/delete/move. Preserve the imported baseline for recovery.
- [ ] **Step 5: Verify installed copy.** Compare all synchronized hashes, validate the target skill, and run copied validator/auditor examples. Report the installed path and do not claim automatic skill discovery reload in the current chat.

---

### Task 8: Create and Verify the Public GitHub Repository

**Files:** Remote repository only; no additional product scope.

**Interfaces:** URL `https://github.com/ZHS82855/mugeda-h5-automation`; default `main`; remote head equals the newly generated public root SHA, and its tree equals the verified source tree.

- [ ] **Step 1: Create the empty public repository.** Use GitHub connector: account `ZHS82855`, name `mugeda-h5-automation`, description `Agent-friendly Mugeda H5 project automation skill, asset tools, runtime helpers, and verified editor workflows`, `private=false`, `autoInit=false`.
- [ ] **Step 2: Scan the exact public diff.** Use available secret scanning on all changed text or an available local equivalent. Review `.gitignore`, examples, README, and Git metadata for paths, tokens, cookies, private URLs. Never upload ignored/untracked private artifacts.
- [ ] **Step 3: Rebuild and push only the public root.** The pre-fix candidate `9c64bff49c95c682aa04fea110b85d4c232fa67a` is stale. Immediately before release, the controller must recreate the same local `codex/mugeda-h5-public` branch as a new no-parent root commit from the verified source tree and record its new SHA. Add `origin=https://github.com/ZHS82855/mugeda-h5-automation.git`, then run exactly `git push -u origin codex/mugeda-h5-public:main`. Never push the internal `main` or `codex/mugeda-h5-automation` review branch. The final fix wave itself must not modify the old public branch or perform any remote mutation.
- [ ] **Step 4: Read back remote.** Retrieve default-branch README, `SKILL.md`, workflow, latest commit and tree via connector. Compare remote head with the freshly generated `git rev-parse codex/mugeda-h5-public` SHA and compare the complete remote tree with the verified source tree; confirm public visibility.
- [ ] **Step 5: Report actual deliverables/limits.** Give repository URL, installed path, test totals/commands, commit SHA, and explicitly state live UI testing was not part of this offline release unless separate evidence exists. Summarize manual login/CAPTCHA/script-paste requirements.

---

## Plan Self-Review

- **Spec coverage:** Tasks 2–3 implement project/assets; Tasks 4–5 runtime/editor/progressive docs; Task 6 examples/CI; Task 7 verification/install; Task 8 publication/readback.
- **Compatibility:** Task 1 imports all seven newly discovered current files; Task 2 adapts rather than breaks existing generator/probe input.
- **Type consistency:** Canonical dimensions are `width`/`height`; legacy are `w`/`h`. Canonical geometry is `layout`; `to_generator_spec` restores generator geometry. Project validation returns strings; asset audit returns a report; CLIs share exit codes 0/1/2.
- **Failure handling:** Implementation tasks begin with observed failing tests; release success requires fresh output.
- **Scope control:** No GUI, standalone Playwright client, other H5 platform, online account operation, or automatic work publication.
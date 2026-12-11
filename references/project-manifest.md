# 项目描述规范（canonical 与 legacy）

项目 JSON 描述目标、布局和验收意图，不是远程代码执行格式。当前 `validate_project.py` 强制检查 schema 主版本、舞台尺寸、元素/资产 ID 与名称、布局数值、资产和交互引用、action/acceptance 类型及自定义脚本路径；其他执行字段仍需执行者按本文补全并在线回读。不要把“校验通过”解释为“已自动创建作品”。

可直接校验的完整小例子见 [assets/project.example.json](../assets/project.example.json)，回归用 legacy 输入见 [tests/fixtures/project-legacy.json](../tests/fixtures/project-legacy.json)。

## 顶层字段

| 字段 | 类型 | 含义与要求 |
|---|---|---|
| `schemaVersion` | string | canonical 当前为 `1.0`；校验器接受主版本 1。缺少此字段会触发 legacy 归一化 |
| `project` | object | 项目元数据：`name`、`goal`、`editUrl`、`notes`；新建时 `editUrl=null` |
| `stage` | object | `width`、`height` 为有限正数；另有 `background`、`fps`、`adaptation` |
| `assetManifest` | string | 可选；相对项目 JSON 的外部资产清单路径。出现该字段时，文件必须可读且含 `assets` 数组 |
| `assets` | array | 内嵌资产引用，每项至少含唯一 `id`；完整 provenance 见 [asset-pipeline.md](asset-pipeline.md) |
| `elements` | array | 元素对象数组；`id` 与运行时 `name` 各自唯一 |
| `pages` | array | 可选页面意图：`id`、`name`、`startFrame`、`length`、`elements`（元素 ID 数组） |
| `animations` | array | 可选动画意图：`id`、`elementId`、`kind`、`property`、`startFrame`、`endFrame`、`keyframes`、`easing`、`loop` |
| `interactions` | array | 可选声明式交互，不执行任意 JSON 代码 |
| `acceptance` | array | 必需验收数组；每项含支持的 `type` 和解析目标/参数 |

`project`、`pages`、`animations` 的描述性子字段目前不会被 validator 全部强制验证，但工作流门 1–2 要求填写与实际任务有关的部分。`assetManifest` 的外部资产与 `assets` 内嵌资产共享同一 ID 命名空间，重复 ID 会失败。相对路径拒绝绝对路径；自定义脚本还拒绝 `..` 路径段。

## `project` 与 `stage`

- `project.name`：显示名称；`goal`：可验收目标；`editUrl`：用户授权的既有作品地址或 `null`；`notes`：范围、适配和限制。
- `stage.width`、`stage.height`：舞台像素，必须大于 0，不能是布尔值、NaN 或 Infinity。
- `stage.background`：CSS 颜色意图；`fps`：每秒帧数，legacy 缺省为 12；`adaptation`：适配方式说明。
- 作品级舞台尺寸通常作用于所有页面。既有作品以现场回读为准，不要用默认值覆盖未知尺寸。

## `elements`

| 字段 | 类型/取值 | 说明 |
|---|---|---|
| `id` | 非空唯一 string | 项目内部稳定引用，不依赖 UI 顺序 |
| `name` | 非空唯一 string | 木疙瘩中的实际运行时名称；脚本按它解析对象 |
| `type` | `image`/`text`/`shape`/`audio`/`video`/`symbol`/`group`/`other` | 当前支持的元素类型 |
| `assetId` | string | 可选；必须解析到内嵌或外部资产 ID |
| `pageId` | string | 可选；所属页面 ID。当前 validator 不强制页面引用，执行前须人工核对 |
| `layout` | object | 必含 `left`、`top`、`width`、`height` |
| `zIndex` | finite number | 可选相对层序意图；最终层级以编辑器回读为准 |
| `drawing` | object | 可选生成器字段，如 `bg`、`shape`、`type`、`d`、`points`、`text`、`fill`、`stroke`、`opacity` |
| `notes` | string | 可选编辑说明、视觉意图或限制 |

`layout` 还接受可选 `alpha`、`rotate`、`scaleX`、`scaleY`、`visible`。前四项由 validator 检查为有限数值；`visible` 是布尔执行意图。坐标是相对所属容器左上角的像素；元件/组内坐标不能直接当作主舞台坐标。

`drawing.opacity` 是生成器的 0–1 样式字段，不等同于 `layout.alpha` 的编辑器面板值。生成器字段与内置造型详见 [asset-recipes.md](asset-recipes.md)。

## 单位与坐标约定

| 数据 | 单位/起点 |
|---|---|
| 舞台与 `layout.left/top/width/height` | CSS/舞台像素；`left/top` 为容器左上角边界 |
| `layout.alpha`、运行时 `obj.alpha` | 0–1；IDE 属性面板为 0–100 |
| `layout.rotate`、运行时 `obj.rotate` | 弧度；IDE 旋转通常为度 |
| `scaleX`、`scaleY` | 倍率，1 为原尺寸 |
| `fps` | 帧/秒；脚本定时器间隔另用毫秒 |
| 帧位置 | manifest 中明确记录意图；运行时 `currentId` 是 0 基，常比 IDE 显示小 1，必须现场回读 |
| `pageIndex` 与运行时 `gotoPage` | 0 基；`pages[].startFrame/length` 是帧意图 |
| `zIndex` | 相对排序意图，不承诺等于平台内部持久化字段 |

尺寸变更可能围绕参考点影响位置，所以执行顺序固定为 width、height、left、top，再设置 alpha 等属性。`x/y` 在运行时表示参考点，不能与 `left/top` 混用。

## 页面与动画意图

`pages[]` 建议包含：

```json
{"id":"main","name":"Main","startFrame":0,"length":24,"elements":["background","button"]}
```

`animations[]` 建议包含：

```json
{
  "id":"reveal-hero", "elementId":"hero", "kind":"keyframe",
  "property":"alpha", "startFrame":0, "endFrame":12,
  "keyframes":[{"frame":0,"value":0},{"frame":12,"value":1}],
  "easing":"linear", "loop":false
}
```

这些字段描述 IDE 关键帧、预置动画或脚本实现的目标；当前 CLI 不会把它们自动转换为在线操作。执行时记录实际帧、属性和预览结果。

## `interactions` 与 actions

每个 interaction 使用：

- `id`：可选稳定标识；`elementId`：必需，指向触发元素。
- `event`：如 `click`、`dblclick`、`touchstart`；运行时使用前确认对象支持。
- `condition`：可选声明式条件，例如 `{"elementId":"title","property":"visible","equals":false}`；不是 JavaScript 字符串。
- `actions`：action 对象数组；也兼容单个 `action` 对象，归一化校验时视为一项数组。

| action `type` | 目标与参数字段 | 意图 |
|---|---|---|
| `setProperty` | `elementId`、`property`、`value` | 设置属性，单位遵循本文 |
| `move` | `elementId`、`left`、`top` | 设置位置；尺寸另按 size-before-position |
| `gotoAndPlay` / `gotoAndPause` | `frame` | 跳帧并播放/暂停 |
| `gotoPage` | `pageIndex` 或明确的 `pageId` 映射 | 跳到 0 基页面 |
| `nextPage` / `prevPage` | 无需目标；若提供 `elementId` 也必须有效 | 前后翻页 |
| `show` / `hide` / `toggle` | `elementId` | 控制 `visible` |
| `playMedia` / `pauseMedia` | `elementId` | 控制音频/视频，处理自动播放限制 |
| `customScript` | `path`，可附 `notes` | 引用经过人工审查的 UTF-8 相对脚本文件 |

`setProperty`、`move`、`show`、`hide`、`toggle`、`playMedia`、`pauseMedia` 必须提供有效 `elementId`。任何 action 一旦出现 `elementId`，validator 都会检查引用。`customScript.path` 必须是非空、安全相对路径；复杂条件应进入可审查脚本，而不是藏进 JSON 执行。

## `acceptance`

所有检查可用 `elementId` 引用内部 ID，或用 `name` 引用实际运行时名称；两者若出现都会校验。建议每项增加 `id` 和 `notes` 便于报告。

| `type` | 执行参数 | 通过证据 |
|---|---|---|
| `objectExists` | 至少一个 `elementId` 或 `name` | `scene.getObjectByName` 返回对象 |
| `propertyEquals` | 目标、`property`、`expected` | 预览运行时实际值等于预期，处理单位/浮点容差 |
| `layoutEquals` | 目标、`layout`（`left/top/width/height` 子集或全集） | 新预览中逐项 readback |
| `interactionChangesProperty` | `elementId` 为被检查对象，`triggerElementId` 为事件源（缺省同被检查对象），另有 `event`、`property`、`expected`，可含 `before` | 通过事件源的对象 DOM 派发事件后，被检查对象的真实属性达到预期 |
| `persistedAfterReload` | 目标及要复查的 `property`/`expected` 或关联检查说明 | 保存、重载、新预览后的同类 readback |

当前 validator 对这些类型的参数只执行通用目标与类型检查，不会替代运行时断言。执行报告必须记录实际值、单位和检查阶段，不能把未执行的 `persistedAfterReload` 标为通过。

## 完整通用 canonical JSON

下面同时展示顶层、项目、舞台、页面、元素、动画、交互和五类验收字段。`hero-asset` 由同目录的 `asset-manifest.json` 提供；先按 [asset-pipeline.md](asset-pipeline.md) 建立该清单和本地文件，再执行校验/审计。若使用内嵌资产，可删除 `assetManifest` 并向 `assets` 加入至少 `{"id":"hero-asset"}` 的条目。

```json
{
  "schemaVersion": "1.0",
  "project": {
    "name": "Generic interactive card",
    "goal": "Show a title when the action button is activated",
    "editUrl": null,
    "notes": "Generic example; replace all project-specific intent before editing."
  },
  "stage": {
    "width": 320,
    "height": 480,
    "background": "#F5F7FB",
    "fps": 12,
    "adaptation": "fixed-stage"
  },
  "assetManifest": "asset-manifest.json",
  "assets": [],
  "pages": [
    {
      "id": "main",
      "name": "Main",
      "startFrame": 0,
      "length": 24,
      "elements": ["background", "hero", "title", "button"]
    }
  ],
  "elements": [
    {
      "id": "background",
      "name": "Background",
      "type": "shape",
      "pageId": "main",
      "layout": {"left": 0, "top": 0, "width": 320, "height": 480},
      "zIndex": 1,
      "drawing": {"bg": true, "fill": "#F5F7FB"},
      "notes": "Full-stage background"
    },
    {
      "id": "hero",
      "name": "Hero",
      "type": "image",
      "assetId": "hero-asset",
      "pageId": "main",
      "layout": {
        "left": 80, "top": 64, "width": 160, "height": 160,
        "alpha": 1, "rotate": 0, "scaleX": 1, "scaleY": 1, "visible": true
      },
      "zIndex": 2,
      "drawing": {},
      "notes": "Coordinates are relative to the main stage."
    },
    {
      "id": "title",
      "name": "Title",
      "type": "text",
      "pageId": "main",
      "layout": {
        "left": 32, "top": 256, "width": 256, "height": 48,
        "alpha": 0, "rotate": 0, "scaleX": 1, "scaleY": 1, "visible": false
      },
      "zIndex": 3,
      "drawing": {"text": "Example title", "fill": "#1F2937", "size": 28},
      "notes": "Initially hidden; revealed by the action button."
    },
    {
      "id": "button",
      "name": "ActionButton",
      "type": "shape",
      "pageId": "main",
      "layout": {"left": 80, "top": 360, "width": 160, "height": 48},
      "zIndex": 4,
      "drawing": {"type": "rect", "rx": 12, "fill": "#3563E9"},
      "notes": "Use a native text child or accessible label when required."
    }
  ],
  "animations": [
    {
      "id": "reveal-hero",
      "elementId": "hero",
      "kind": "keyframe",
      "property": "alpha",
      "startFrame": 0,
      "endFrame": 12,
      "keyframes": [{"frame": 0, "value": 0}, {"frame": 12, "value": 1}],
      "easing": "linear",
      "loop": false
    }
  ],
  "interactions": [
    {
      "id": "show-title",
      "elementId": "button",
      "event": "click",
      "condition": {"elementId": "title", "property": "visible", "equals": false},
      "actions": [
        {"type": "show", "elementId": "title"},
        {"type": "setProperty", "elementId": "title", "property": "alpha", "value": 1}
      ]
    }
  ],
  "acceptance": [
    {"id": "hero-exists", "type": "objectExists", "elementId": "hero"},
    {
      "id": "hero-layout", "type": "layoutEquals", "elementId": "hero",
      "layout": {"left": 80, "top": 64, "width": 160, "height": 160}
    },
    {
      "id": "background-opaque", "type": "propertyEquals", "elementId": "background",
      "property": "alpha", "expected": 1
    },
    {
      "id": "click-reveals-title", "type": "interactionChangesProperty",
      "elementId": "title", "name": "Title", "triggerElementId": "button",
      "event": "click", "property": "visible", "expected": true,
      "notes": "Read Title.visible after dispatching the button DOM event."
    },
    {
      "id": "button-position-persists", "type": "persistedAfterReload",
      "elementId": "button", "property": "left", "expected": 80
    }
  ]
}
```

注意：本文约定 `interactionChangesProperty.elementId` 指向被检查对象，`triggerElementId` 指向派发事件的触发源；未提供触发源时二者相同。当前轻量 validator 只检查 `elementId`/`name`，不会自动执行 `triggerElementId` 或验收参数；浏览器适配器必须按此约定实现并记录两个对象的实际身份。

## legacy 映射

缺少 `schemaVersion` 的输入会在内存中转换为 canonical，不修改原对象。映射如下：

| legacy | canonical | 细节 |
|---|---|---|
| `project` 字符串 | `project.name` | `goal=""`、`editUrl=null` |
| `stage.w` / `stage.h` / `stage.bg` | `stage.width` / `height` / `background` | 背景缺省 `#FFFFFF` |
| 顶层 `fps` | `stage.fps` | 缺省 12 |
| 顶层 `assets` / `interactions` | 同名字段 | 深拷贝 |
| 元素序号 | `id=element-N` | 从 1 开始 |
| `name` | `name` | 缺省 `元素N` |
| `x` / `y` | `layout.left` / `top` | 各缺省 0 |
| `w` / `h` | `layout.width` / `height` | 保留原值；有效 canonical 仍要求正数 |
| `z` | `zIndex` | 缺省元素序号 |
| `assetId` / `pageId` | 同名字段 | 仅在存在时复制 |
| 其他元素字段 | `drawing` | 保留 `shape`、`fill`、`text`、`opacity`、`flip` 等 |
| 缺少 `acceptance` | 每元素一个 `objectExists` | 引用生成的 `element-N` |
| `pages` / `animations` / `assetManifest` | 同名字段 | 仅在存在时复制 |

legacy 类型推断顺序：有 `text` 则为 `text`；有 `shape`/`d`/`points`/`bg` 则为 `shape`；已声明的 canonical 类型保留；`rect`/`circle`/`ellipse`/`line` 转为 `shape`；否则为 `other`。`type` 同时可能曾是生成器图形类型，原始值仍保存在 `drawing.type`。

传给 `make_h5.py` 时，适配器再把 canonical 转回生成器形状。未提供布局宽高时生成器有舞台尺寸 fallback，未提供舞台时生成器有 520×300 fallback；这些 fallback 不会让缺失/无效几何通过项目 validator。正式在线工作应先补齐实际尺寸，不依赖默认值。

## 命令与退出状态

在技能根目录运行：

```bash
# canonical 或 legacy 结构、引用校验；--json 输出单个 JSON 报告
python scripts/validate_project.py path/to/project.json --json

# 本地资产、来源、哈希与图片尺寸审计
python scripts/audit_assets.py path/to/asset-manifest.json --json

# canonical 或 legacy → 本地 SVG/参数表/preview.svg，不操作在线作品
python scripts/make_h5.py path/to/project.json -o build/project

# PNG 参考图 → legacy 草稿、量取表，可选透明 PNG 抠图
python scripts/probe_ref.py path/to/reference.png --stage 320x480 --crop -o build/reference
```

validator 和 auditor 通常以 0 表示通过、1 表示读取/结构/审计失败、2 表示命令行用法错误。auditor 的未知许可和重复内容是 warning，不改变 `ok`；`--json` 模式 stdout 只包含 JSON，包括用法错误报告。`probe_ref.py` 的更多容差、连通域和裁剪参数以其 `--help` 为准。

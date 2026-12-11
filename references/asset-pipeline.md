# 素材管线：来源、provenance、离线检查与导入

目标是把素材变成项目工作区内可审查、可定位、可审计的本地文件，再导入木疙瘩。四个 Python 脚本只使用标准库；它们不会联网搜索、静默下载依赖、自动获取授权或直接操作在线作品。

## 1. 来源与授权顺序

优先级：用户提供且确认可用 → 明确授权/许可清楚的公开素材 → 自行生成 → 既有作品内复用。任何来源都不能绕过登录墙、付费、验证码或访问控制。

| `origin` | 典型输入 | 必须记录 | 特别风险 |
|---|---|---|---|
| `user` | 用户文件、截图、品牌包 | 原文件名、作者/提供方、用户授权说明、转换记录 | 用户提供不自动等于可公开或再许可 |
| `web` | 用户 URL、公开检索结果 | 结果页与文件 `sourceUrl`、作者、license/licenseUrl、下载日期、署名 | 搜索结果可看不等于可复用；不热链、不提交签名 URL |
| `generated` | AI 生图/音频/视频、程序生成 SVG | `creator` 或 `tool`、提示词/配方摘要、生成日期、检查与修改记录 | 不虚构作者、版权或许可；检查文字、主体和透明通道 |
| `existing-project` | 已授权作品中的图像、媒体、元件 | 私有来源记录、导出/复用方式、许可与影响范围 | 公开报告隐藏真实作品 ID；共享资源修改可能影响其他作品 |

无法确定许可时写 `license="unknown"` 并保留证据。它可以在私有草稿中进入待审查清单，但不能被描述为“可商用”“CC0”或“无版权”；公开/商业发布前必须由用户确认使用权或替换素材。

## 2. 资产清单与 provenance

清单顶层是 `schemaVersion`（当前 `1.0`）和 `assets` 数组。每项使用以下字段：

| 字段 | 内容 |
|---|---|
| `id` | 非空唯一 ID，供项目元素 `assetId` 引用 |
| `kind` | `image`、`audio`、`video`、`font`、`other` |
| `localPath` | 相对清单所在目录的安全路径；拒绝绝对路径和 `..` 逃逸 |
| `origin` | 上表四种来源之一 |
| `sourceUrl` | web 资产必填的文件来源；其他来源可省略或为 `null`。签名 URL 仅临时私有使用，不进入公开文件 |
| `creator` | 已知作者、提供方或生成方；generated 可用它满足来源要求 |
| `tool` | 生成/转换工具；generated 可用它替代 creator 满足最低检查 |
| `license` | 许可证/授权说明字符串；未知用 `unknown` |
| `licenseUrl` | 许可证据链接；可省略或为 `null` |
| `attribution` | 需要展示的署名文本 |
| `mediaType` | 实际 MIME 类型，如 `image/png` |
| `width`、`height` | 适用时为正整数；PNG/GIF/JPEG 会与文件实际尺寸核对 |
| `sha256` | 固定版本的 64 位十六进制哈希；初次收集可省略，审计后回填报告中的实际值 |
| `notes` | 结果页、提示词摘要、裁剪/转换、使用限制和人工复核结论 |

`web` 没有 `sourceUrl`、generated 没有 creator/tool、ID 重复、路径/类型/文件/哈希错误都会失败。未知许可和重复内容是 warning。可运行的清单与本地 SVG 见 [asset-manifest.example.json](../assets/asset-manifest.example.json)。

建议目录：

```text
project-work/
├── project.json
├── asset-manifest.json
├── media/                 # 实际本地素材
├── generated/             # 生成检查预览（可选）
└── reports/               # 私有 JSON 审计与验证报告
```

## 3. 下载、生成与本地转换

### 公开网络下载

1. 保存素材结果页和直接文件来源，核对作者、许可、署名与使用场景；不绕过访问控制。
2. 用当前浏览器/下载能力把文件保存到项目目录，文件名使用稳定 ID 或序号，不使用远程热链导入。
3. 下载后检查实际文件类型、大小和内容，不能只相信 URL 后缀。公开清单删除签名查询参数和任何凭据。
4. 计算哈希并运行 auditor。需要裁剪、去底或转码时，在 notes 记录输入、工具、参数和输出。

### AI/程序生成检查清单

- 内容与需求一致，主体完整，视角、风格、颜色、方向正确。
- 需要透明背景时，检查真实 alpha 通道，而不是白色/灰色画布上的“看起来透明”。
- 裁到合理外接框，避免大量透明边影响布局；保留必要安全边距。
- 输出尺寸与显示意图匹配；不要无意义地生成超大文件再缩放。
- 图中文字逐字检查；需要可编辑文案时优先木疙瘩原生文本。
- 图像无多余物体、水印、签名、伪 logo；音频/视频检查时长、编码、音画和空白段。
- 记录工具、提示词摘要与失败/重生原因；不虚构许可。不合格就重生成或明确转人工，不把有缺陷素材导入。

### 本地转换

先用现有工具探测格式、alpha、尺寸和编码。若必须安装软件，先向用户说明用途、预计占用、安装范围以及任务后保留还是卸载；不得静默安装。auditor 只直接读取 PNG/GIF/JPEG 尺寸，其他格式显示未检测不等于伪造通过。

## 4. 四个脚本

### `validate_project.py`：先验证项目描述

```bash
python scripts/validate_project.py path/to/project.json --json
```

支持 canonical 与 legacy，读取可选外部 `assetManifest`，检查结构、ID/名称、几何与引用。退出 0 才进入在线编辑。此命令不检查每个本地资产文件，文件检查交给 auditor。

### `audit_assets.py`：审计本地文件与来源

```bash
python scripts/audit_assets.py path/to/asset-manifest.json --json
python scripts/audit_assets.py assets/asset-manifest.example.json --json
```

检查路径逃逸、缺失/空文件、kind 与扩展名、SHA-256、重复内容、web/generated 来源和声明尺寸。`--json` 的 stdout 是单个 JSON 文档；退出码为 0（通过，可有 warning）、1（审计失败）、2（用法错误，JSON 模式仍输出 JSON）。

### `make_h5.py`：生成 SVG、摆位表和预览

```bash
python scripts/make_h5.py path/to/project.json -o build/project
```

canonical 会先经适配器转换为生成器形状，legacy 可直接使用。输出 `assets/`、`spec.md`、`preview.svg`。先检查 preview，再进入编辑器。它适合色块、基础几何、路径和简单内置造型，不是任意图片转换器，也不上传素材。

### `probe_ref.py`：从 PNG 参考图提取草稿

```bash
python scripts/probe_ref.py path/to/reference.png --stage 320x480 --crop -o build/reference
```

输出 `spec.draft.json`、`ref.md`，使用 `--crop` 时另输出透明 PNG。`--tol`、`--min-area`、`--step`、`--gap`、`--pad`、`--no-merge` 控制检测；以 `probe_ref.py --help` 和实际预览为准。连通区域不等于语义元素，结果必须复核并转成准确的项目描述，不能直接当成在线完成。

## 5. iframe 内导入与入舞台

先阅读 [editor-operations.md](editor-operations.md) 的浏览器适配器约束。选择器仅是 [editor-selectors.md](editor-selectors.md) 中的版本敏感 fallback。

1. 确认已登录、目标作品正确，项目与资产审计已通过；将本地文件路径解析给上传适配器。
2. 通过语义菜单选择对应的图片/声音/视频导入。编辑器和 file input 常位于 `/client/ha.html` iframe 内，顶层普通上传可能找不到。
3. 用 `evaluate` 在同一编辑器 iframe 中定位 file input，再由 `getRemoteObject` 获取对象；通过 `setFileInputFiles`（CDP 或等价能力）设置**本地文件**。
4. 在该 iframe 的 `contentWindow` 中构造并派发 `Event("change", {bubbles:true})`，等待素材库异步刷新。
5. fresh snapshot 确认缩略图文件名与数量；若“添加”按钮无反应，双击目标缩略图加入舞台。不要用远程 URL 或桌面文件对话框代替本地 iframe 上传。
6. 每个元素入舞台后确认选中对象，再命名、设置尺寸/位置和层级。导入成功与入舞台成功是两个不同证据。

如果适配器没有 remote object/file input 能力，把它列为人工上传步骤；不能声称已上传。三次失败按 [troubleshooting.md](troubleshooting.md) 停止。

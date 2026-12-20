# mugeda-h5-automation

面向编码智能体的通用木疙瘩（Mugeda）H5 项目工作流、项目描述规范、离线素材工具和运行时 helpers。核心入口不绑定固定课件、元素名、坐标或作品 ID；浏览器细节按任务渐进加载。

> **验证状态（2026-12-20）：已通过真实在线端到端验证。** 在真实木疙瘩账号中完成“素材上传 → 对象创建与布局 → 舞台脚本 → 预览交互 → 保存 → 重载 → 新预览验收”全链路：2 张本地素材上传成功、6 个对象持久化、5/5 验收项通过（对象存在性、坐标、点击后文本变化、点击后旋转、重载后持久化）。在线实测的关键路径见 `references/editor-operations.md` 第 10 节（含 `saveWork` 静默保存与 `saveDocument` 的差异）。选择器和内部 API 仍是版本敏感线索；真实账号信息与作品 ID 不进入本公开仓库。

## 能力

- 从需求、截图/参考资料或既有作品盘点生成 canonical 项目描述，并兼容 legacy 输入。
- 用七道状态门管理需求、描述、素材、编辑、预览、保存重载和交付。
- 记录 user/web/generated/existing-project 素材来源，检查路径、类型、SHA-256、重复内容和基础图片尺寸。
- 生成简单 SVG 素材、摆位表与预览，或从 PNG 参考图提取可复核草稿。
- 通过应用内浏览器适配器描述新建/打开、批量布局、页面、媒体、时间轴、行为和链接操作。
- 提供通用 Mugeda runtime 启动守卫、资源清理和七个显式交互 helpers。
- 用预览运行时 readback 与保存后重载复查区分“已操作”和“已持久化”。

本项目不控制其他 H5 平台，不绕过登录/验证码/付费/访问控制，不自动发布作品，也不提供保证写入 Ace 脚本编辑器的接口。

## 架构

```text
SKILL.md                       # 简洁路由与不可省略的在线安全约束
references/
  project-workflow.md          # 七道状态门、既有作品安全、交付
  project-manifest.md          # canonical 全字段、legacy 映射、单位、验收
  asset-pipeline.md            # provenance、下载/生成、四个脚本、iframe 导入
  editor-operations.md         # 逻辑浏览器适配器与编辑操作
  runtime-scripting.md         # 通用 runtime 入口、helpers、脚本投递
  mugeda-api.md                # 版本敏感运行时技术笔记
  editor-selectors.md          # 版本敏感 DOM fallback
  asset-recipes.md             # 本地生成器配方
  troubleshooting.md           # 症状、证据与三次尝试停止规则
assets/                       # 通用项目/资产示例与 JavaScript helpers
scripts/                      # 仅标准库的 Python CLI
tests/                        # Python unittest 与 Node 内置测试
```

项目 JSON 是规划和验收接口，不是自动执行所有 UI 操作的引擎。浏览器层使用 `navigate`、`snapshot`、`find`、`evaluate`、`setFileInputFiles` 等逻辑能力，由宿主映射到实际工具。

## 安装

要求：

- Python 3.12（项目 CLI 只使用标准库，无需 `pip install`）。
- Node.js 20 或更新版本，仅用于 JavaScript 测试和 syntax check；浏览器 helpers 不需要 npm 包。
- 在线任务另需支持应用内浏览器、iframe 和本地文件上传的宿主适配器。

获取源码：

```bash
git clone https://github.com/ZHS82855/mugeda-h5-automation.git
cd mugeda-h5-automation
```

作为 Codex skill 安装时，把**整个目录**复制到 `$CODEX_HOME/skills/mugeda-h5-automation`；未设置 `CODEX_HOME` 时使用 `~/.codex/skills/mugeda-h5-automation`。保留 `references/`、`assets/` 和 `scripts/` 的相对结构，不要只复制 `SKILL.md`。

## Quickstart：canonical

在仓库根目录执行：

```bash
python scripts/validate_project.py assets/project.example.json --json
python scripts/audit_assets.py assets/asset-manifest.example.json --json
python scripts/make_h5.py assets/project.example.json -o build/canonical
```

前两条输出可解析 JSON；成功退出码为 0。第三条只在本地生成 `assets/`、`spec.md` 和 `preview.svg`，不会操作木疙瘩账号。字段、actions、acceptance 和完整通用 JSON 见 [project-manifest.md](references/project-manifest.md)。

## Quickstart：legacy

```bash
python scripts/validate_project.py tests/fixtures/project-legacy.json --json
python scripts/make_h5.py tests/fixtures/project-legacy.json -o build/legacy
```

legacy 的 `stage.w/h/bg`、顶层 `fps`、元素 `x/y/w/h/z` 会在内存中适配为 canonical；原文件不被改写。已有项目可使用 `project.json` 和 `asset-manifest.json`，先用 validator/auditor 验证，再按 [项目状态门](references/project-workflow.md) 进入在线编辑。

PNG 参考资料可另行运行：

```bash
python scripts/probe_ref.py path/to/reference.png --stage 320x480 --crop -o build/reference
```

检测结果是草稿；连通区域、文字和裁剪边界必须人工/视觉复核。

## 测试与离线验证

```bash
python -m unittest discover -s tests -p "test_*.py" -v
node --test tests/js/runtime.test.cjs
node --check assets/stage-script-template.js
node --check assets/interaction-recipes.js
python -m py_compile scripts/project_model.py scripts/validate_project.py scripts/audit_assets.py scripts/make_h5.py scripts/probe_ref.py
python path/to/skill-creator/scripts/quick_validate.py .
git diff --check
```

结构测试检查 frontmatter、公开 Markdown 相对链接、通用入口的案例隔离和常见敏感文本。完整 Python 测试覆盖 validator、auditor、生成器与参考图 PNG 处理；Node 测试覆盖 runtime 和显式 recipes。所有测试都不需要 Mugeda 凭据，也不证明在线 UI 或保存成功。

## 在线操作与人工限制

- 在线创建/修改前必须创建并验证项目描述；既有作品先盘点基线并优先使用副本/版本。
- 用户需在应用内浏览器自行完成登录、验证码和权限确认。工具不得读取或填写密码、Cookie 或 Token。
- 普通 UI 优先语义 refs；归一化坐标只用于 Canvas。文件输入位于 iframe 时，使用本地文件和 remote object/CDP 上传。
- 没有已验证脚本写入接口时，投递流程为 UTF-8 文件 → 剪贴板 → **用户人工粘贴** → 关闭窗口 → 保存。Ace 中可见文本不是持久化证据。
- 完成顺序是 preview → save → reload → 新预览 verification。未完成重载 readback 时，只能报告离线结果或在线阻塞。
- 同一在线操作第三次仍失败即停止并请求人工接管；发布、公开分享和二维码生成需要单独授权。

## 素材许可与隐私风险

`license="unknown"` 会产生 warning，不代表可商用或可公开。网络素材记录结果页、文件来源、作者、许可和署名；AI 素材记录工具与提示词摘要，不虚构作者/许可证。公开或商业使用前由用户确认未知许可。

公开文件不得包含本机绝对路径、账号信息、真实作品 ID、签名 URL、Cookie/Token、私人 URL 或未授权素材。真实项目证据保存在受控的私有交付位置，公开报告只保留脱敏结论。

## 相关调研参考

以下链接是调研时发现的相关项目，**不是本项目的依赖，也不是本项目已验证的端到端方案**：

- [HaiXi2912/Mugeda-Toools](https://github.com/HaiXi2912/Mugeda-Toools)：素材导入、格式处理与快捷操作方向的规划；调研时主要是 README 和许可证。
- [jooovoa/my-mugeda-tools](https://github.com/jooovoa/my-mugeda-tools)：针对特定作品的运行时脚本，不控制编辑器。
- [type-writer/Mugeda](https://github.com/type-writer/Mugeda)：使用经验与问题记录，不是通用自动化工具。
- [mahavira/poetry2](https://github.com/mahavira/poetry2)：包含 `Mugeda.currentAni` 的运行时使用示例，不负责项目制作流程。

## 许可证

代码与文档采用 [MIT License](LICENSE)。第三方素材仍适用其各自许可；仓库许可证不替代素材授权。

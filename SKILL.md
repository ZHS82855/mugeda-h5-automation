---
name: mugeda-h5-automation
description: Use when creating, modifying, batch-editing, preparing assets for, or verifying a Mugeda (木疙瘩) H5 project through an application browser; not for other H5 platforms.
---

# Mugeda H5 通用自动化

把需求、参考资料或既有作品转换为可验证的项目描述，再按需完成素材、编辑、运行时和交付任务。核心流程不绑定任何固定作品、元素名或布局。

## 按需路由

| 当前任务 | 读取 |
|---|---|
| 从零新建、按截图/课件/网页等参考资料制作 | [项目状态门](references/project-workflow.md) + [项目描述规范](references/project-manifest.md) |
| 修改既有作品 | 上述两份，并执行“既有作品安全”流程 |
| 批量命名、布局、属性或行为修改 | 上述两份 + [编辑器操作](references/editor-operations.md) |
| 搜索、下载、生成、转换、审计或导入素材 | [素材管线](references/asset-pipeline.md)；需要生成配方时再读 [素材配方](references/asset-recipes.md) |
| 新建/打开、舞台、页面、媒体、时间轴、行为、链接 | [编辑器操作](references/editor-operations.md) |
| 舞台脚本、对象事件、运行时回读 | [运行时脚本](references/runtime-scripting.md) + [Mugeda API](references/mugeda-api.md) |
| 语义操作失效或需要历史 DOM 线索 | [版本敏感选择器](references/editor-selectors.md) |
| 失败诊断 | [排错与停止规则](references/troubleshooting.md) |

只加载当前模式所需 references；不要把所有文档一次性注入上下文。

## 在线修改前的门槛

1. 在项目工作目录新建或更新 `project.json`，明确目标、舞台、页面、元素、资产引用、交互和验收项。既有作品先盘点并记录基线，不得跳过描述直接改。
2. 从技能根目录运行 `python scripts/validate_project.py path/to/project.json --json`。只有退出码为 0 且 `ok=true` 才能进入在线编辑。
3. 有本地素材时，再按素材管线运行审计。缺失文件、哈希错误、未披露许可风险或目标作品不明确都属于阻塞。
4. 登录、验证码、权限确认和没有可靠写入接口时的脚本粘贴由用户接管；不读取凭据，不把可见的 Ace 文本当作已保存证据。

## 可靠操作不变量

- 使用**应用内浏览器**及当前环境适配器；普通 UI 优先语义 refs，不使用桌面鼠标代替。编辑器菜单和舞台可能位于 iframe 中，先确认上下文。
- **只有 Canvas 舞台点选**可使用基于最新边界的归一化坐标。每次布局、滚动或缩放后获取 fresh snapshot/screenshot，不复用旧 refs。
- 数值与文本采用聚焦、全选、**整字段输入**、提交和回读；不要逐字符模拟编辑器可能截获的按键。
- 属性按 **width → height → left/top → alpha** 设置，即 size-before-position；名称和层级也要回读。
- 上传使用本地文件。文件输入位于 iframe 时，通过适配器的 remote object/CDP 设置文件并派发 `change`；素材“添加”无效时双击对应缩略图。
- 选择器和菜单文案仅是[版本敏感 fallback](references/editor-selectors.md)，不是永久 API；先语义定位，再按现场快照调整。
- 预览通过 `Mugeda.currentAni` 和对象 `dom` 做运行时事件派发/readback。每个编辑批次与验收项都保存实际值，不凭截图或离线 fake 推断在线成功。
- 同一在线操作第三次仍失败即停止该操作并请求人工接管；详见[排错](references/troubleshooting.md)。

## 收尾顺序

先完成预览和验收，再 **preview → save → reload → 新预览 verification**。只有重载后的对象、属性、交互和脚本仍存在，才能声明持久化通过。最终报告列出作品位置、项目文件、素材审计、验证证据、未测项，以及用户必须执行的具体人工步骤；不得自动发布作品。

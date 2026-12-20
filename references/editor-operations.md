# 编辑器操作：适配器、编辑批次与持久化

本文定义逻辑浏览器能力，不要求存在某个特定 Python 对象。实际工具名称由宿主环境映射；无法映射的能力必须降级为明确人工步骤。所有 DOM 选择器都是版本敏感 fallback，详见 [editor-selectors.md](editor-selectors.md)。

## 1. 浏览器适配器与现场证据

先确认应用内浏览器能提供所需能力：

- 导航/状态：`navigate`、`waitForLoad`、`snapshot`、`reload`。
- 语义操作：`find`、`click`、`doubleClick`、`setText`、`pressKey`、`scroll`。
- 舞台与脚本：`clickCanvas`、`evaluate`、`getRemoteObject`、`setFileInputFiles`。
- 素材/人工协作：`uploadGeneratedFile`、`clipboardWrite`。
- 验证：`previewReadback`，或通过 `evaluate` 读取预览运行时。

普通 UI 优先 fresh snapshot 中的语义 refs。归一化坐标只用于 Canvas 点选，坐标根据最新 canvas bounding rect、缩放与适配器坐标系计算；每次滚动、缩放、布局变化后重新测量。不得用桌面鼠标控制替代应用内浏览器。

每次操作保留：目标、操作、fresh snapshot/screenshot 引用、输入值、回读值和结果。DOM refs 可能重排，不跨布局操作复用。登录失效、验证码或权限提示交给用户，不读取或填写凭据。

## 2. 新建或打开

### 新建

1. 先通过 [project-workflow.md](project-workflow.md) 门 1–3，不能在线边做边猜项目描述。
2. 在应用内浏览器打开 `https://www.mugeda.com/animation/new?ui=pro&selectsize=1`，等待加载并 fresh snapshot。
3. 用语义字段设置宽、高；数值采用聚焦 → 全选 → 整字段输入 → Tab/确认 → 回读。历史 `input.w70` 顺序只作 fallback。
4. 创建后确认编辑页、作品标题和舞台属性。URL 中的真实作品 ID 仅写入私有记录，不进入公开示例或报告。

### 打开既有作品

1. 使用用户提供的编辑 URL，核对账号、标题和目标；优先创建作品版本或副本。
2. 盘点页面、元素、素材、时间轴、行为和脚本，保存基线预览/属性，再执行最小变更清单。
3. 不删除、覆盖或批量修改范围外对象；发现意外 diff 立即停止。完整安全规则见 [project-workflow.md](project-workflow.md)。

## 3. 舞台、元素选择、命名与布局

1. 从项目描述读取当前页面、元素 ID/name 和 layout。舞台 Canvas 中的对象不在编辑器 DOM 内，不要用普通 DOM find 代替点选。
2. 需要 Canvas 点选时用最新截图和归一化坐标；层叠对象选中后立即读取名称和宽/高/左/上，与描述交叉确认。
3. 命名使用整字段输入并提交，fresh snapshot 确认“名称”已是新值；运行时脚本依赖唯一名称。
4. 按 **宽 → 高 → 左 → 上 → 透明度/旋转/缩放** 设置。每字段都执行全选、整体输入、提交、回读；不要逐字符发送可能被当作快捷键的按键。
5. 透明度面板为 0–100，运行时 `alpha` 为 0–1；面板旋转通常为度，运行时 `rotate` 为弧度。
6. 通过“上移/下移图层”等语义菜单调整层级，并回读顺序/截图。`zIndex` 是意图，不是保证写入的平台字段。
7. 元件或组内编辑后，确认当前 scene 和坐标容器；子元素 left/top 相对父容器，退出上下文后重新 snapshot。

**失败门：** 选中对象或名称不能确认时，不继续写属性。字段回读不等于预期即失败，不以截图中“看起来差不多”代替。

## 4. 图片、音频与视频

### 图片

1. 按 [asset-pipeline.md](asset-pipeline.md) 检查文件、许可、尺寸和透明通道。
2. 通过导入菜单打开素材库；iframe file input 使用 remote object/CDP `setFileInputFiles` 设置本地文件，并在同一 window 派发 `change`。
3. 等待异步缩略图，fresh snapshot 核对文件名。添加按钮失效时双击缩略图；序列帧选项仅在明确制作逐帧动画时启用。
4. 入舞台后命名并按 size-before-position 设置布局。SVG 中文字不渲染时，改用原生文本或经审查的路径/位图。

### 音频/视频

1. 本地检查格式、编码、时长和内容；平台支持的导入格式以当前菜单为准，历史 MP3/MP4 线索不是永久承诺。
2. 使用对应声音/视频导入入口和本地 iframe 上传路径，回读素材与舞台对象。
3. 配置播放、暂停、循环、音量或链接行为时逐项回读。预览中用 `obj.audio`/`obj.video` 和实际状态验证。
4. 浏览器可能阻止自动播放或声音；记录是否需要用户首次点击。不能把自动播放失败误判为文件不存在，也不能绕过浏览器策略。

**失败门：** 文件未出现在素材库、对象未入舞台、媒体格式不受支持或播放状态无法回读时，不进入“媒体验收通过”。

## 5. 页面

1. 在页面列表通过语义“新增/+”创建页面，设置唯一名称并回读。
2. 舞台尺寸通常是作品级；不要为单页错误修改全局尺寸。
3. 为页面元素填写正确 `pageId`，新增/切换页面后 fresh snapshot，核对当前页面与帧范围。
4. 用行为或运行时 `gotoPage`/`nextPage`/`prevPage` 实现切页。页面索引为 0 基，实际 `currentPageIndex` 必须预览回读。
5. 验证每页对象存在、公共元素、进入/离开行为和链接；既有作品同时复查未修改页面。

**失败门：** 当前页面不明、页码/帧范围不一致或切页影响范围外页面时停止保存验收。

## 6. 时间轴与关键帧

1. 选择已确认名称的元素，在时间轴定位目标帧；通过现场 UI 确认 IDE 帧号与运行时 0 基帧号差异。
2. 使用语义菜单插入帧/关键帧，设置该帧属性。历史快捷键 F5/F6 和菜单文案仅为线索，先 snapshot。
3. 需要补间时，明确起止关键帧、属性、缓动和循环；预置动画、变形动画和脚本动画不要重复控制同一属性。
4. 预览后用 `scene.currentId`、`currentDecimalId`、`playing`、`pages` 或命名帧回读；程序动画需清理 enterframe/listener/timer。
5. 多页项目确认关键帧落在目标页范围内。尺寸关键帧也遵循先尺寸后位置，避免参考点造成偏移。

**失败门：** 关键帧对象、帧号或动画属性无法确认时，不继续批量复制；先修正一个最小样例。

## 7. 行为、链接与舞台脚本

### 行为面板

适合简单的“事件 → 动作”。选择触发源，打开动作/编辑行为，逐项确认事件、行为类别、目标、属性和参数。目标名称必须唯一，避免同名误选。保存面板后 fresh snapshot，并在预览中通过真实 DOM 事件验证。条件、计数、跨元素状态等复杂逻辑使用经审查的脚本。

### 链接

1. 核对 URL 的协议、目标和安全边界，不添加未授权跳转、跟踪或发布。
2. 在动作/链接面板整字段输入并回读；运行时链接对象可检查 `obj.url`。
3. 预览中验证实际跳转意图，注意 popup blocker 和 `_blank` 限制。测试外部链接可使用用户批准的占位目标，不访问私人 URL。

### 舞台脚本

按 [runtime-scripting.md](runtime-scripting.md) 使用 `bootMugedaRuntime` 或 `createMugedaRuntime` 和显式 helpers。模板不自动执行项目逻辑；项目代码放入 `init(scene, objects, runtime)`，并统一 dispose 资源。

没有已验证可靠的脚本写入接口时：保存 UTF-8 `.js` → 写入剪贴板 → 用户粘贴到脚本窗口 → 关闭窗口 → 保存作品。Ace `setValue` 或屏幕可见文本不是持久化证据，外部脚本 URL 也不是通用导入路径。

## 8. 预览与运行时验证

1. 通过语义“预览”打开新预览；历史 preview iframe 的 `preview_css3.html` src 只是 fallback。
2. 在预览 iframe 内读取 `contentWindow.Mugeda.currentAni`，等待有效 `scene`。编辑器 iframe 与预览 iframe 不可混淆。
3. 先解析所有名称并报告缺失，再检查 `left/top/width/height/alpha/visible/rotate` 和页面/帧状态。
4. 交互通过对象的 `obj.dom` 派发事件，事件构造器来自该 iframe 的 `contentWindow`。随后重新读取 `Mugeda.currentAni`，保存预期/实际值。
5. 逐条执行 [project-manifest.md](project-manifest.md) 的 acceptance。离线 Node fake-object 测试不能证明当前 UI、线上对象或保存状态。

## 9. 保存、重载与交付门

1. 初次预览验收后，优先使用第 10 节已在线验证的 `saveWork` 静默保存；不可用时退回“文件 → 保存”语义路径，首次保存对话框确认文件名和目标。
2. 等待可观察的保存完成，不凭按钮点击判定。随后 `reload` 编辑作品，重新打开预览。
3. 重跑对象、属性、交互、媒体、链接和脚本检查，比较保存前后结果。任何缺失都标记持久化失败。
4. 交付列出作品位置、项目/素材/脚本文件、验证报告和具体人工步骤。发布、公开分享和二维码生成不属于默认保存流程，必须另有授权。

同一操作失败三次、登录/权限阻塞、目标不明或出现范围外变化时，按 [troubleshooting.md](troubleshooting.md) 停止，不继续覆盖保存。


## 10. 在线已验证的 JS API 快速路径

以下 API 于 2026-12-20 在真实木疙瘩编辑器中完整走通“素材导入 → 布局 → 脚本 → 预览 → 保存 → 重载 → 新预览交互验收”。它们仍是版本敏感的内部接口：使用前必须确认对象存在，失败即回退语义 UI 路径，同一调用最多尝试 3 次。

### 10.1 编辑器与舞台对象

编辑器主文档中 `document.querySelector('#editor')` 是同源编辑器 iframe；其 `contentWindow` 上有 `haCanvas`、`aniData`、`contentid`、`username`。对象几何数据在 `aniData` 的 pages/layers 树中，每个对象的 `o.name` 与 `o.param.name` 必须**双写**才能同时满足编辑器与运行时按名查找。

```js
const frame = document.querySelector('#editor');
const w = frame.contentWindow;          // haCanvas / aniData 就绪后再操作
w.haCanvas.addImage(resourceOrUrl);     // 图片对象入舞台
w.haCanvas.addText('初始文本');          // 文本对象入舞台
// 新建普通对象可用 createNewObjectHelper(type, params) 一类内部 helper，
// 具体签名以当前版本源码为准。
```

### 10.2 素材上传

资源上传走 `w.MugedaResource.uploadFiles(files, options, callbacks)` 一类资源接口（签名以现场源码为准），上传完成后再 `addImage` 入舞台。上传前必须完成 [asset-pipeline.md](asset-pipeline.md) 审计；只上传用户明确授权的本地文件。

### 10.3 舞台脚本

`w.aniData.script` 可直接写入 UTF-8 脚本字符串（本项目验证长度 8354 字符，含中文与 emoji 均正常持久化）。写入后必须经预览运行时验证脚本真的生效，而不是只回读字段。

### 10.4 预览与交互验证

`w.haCanvas.previewContent()` 打开预览。**预览 iframe 在编辑器 iframe 的 contentDocument 内部**（不是顶层 document）：

```js
const d = frame.contentDocument;        // 编辑器 iframe 的文档
const f = Array.from(d.querySelectorAll('iframe'))
  .find(x => (x.src || '').includes('preview_css3.html'));
const pw = f.contentWindow;
const scene = pw.Mugeda.currentAni.scene;
const star = scene.getObjectByName('WishStar');
star.dom.dispatchEvent(new pw.MouseEvent('click', {
  bubbles: true, cancelable: true, view: pw
}));
// 等待约 300–500ms 后回读 star.rotate / message.text 等真实属性
```

事件构造器必须来自预览 iframe 的 `contentWindow`；用错 window 会构造出错误 realm 的事件对象。

### 10.5 保存（关键差异）

- **直接调用 `haCanvas.saveDocument(...)` 会返回 `errStatus`/状态 3**（2026-12-20 实测两次均失败）。它跳过了 `saveWork` 中的缩略图生成与保存名路径，服务端拒绝。
- **正确路径是 `haCanvas.saveWork(0, {silent:true, ...})`**，走完整 UI 保存管线（含 Worker 序列化、压缩、缩略图）但跳过弹窗：

```js
w.haCanvas.saveWork(0, {
  silent: true,
  title: '项目名',
  callback: (resp) => { /* resp.status===0, resp.contentid */ },
  failCallback: (err) => { /* 失败处理，勿盲目重试 */ }
});
```

- 成功标志：callback 返回 `status:0`，`w.contentid` 变为真实作品 ID，revisions 数组生成。
- 保存状态 UI 提示在编辑器 iframe 内 `#universal_progress` 元素文本（如“保存失败：（3）”），可用于诊断。
- 保存后用编辑 URL `/animation/edit/{crid}?ui=pro` 重载，重跑第 8 节全部验收再判定持久化成功。

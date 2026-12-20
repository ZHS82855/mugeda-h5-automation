# 编辑器 UI 选择器地图（版本敏感 fallback）

> 这些选择器来自历史现场观察，不是木疙瘩承诺的稳定 API。普通 UI 优先应用内浏览器的 fresh semantic snapshot/refs；只有 Canvas 舞台点选使用最新归一化坐标。语义定位失败后，才把本文件作为诊断线索，并用当前快照确认。

逻辑浏览器能力、上传与完整编辑顺序见 [editor-operations.md](editor-operations.md)；元素 ID、名称和布局以 [canonical 项目描述](project-manifest.md) 为准，而不是以 DOM 顺序生成项目数据。

## iframe 与常见入口

编辑器内容通常位于 `/client/ha.html?...` iframe。JS fallback 必须在**当前目标 iframe** 中执行：

```js
var editorFrame = document.querySelector('iframe'); // 先用 src/语义确认不是其他 iframe
var w = editorFrame.contentWindow;
var d = w.document;
```

| 目标 | 历史选择器/表达式 | 使用约束 |
|---|---|---|
| 编辑器 iframe | `document.querySelector('#editor')`（2026-12-20 在线验证可用），核对 src 含 `/client/ha.html` | 页面有多个 iframe 时不能直接取第一个 |
| 舞台画布容器 | `#divCanvas` / `#canvasHolder` | Canvas 渲染；尺寸受舞台缩放影响 |
| 图片文件输入 | `#image_file` | 在 iframe 内；用 remote object/CDP 设置本地文件 |
| 脚本按钮 | `.sIcon-script-icon-png`，可核对 `title="脚本"` | 写入正文仍需可靠接口或人工粘贴 |
| 预览按钮 | `.sIcon-presentation-icon-png`，可核对 `title="预览"` | 预览 iframe 与编辑器 iframe 不同 |
| 脚本编辑器 | `#codeMirrorEdit`（Ace） | 可见文本不是持久化证据 |
| Ace 输入层 | `.ace_text-input` | 不作为可靠脚本投递接口 |
| 窗口关闭 | `.win_close` | 先确认当前对话框/预览窗口 |
| 新建尺寸输入 | `input.w70` | 历史上 [0] 宽、[1] 高；必须用语义标签和回读复核 |
| 对话框按钮 | `input[value="确认"]` / `取消` / `保存` | 文案随版本变化；先 fresh snapshot |

## 点击优先级

1. **语义 refs：** 从 fresh snapshot 获取当前按钮、菜单、字段或对话框 ref，再操作。每次 DOM 变化后重新获取。
2. **Canvas 归一化坐标：** 仅用于舞台对象。使用最新 canvas rect 和适配器坐标系换算，不沿用旧截图、旧 viewport 或固定偏移。
3. **DOM 事件 fallback：** 仅对已确认目标，在语义操作失败后派发完整事件序列并回读：

```js
(function () {
  var el = d.querySelector('.sIcon-script-icon-png');
  if (!el) return {ok:false, reason:'target-not-found'};
  var r = el.getBoundingClientRect();
  ['mousedown', 'mouseup', 'click'].forEach(function (type) {
    el.dispatchEvent(new w.MouseEvent(type, {
      bubbles:true, cancelable:true,
      clientX:r.left + r.width / 2, clientY:r.top + r.height / 2
    }));
  });
  return {ok:true};
}());
```

`ok:true` 只表示事件已派发，不表示菜单/保存业务已成功；必须再读界面状态。历史上该路径对文件/动画菜单、脚本按钮、窗口关闭和对话框按钮有用，但仍需现场验证。

使用 CDP 鼠标事件时，坐标空间由当前适配器和 target 决定。若 API 要求相对 iframe 坐标，根据**本次** `getBoundingClientRect()` 计算偏移；不要使用固定顶部栏高度或历史机器上的像素值。

## 菜单结构线索

以下文案用于辅助语义定位，不是永久导航契约：

```text
文件
├── 新建 / 打开… / 保存 / 另存为… / 同步协同数据 / 作品版本 / 文档信息…
├── 导入
│   ├── 图片 (PNG / JPG / GIF / SVG)
│   ├── 视频 / 声音
│   ├── 脚本 (JS) / 预加载脚本
│   ├── Photoshop / 演示文稿 / AI / SVG / EPS
│   └── 素材库
├── 导出 / 管理资源 / 管理定制素材
└── international IDE / 退出

动画
├── 插入 / 删除 关键帧动画、进度动画、变形动画
├── 插入帧 / 删除帧
├── 插入关键帧 / 清空关键帧 / 删除关键帧
├── 复制 / 粘贴 关键帧、帧
├── 切换路径显示 / 自定义路径
├── 播放 / 暂停 / 停止 / 循环
└── 预览 / 预览当前页
```

外部脚本 URL 不是可靠通用导入方式。历史 F5/F6 等快捷键也只作线索，优先语义菜单并回读实际时间轴状态。

## 属性面板线索

历史结构：

```text
[缩略图] 名称
大小 / 尺寸
基础属性
  宽  高  左  上
  锁定边距
  透明度（0–100）/ 透视度 / 旋转 / X轴旋转 / Y轴旋转
  拖动
高级属性
  预置动画 / 滤镜 / 动作
专有属性
  图像（替换 / 编辑）
```

宽、高、左、上曾表现为连续 spinbutton，但 DOM 顺序不是项目接口。先用语义标签定位；若只能使用顺序 fallback，修改前后都读标签和值。面板会保留滚动位置，看不到名称时滚动面板到顶部并重新 snapshot。

所有文本/数值采用整字段输入；属性按 size-before-position。`zIndex` 由 canonical 描述表达层序意图，实际用编辑器图层控制和回读确认。

## 素材库

- 历史路径为文件夹树中的“私有 / 默认文件夹”；以当前账号和语义快照为准。
- 缩略图通常带文件名，例如 `01-hero.png`。上传后等待异步渲染，再核对名称。
- “添加”按钮无反应时，**双击目标缩略图**入舞台；首次只渲染部分素材时可刷新或重开一次。
- “以序列帧形式添加”只在明确需要逐帧序列时启用。

## 预览窗口

- 历史预览 iframe 的 src 含 `preview_css3.html`，尺寸通常对应舞台。
- 运行时入口是 `previewIframe.contentWindow.Mugeda.currentAni`；不能从编辑器 DOM 查舞台对象。
- 对象交互通过预览对象的 `obj.dom` 派发，并使用预览 window 的事件构造器，再回读真实属性。
- 窗口关闭可尝试语义按钮或 `.win_close` fallback，关闭状态另行确认。

## 保存对话框

历史字段为文件名 textarea 和自动缩略图，按钮文案为“保存/取消”。先确认目标作品和文件名，再操作并等待保存状态。URL 变为编辑地址只能作为辅助信号；真实作品 ID 不写入公开文件，最终仍需 save → reload → 新预览 verification。

## 在线验证补充（2026-12-20）

以下选择器/接口在真实编辑器中验证通过，作为 semantic snapshot 之后的下一优先级 fallback：

| 目标 | 已验证表达式 | 说明 |
|---|---|---|
| 编辑器 iframe | `document.querySelector('#editor')` | 同源；`contentWindow.haCanvas/aniData/contentid` |
| 保存状态提示 | 编辑器 iframe 内 `#universal_progress` | 文本如“保存失败：（3）” |
| 预览 iframe | `frame.contentDocument.querySelectorAll('iframe')` 中 src 含 `preview_css3.html` | **嵌套在编辑器 iframe 文档内**，不是顶层 document |
| 运行时对象 | `previewFrame.contentWindow.Mugeda.currentAni.scene.getObjectByName(name)` | 名称来自 `o.name` 与 `o.param.name` 双写 |
| 静默保存 | `haCanvas.saveWork(0, {silent:true, title, callback, failCallback})` | 直接 `saveDocument` 会失败（状态 3），见 editor-operations.md 第 10 节 |

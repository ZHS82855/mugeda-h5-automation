# 编辑器 UI 选择器地图

木疙瘩编辑器的全部内容都在一个 iframe 里（`/client/ha.html?...`）。所有 JS 注入都要先取：

```python
w = document.querySelector('iframe').contentWindow
d = w.document
```

## 可编程的入口

| 目标 | 选择器 / 表达式 | 备注 |
|---|---|---|
| 编辑器 iframe | `document.querySelector('iframe')` | src 含 `/client/ha.html`，宽高≈视口 |
| 舞台画布 | `#divCanvas` / `#canvasHolder` | 尺寸≈舞台×缩放，canvas 渲染 |
| 图片文件输入框 | `#image_file` | 在 iframe 内，`bu.upload_file` 够不到 |
| 脚本按钮 | `.sIcon-script-icon-png` | `title="脚本"` |
| 预览按钮 | `.sIcon-presentation-icon-png` | `title="预览"` |
| 脚本编辑器 | `#codeMirrorEdit`（Ace） | `w.ace.edit('codeMirrorEdit')` |
| 脚本编辑器输入层 | `.ace_text-input` | 可写，但不持久 |
| 窗口关闭按钮 | `.win_close` | 脚本窗、预览窗、对话框通用 |
| 新建尺寸输入 | `input.w70` | `[0]`=宽，`[1]`=高 |
| 对话框按钮 | `input[value="确认"]` / `input[value="取消"]` / `input[value="保存"]` | 用 DOM 派发 |

## 三种点击手段，按优先级用

**1. ref（最稳）** —— `bu.snapshot()` 拿到 `n123` 后 `bu.click("n123")`。
适合：菜单项、属性面板、对话框。

**2. 像素（只给 canvas 用）** —— `bu.click_xy(482, 640)`，坐标是 0–1000 归一化。
适合：点舞台上的元素。**每次操作前重新截图量**，viewport 会在 967×883 / 887×883 / 489×643 之间变。

**3. DOM 事件派发（兜底）** —— 前两种全失败时：

```python
bu.js("""(() => {
  const w = document.querySelector('iframe').contentWindow;
  const el = w.document.querySelector('.sIcon-script-icon-png');
  const r = el.getBoundingClientRect();
  ['mousedown','mouseup','click'].forEach(t =>
    el.dispatchEvent(new w.MouseEvent(t, {bubbles:true, cancelable:true,
      clientX:r.x+r.width/2, clientY:r.y+r.height/2})));
  return 'ok';
})()""")
```

已验证有效的目标：文件菜单、动画菜单、脚本按钮、`.win_close`、`input[value="取消"]`、`input[value="保存"]`。

**cdp 坐标点击注意事项**：`bu.cdp("Input.dispatchMouseEvent")` 的坐标是**相对 iframe**的，要减掉 iframe 的 `getBoundingClientRect().top`（本机是 52px）。

## 菜单结构（文案随版本变，用前先 snapshot 读一遍）

```
文件
├── 新建 / 打开… / 保存 / 另存为… / 同步协同数据 / 作品版本 / 文档信息…
├── 导入
│   ├── 图片 (PNG / JPG / GIF / SVG)   ← 打开素材库
│   ├── 视频 - Beta版 (MP4)
│   ├── 声音 (MP3)
│   ├── 脚本 (JS)                      ← 只收自家域名，外部 URL 会提示有误
│   ├── 预加载脚本
│   ├── Photoshop (PSD) 文件
│   ├── 演示文稿（PPT）文件
│   ├── AI / SVG / EPS
│   └── 素材库
├── 导出
├── 标记为考卷
├── 管理资源 / 管理定制素材
└── international IDE / 退出

动画
├── 插入 / 删除 关键帧动画
├── 插入 / 删除 进度动画
├── 插入 / 删除 变形动画
├── 插入帧 F5 / 删除帧 Ctrl+F5
├── 插入关键帧 F6 / 清空关键帧 / 删除关键帧 Ctrl+F6
├── 复制 / 粘贴 关键帧、帧
├── 切换路径显示 / 自定义路径
├── 播放 / 暂停 / 停止 / 循环
└── 预览 / 预览当前页
```

## 右侧属性面板字段顺序

```
[缩略图] 名称 输入框
大小 x Kb  尺寸 WxH px
▼ 基础属性
  宽  高  左  上          ← 四个 spinbutton，DOM 顺序固定
  锁定边距
  透明度（0–100）透视度 / 旋转 / X轴旋转 / Y轴旋转
  拖动（无拖动 / 自由拖动…）
▼ 高级属性
  预置动画 / 滤镜 / 动作（无 / 点击 / …）
▼ 专有属性
  图像（替换 | 编辑）
```

`snapshot` 里这四个值是 `spinbutton`，其余文本字段是 `textbox`。
面板会保留上次滚动位置，看不到「名称」时先滚到顶。

## 素材库

- 路径：文件夹树「私有 / 默认文件夹」
- 缩略图带文件名（如 `1-粉车.png`），**双击入舞台**，"添加"按钮无效
- 首次打开可能只渲染一张，点「刷新」或重开一次
- 底部有「以序列帧形式添加」复选框（做逐帧动画才勾）

## 预览窗口

- 独立 iframe，`src` 含 `preview_css3.html`，尺寸 = 舞台尺寸
- 运行时对象：`previewIframe.contentWindow.Mugeda.currentAni`
- 关闭：`.win_close`

## 保存对话框

- 字段：`文件名`（textarea）、`缩略图`（自动截当前舞台）
- 按钮：`input[value="保存"]` / `input[value="取消"]`
- 成功后 URL 变为 `/animation/edit/<id>?ui=pro`

---
name: mugeda-h5-automation
description: '用应用内浏览器（Browser Use，plane=bu）自动化木疙瘩 Mugeda 在线 H5 编辑器：自己产出素材与参数表，批量导入、摆位、命名、加交互、预览验证、保存发布。当用户要求做或改任何木疙瘩 H5 作品、从需求或参考截图复刻一个 H5、批量给舞台元素命名定位、给元素加点击拖动等交互、在 canvas 渲染的在线编辑器里读写元素属性，或需要把 H5 制作流程自动化时使用。'
---

# 木疙瘩 H5 自动化生产

从"一句话需求 / 一张参考截图"到"账号里能预览能发布的作品"。素材自己造，参数自己量，不依赖任何课件或设计稿原件。

全程只用应用内浏览器（`plane="bu"`），不碰桌面鼠标。

## 三条起步（先选入口）

```bash
# 入口 A：只有需求 → 写一份规格，一次出全套素材 + 摆位表 + 预览图
python scripts/make_h5.py spec.json -o build/

# 入口 B：有参考截图 → 先量出参数，再从图里抠素材
python scripts/probe_ref.py 参考图.png --stage 520x300 --crop -o build/

# 入口 C：改已有作品 → 直接开编辑页，跳过素材阶段
#   https://www.mugeda.com/animation/edit/<作品id>?ui=pro
```

跑完先看 `build/preview.svg`（浏览器打开）—— 图上位置对了，再去动木疙瘩。这一步能省掉 80% 的返工。

## 前置

- 用户在**应用内浏览器**已登录 mugeda.com（未登录用 `interaction.request_action` 请其接管，不要代输密码）
- 舞台尺寸定了（客户给 / 参考图尺寸 / 按投放位置定：横幅 520×300、竖屏 375×667、全屏 750×1334）

## 十二条硬约束

违反任意一条都会多绕十轮以上。

1. 只用 `plane="bu"`。桌面 `cu` 鼠标控制一律不用——豆包窗口遮挡 + 授权弹窗，几乎必失败。
2. 点击优先 ref：`bu.click("n123")`。`click_xy` **只**用于点 canvas 舞台上的元素。
3. 输入框三步：`click(ref)` → `hotkey("ctrl","a")` → `type(ref, value)` → `press_key("Tab")`。
   逐字符 `press_key("1")` 会被当快捷键吃掉，值根本不进。
4. 属性面板顺序：**宽 → 高 → 左 → 上 → 透明度**。改宽高以中心缩放，会连带改 left/top。
5. 素材进舞台**只能双击缩略图**。素材库"添加"按钮点了没反应。
6. 菜单/按钮点不动，**立刻换 DOM 三连事件派发**（mousedown + mouseup + click），不要重试坐标。
7. 舞台是 canvas 渲染，DOM 里没有元素节点。**禁止**在 document 里 find 舞台对象。
8. 舞台脚本**禁止程序写入**（Ace setValue / textInput / Input.insertText / 导入JS地址 四条路已验证失败，关窗即丢）。走剪贴板人工粘贴。
9. `alpha`：运行时 0–1，IDE 面板 0–100。脚本里一律 1/0。
10. 每步回读验证（snapshot 读 value / `Mugeda.currentAni` 读属性），不凭截图判断成功。
11. 脚本按**元素名称**取对象。改名后必须 snapshot 确认"名称"框已是新值。
12. 保存后必须重新加载页面再回读一次，确认持久化。

## 工作流

### 1. 出参数表（动手前必须先有这张表）

```json
{
  "project": "活动页",
  "stage": {"w": 520, "h": 300, "bg": "#E9A13B"},
  "fps": 12,
  "elements": [
    {"name": "背景", "bg": true, "w": 520, "h": 300, "x": 0, "y": 0, "z": 1},
    {"name": "主视觉", "shape": "car", "fill": "#F48FB1", "x": 7, "y": 184, "w": 109, "h": 80, "z": 2},
    {"name": "标题", "text": "请注意安全驾驶", "fill": "#8E1A1A", "size": 30, "x": 140, "y": 96, "w": 210, "h": 40, "z": 3},
    {"name": "警示", "shape": "warning", "x": 356, "y": 86, "w": 52, "h": 52, "z": 4}
  ]
}
```

跑 `make_h5.py` 得到三样东西：`assets/` 里每个元素一张透明底 SVG（宽高＝表里的宽高）、`spec.md` 里那张能直接照着摆位的表、`preview.svg` 合成图。

**手写规格的五条经验**

- 坐标是元素**左上角**，宽高就是素材本身尺寸，不要做"图比显示大"的设计
- 层次 `z` 从 1 开始，1 最底；背景永远 1
- 一次把表写全再动手，边做边改必然错位
- 没有参考图就按投放位置的网格切：顶部 1/5 放标题、中间放主视觉、底部放操作区
- 拿不准就先出 3 个方案的 `preview.svg` 让用户挑，别急着进编辑器

### 2. 出素材：四条路，按造型复杂度选

| 情况 | 用什么 | 产物 |
|---|---|---|
| 背景、色块、按钮、进度条、箭头、图标 | `make_h5.py` 的 `type`/`shape` | SVG，精确、可改、体积几百字节 |
| 排版文字、标题 | `make_h5.py` 的 `text`，或进木疙瘩用**文本工具**建（可改字、更稳） | SVG / 原生文本元素 |
| 需要造型的插图（车、人物、产品、吉祥物） | `image_gen` 生成透明底 PNG | PNG |
| 实物照片、品牌素材 | `image_search` 找、去底、裁到外接框 | PNG |
| 用户给了参考截图 | `probe_ref.py --crop` 直接抠 | PNG |

**AI 生图的提示词骨架**（缺一项就会返工）：

```
[主体]，扁平矢量插画风，单个物体居中，纯透明背景，不要地面不要投影不要描边背景，
侧面 45 度视角，配色 [主色]，简洁、边缘干净，[宽]x[高] 像素
```

生成后**必须确认真的是透明底**（有的模型给白底或灰底），不合格就重生成或走去底工具。

**落地规格（所有路通用）**

- 一元素一文件，命名 `序号-名称.svg/png`，序号即层序
- 透明底，裁到外接框（多余透明边会让摆位算不准）
- 按舞台 1:1 像素出，别出 4K 再让平台缩
- 同一个作品里字重、圆角、描边宽度保持一套，不要混风格

### 3. 建作品、设舞台

```python
bu.navigate("https://www.mugeda.com/animation/new?ui=pro&selectsize=1")
bu.wait_for_load(timeout=30); bu.wait(3)
```

新建对话框两个 `input.w70`：第 0 个宽、第 1 个高：

```python
bu.js("""(() => {
  const d = document.querySelector('iframe').contentWindow.document;
  const ins = d.querySelectorAll('input.w70');
  ins[0].value = '520'; ins[1].value = '300';
  ins[0].dispatchEvent(new Event('change', {bubbles:true}));
  ins[1].dispatchEvent(new Event('change', {bubbles:true}));
  return ins[0].value + 'x' + ins[1].value;
})()""")
```

回读右侧面板「宽 / 高」确认。

**多页**：左侧页列表下方「+」新建页。舞台尺寸是作品级的，全页统一；页脚本各管各页。

### 4. 批量导入 + 照表摆位

**导入**：`bu.upload_file` 对 `#image_file` 必然失败（file input 在 iframe 内）。走 CDP：

```python
r = bu.cdp("Runtime.evaluate", expression=
    "document.querySelector('iframe').contentWindow.document.querySelector('#image_file')")
bu.cdp("DOM.setFileInputFiles", files=[p1, p2, p3], objectId=r["result"]["objectId"])
bu.js("""(() => {
  const w = document.querySelector('iframe').contentWindow;
  w.document.querySelector('#image_file').dispatchEvent(new w.Event('change', {bubbles:true}));
  return 'ok';
})()""")
```

**入舞台**（照 `spec.md` 的序，先底后顶）：

```python
def add_to_stage(fname):
    # 文件 → 导入 → 图片(PNG/JPG/GIF/SVG) → 双击缩略图
    bu.click(bu.find("文件", search_type="interaction").first); bu.wait(0.4)
    bu.click(bu.find("导入", search_type="interaction").first); bu.wait(0.4)
    bu.click(bu.find("图片 (PNG / JPG / GIF / SVG)", search_type="interaction").first)
    bu.wait(1.0)                          # 素材库异步渲染，必须等
    m = bu.find(fname, search_type="interaction")
    if not m.first: raise RuntimeError("素材库里没有 " + fname)
    bu.click(m.first, clicks=2)            # 双击才入舞台
    bu.wait(0.6)
```

**摆位**：

```python
def setnum(ref, val):
    bu.click(ref); bu.wait(0.2)
    bu.hotkey("ctrl", "a")
    bu.type(ref, str(val))
    bu.press_key("Tab"); bu.wait(0.4)

def set_name(ref, name):
    bu.click(ref); bu.type(ref, name); bu.press_key("Tab"); bu.wait(0.4)
```

每次选中元素后重新 `snapshot`，读「宽/高/左/上」四个 spinbutton 当前值，对照 `spec.md` 确认**选中的是哪一个**（层叠时最容易点错）。四者 DOM 顺序固定为 宽、高、左、上。

看不到「名称」框 = 面板滚动位置残留：`bu.scroll(x=820, y=760, direction="up", amount=6)`。

层序不对：选中 → `动画 → 上移/下移图层`，或照表重加一遍。

### 5. 交互：三条实现路径

**路径一 · 舞台脚本（复杂逻辑首选）**

脚本按钮 `.sIcon-script-icon-png`，`cdp` 点不动，用 DOM 派发：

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

正文从 [assets/interaction-recipes.js](assets/interaction-recipes.js) 取配方拼装。**必须带 boot 守卫**（`renderready` 可能在注入前就触发过）：

```js
if (api.scene) init(); else api.addEventListener("renderready", init);
```

投递：写文件 → `Set-Clipboard -Value ([IO.File]::ReadAllText(path, [Text.Encoding]::UTF8))` → 让用户点 JS 图标 → Ctrl+V → × → 保存。唯一可靠路径。

**路径二 · 编辑行为面板（简单逻辑、要"看得见"的场合）**

选中元素 → 属性面板底部「动作」下拉 → 选触发方式 → 「编辑」→「编辑行为」→ 左侧行为树（动画播放控制 / 属性控制 / 跳转 / 声音…）→ 填参数 → 确定。

适合交作业、老师要看配置的场景。做不了"到临界值就锁死"这类判断。菜单文案随版本变，先 snapshot 再点。

**路径三 · 时间轴关键帧（做动画、"剪辑"）**

选中元素 → 时间轴定位到帧 → `动画 → 插入关键帧 F6` → 改属性 → 自动补间。
配合 `插入帧 F5` 延长停留、属性面板「预置动画」做入场、`插入变形动画`做形状过渡。
帧率在时间轴上方（默认 12）。播放控制：`动画 → 播放 / 暂停 / 停止 / 循环`。

### 6. 预览验证

`动画 → 预览`，或带 `title="预览"` 的 `.sIcon-presentation-icon-png`。预览是 iframe，src 含 `preview_css3.html`。

```python
bu.js("""(() => {
  const w0 = document.querySelector('iframe').contentWindow;
  const f = [...w0.document.querySelectorAll('iframe')]
    .filter(x => (x.src||'').includes('preview_css3'))[0];
  const a = f.contentWindow.Mugeda.currentAni;
  const s = a.scene;
  const names = ['主视觉','标题','警示'];        // ← 换成 spec.md 里的名称
  const miss = names.filter(n => !s.getObjectByName(n));
  const p = s.getObjectByName(names[0]);
  return JSON.stringify({missing: miss, left: p.left, top: p.top,
    w: p.width, h: p.height, alpha: p.alpha, playing: s.playing});
})()""")
```

**先验"名字全找到 + 坐标全对"，再验交互。** 名字缺一个，脚本等于没跑。

测交互不必真点像素，直接派发到元素 dom（在预览 iframe 的 `w` 里执行）：

```python
p.dom.dispatchEvent(new w.MouseEvent('click', {bubbles:true, cancelable:true}));
```

连点用循环，把状态打出来对照 `spec.md` 的期望值。

### 7. 保存与发布

`文件 → 保存`。首次弹「保存」对话框：填文件名（textarea），点 `input[value="保存"]`（DOM 派发，cdp 常打空）。

保存成功后 URL 变成 `/animation/edit/<作品id>?ui=pro`，这个 id 就是交付凭据。

要分享链接 / 二维码：`前往发布页面`（工具栏橙色按钮）。**发布前先跑完第 6 步**，已发布作品再改会多一层版本管理。

### 8. 交付

- 作品链接 `https://www.mugeda.com/animation/edit/<id>?ui=pro`
- `build/` 整个目录（素材 + spec.md + preview.svg），下次改版直接改表重跑
- 待粘贴脚本文件（防剪贴板被覆盖）
- 一句话说清"还剩哪一步要你手动做"，别让用户猜

## 排错速查

| 现象 | 真因 | 做法 |
|---|---|---|
| upload_file 报 selector did not match | file input 在 iframe 内 | CDP setFileInputFiles + 手动 change |
| 素材库点「添加」无反应 | 按钮失效 | 双击缩略图 |
| 数值改不进去 | press_key 逐字符被当快捷键 | `bu.type(ref, value)` |
| 改完宽、左坐标跟着变 | 以中心缩放 | 先宽高、后左/上 |
| 元素选错（层叠时） | 点到上层了 | snapshot 读四值对照 spec.md |
| 面板看不到「名称」 | 滚动位置残留 | `bu.scroll(x=820,y=760,"up",6)` |
| 菜单点了不展开 | 层遮挡 | DOM 三连事件派发 |
| find 找不到素材名 | 素材库异步加载 | 开库后 wait 0.8–1.0s |
| SVG 进舞台缺字 | 平台未渲染 SVG `<text>` | 文字改用木疙瘩文本工具建 |
| 脚本在预览里不跑 | 名字没生效 / renderready 已过 | 先验名称，再用 boot 守卫 |
| 脚本关窗就丢 | Ace 内容未提交到作品数据 | 剪贴板人工粘贴 |
| 提示"你输入的JavaScript网址有误" | 平台只收自家域名脚本 | 不要走导入脚本这条路 |
| 透明 PNG 变白底 | 生成模型没真透明 | 换生成参数或走后去底 |
| probe 检出框偏大/偏小 | 相邻低对比元素粘连 / 边缘羽化 | 调 `--tol` `--gap` `--pad`，以 preview 为准 |

## 参考

- [references/asset-recipes.md](references/asset-recipes.md) —— 规格全字段、内置造型清单、生图提示词模板、各类 H5 的元件清单与配色
- [references/mugeda-api.md](references/mugeda-api.md) —— 运行时 API：mugeda / scene / aObject、元件、音视频、片段
- [references/editor-selectors.md](references/editor-selectors.md) —— 编辑器 UI 选择器地图：每个按钮怎么点、点不到怎么办
- [assets/interaction-recipes.js](assets/interaction-recipes.js) —— 可拼装交互配方（步进/拖拽/显隐/闪烁/计数/跳页/自动播放）
- [scripts/make_h5.py](scripts/make_h5.py) —— 规格 → 素材 + 参数表 + 预览
- [scripts/probe_ref.py](scripts/probe_ref.py) —— 参考图 → 参数表 + 抠图（纯标准库）

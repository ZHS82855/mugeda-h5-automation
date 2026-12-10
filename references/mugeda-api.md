# Mugeda 运行时 API 速查

三层结构：`mugeda`（一个动画）→ `scene`（一个时间轴 / 舞台 / 元件实例）→ `aObject`（一个舞台元素）。

## 获取入口

| 场景 | 写法 |
|---|---|
| 编辑器"脚本"窗口内 | `mugeda` 已注入，可直接用 |
| 动画加载后、嵌入页 | `window['Mugeda']['currentAni']` |
| 页面内多个动画 | `window['Mugeda']['animations'].forEach(...)` |
| 预览 iframe 内 | `iframe.contentWindow.Mugeda.currentAni` |

**注意**：`mugeda` 是个全局标识符，但预览窗口里 `contentWindow.mugeda` 常常是 `undefined`；一律用 `Mugeda.currentAni` 更稳。

## mugeda 对象

```js
mugeda.title, mugeda.width, mugeda.height        // 标题、舞台尺寸
mugeda.rate, mugeda.frameTime, mugeda.deltaFrame  // 帧率、每帧毫秒、帧差
mugeda.dom, mugeda.adaption                       // 舞台 DOM、缩放/边距
mugeda.addEventListener("renderready", fn)        // 渲染就绪
mugeda.scene                                      // 主舞台 scene
mugeda.createInstanceOfSymbol("元件名")            // 造元件实例
```

## scene 对象

```js
// 状态
scene.currentId            // 当前帧号（比 IDE 时间轴数字小 1）
scene.currentDecimalId     // 小数帧号
scene.currentPageIndex     // 页号
scene.playing              // 是否播放中
scene.pages                // [{startFrame, length}, ...]

// 播放控制
scene.pause() / scene.play()
scene.gotoAndPlay(frame) / scene.gotoAndPause(frame)
scene.nextPage() / scene.prevPage() / scene.gotoPage(idx[, options])
scene.setSegment(name, from, to, loop) / scene.playSegment(name)

// 物体
scene.getObjectByName("名字")   // 找不到返回 null
scene.appendChild(obj[, behindObj, pageIndex])
scene.removeChild(obj)
scene.getFrameidByName("帧名")

// 事件
scene.addEventListener("enterframe", fn)   // this 指向 scene

// 反查
symAScene.object === symA
symAScene.parentScene === scene
obj.currentScene   // 物体所在的 scene
```

## aObject 对象

### 可读写

```js
obj.left, obj.top, obj.right, obj.bottom   // 边界坐标（相对上一层的左上角）
obj.x, obj.y                               // 参考点坐标
obj.width, obj.height                      // 宽高
obj.alpha                                  // 透明度 0–1  ← 运行时！IDE 面板是 0–100
obj.visible                                // 可见性（布尔）
obj.rotate                                 // 旋转（弧度）
obj.rotateX, obj.rotateY, obj.pers         // 3D 旋转与透视（弧度 / 度）
obj.scaleX, obj.scaleY
obj.rotateCenterX, obj.rotateCenterY       // 参考点相对左/上边界的距离
obj.text                                   // 文本元素的内容
obj.dom                                    // 对应的 DOM 元素
obj.url                                    // 动作为"链接"时的目标
```

### 只读

```js
obj.name           // 名字
obj.scene          // 元件实例的 scene
obj.currentScene   // 所在 scene
obj.thisAni        // 所在 mugeda
obj.getRealVisible // 综合生命周期后的真实可见性
obj.audio, obj.video
```

### 事件

支持 `touchstart` `touchmove` `touchend` `mousedown` `mousemove` `mouseup` `click` `dblclick`
`mouseover` `blur` `focus` `inputstart` `inputmove` `inputend`。

```js
obj.addEventListener("click", function (e) {
  // this === obj
  e.inputX, e.inputY;        // 相对舞台的坐标
  e.preventDefault(); e.stopPropagation();
});
```

### 其他

```js
var c = obj.clone();                  // 复制
Mugine.Utils.Toast.info('文字', {type:'toast'|'info'});
```

## 变换顺序（定位算错时看这里）

物体默认在 `(0,0)`。变换依次是：平移到参考点 `(x,y)` → 以参考点为中心缩放 → 以参考点为中心绕 Y → 绕 X → 绕屏幕轴旋转 → 透视。

所以 **改 `width` 会以中心缩放，`left`/`top` 会跟着变**。要"固定左上角再改尺寸"，必须先改宽高、再重设 left/top。

## 坐标系

舞台 / 元件 / 组内的物体，都以**上一层容器的左上角**为原点。
元件实例内部的图片读到的 `left/top` 是相对元件的，不是相对主舞台。

## 元件（Symbol）与组

多页或多处复用的东西做成元件，比复制元素稳。

```js
// 取舞台上已有的元件实例
var inst = scene.getObjectByName("卡片1");
inst.scene;                    // 该实例内部的 scene，再 getObjectByName 进去取子元素

// 新建实例
var inst2 = mugeda.createInstanceOfSymbol("卡片");   // 元件必须先存在于作品里
scene.appendChild(inst2);

// 元件内部元素改属性：作用范围仅该实例
// 打散成普通组后才是普通 aObject
```

元件内元素的 `left/top` 相对元件左上角，别拿它跟主舞台的坐标混用。

## 音视频与表单

```js
obj.audio.play() / .pause() / .stop()
obj.audio.volume = 0.8;  obj.audio.loop = true;
obj.audio.addEventListener("complete", fn);

obj.video.play() / .pause();
obj.video.addEventListener("complete", fn);
```

输入框类元素用 `obj.text` 读写内容；`inputstart / inputmove / inputend` 用于拖拽输入类控件。
校验时机一般挂"提交"按钮的 `click`。

## "剪辑"相关：时间轴与片段

木疙瘩里没有独立的剪辑器，"剪辑"= 时间轴 + 片段：

```js
scene.currentId               // 当前帧（比 IDE 数字小 1）
scene.rate / mugeda.rate      // 帧率，默认 12 → 1 帧 ≈ 83ms

scene.setSegment("片头", 0, 20, false);   // 定义片段：名、起帧、止帧、是否循环
scene.playSegment("片头");                 // 播片段
scene.gotoAndPlay(30);                     // 跳到第 30 帧播
scene.gotoAndPause(scene.getFrameidByName("结果帧"));

// 逐帧做补间要自己算，平台只在 IDE 关键帧里自动补间
scene.addEventListener("enterframe", function () { /* 每帧回调，做逐帧动画 */ });
```

**做逐帧/程序动画**：`enterframe` + 自己算缓动，比在 IDE 里连关键帧可控，但会占 CPU，元素多时改用关键帧。

## 行为面板 → 脚本 对照

IDE 里「编辑行为」能配的东西，脚本里等价写法：

| 行为面板项 | 脚本等价 |
|---|---|
| 属性控制 → 透明度 / 位置 / 尺寸 | `obj.alpha = 0.5` / `obj.left += 8` |
| 属性控制 → 显示 / 隐藏 | `obj.visible = true` |
| 动画播放控制 → 播放 / 停止 / 跳帧 | `scene.gotoAndPlay(n)` / `scene.pause()` |
| 跳转 → 下一页 / 指定页 | `scene.nextPage()` / `scene.gotoPage(i)` |
| 声音 → 播放 | `obj.audio.play()` |
| 链接 → 打开网址 | `window.open(url, "_blank")` |

行为面板只能做"点一下 → 干一件事"，做不了跨元素判断；需要条件、计数、连击、锁死，一律用脚本。

## 与 IDE 属性面板的换算

| 属性 | IDE 面板 | 运行时 API |
|---|---|---|
| 透明度 | 0–100 | 0–1 |
| 旋转 | 度 | 弧度 |
| 尺寸 | px | px |
| 坐标 | px（左上角） | `left/top` 也是左上角，`x/y` 是参考点 |

写脚本时统一用运行时的量纲：`alpha = 1`、`rotate = Math.PI`。

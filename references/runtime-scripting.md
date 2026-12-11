# 通用木疙瘩运行时与交互脚本

## 入口与配置

`assets/stage-script-template.js` 只定义函数，不自动初始化项目。公开入口为：

- `bootMugedaRuntime(config)`：依次从 `window.Mugeda.currentAni`、脚本全局 `mugeda` 获取 API。已有 `api.scene` 时立即启动；否则只订阅一次 `renderready`。API 暂缺时每 100 ms 重试，最多重试 100 次，随后输出诊断并停止。等待期间返回 `null`；同步启动时返回 controller。
- `createMugedaRuntime(api, config)`：已有 API 时直接创建 controller，适合离线测试和已掌握预览 iframe 的场景。缺失 scene 或对象时也会诊断并返回 inert controller。

`config` 结构为 `{id, names, layout, init}`：

```js
var controller = bootMugedaRuntime({
  id: "interaction-card-v1",
  names: { hero: "Hero", action: "ActionButton" },
  layout: [
    { key: "hero", width: 120, height: 80, left: 24, top: 32 }
  ],
  init: function (scene, objects, runtime) {
    runtime.on(objects.action, "click", function () {
      objects.hero.visible = !objects.hero.visible;
    });
  }
});
```

`names` 的键是项目脚本使用的别名，值是木疙瘩中的任意元素名。运行时先解析**所有**名称；若有缺失，会一次报告所有缺失项，不执行布局和 `init`，并返回不注册监听器或定时器的 inert controller。

布局行结构为 `{key,left,top,width,height}`。存在的字段按 **width → height → left → top** 写入，避免尺寸参考点改变位置。所有名称和布局都由调用方提供，模板没有项目专用元素名、坐标或通关逻辑。

### 自定义 `init`

`init(scene, objects, runtime)` 是项目逻辑的唯一扩展点：通过 `objects.别名` 访问已经解析的元素，通过 `scene` 使用页面/帧 API，通过 `runtime` 注册需要清理的资源。同一 `id` 再次初始化会先 dispose 旧 controller；保留旧 controller 引用再调用 `dispose()` 也不会误删新 controller。

controller 提供：

- `runtime.on(element, type, handler)`：注册事件，返回幂等的解绑函数。
- `runtime.every(callback, milliseconds)`：注册区间定时器，返回幂等的停止函数。
- `runtime.dispose()`：解绑该 controller 的全部 listener、清理全部 timer；可重复调用。已 dispose 或 inert controller 上的 `on`/`every` 不会注册资源。

## 属性量纲

- `obj.alpha` 是 **0–1**，例如 `0.5` 为半透明；不要直接复制 IDE 的 0–100。
- `obj.rotate`（旋转/rotation）使用**弧度（radian）**，例如 `Math.PI / 2` 是 90°。
- `visible` 控制对象是否存在/参与显示，`alpha` 控制透明程度；淡入时通常先设 `visible = true`。

## 显式交互 recipes

`assets/interaction-recipes.js` 加载后不会绑定事件、启动定时器或执行项目逻辑。它同时暴露同名全局函数和 `MugedaInteractionRecipes` 集合。

| Helper | 调用方式与行为 |
|---|---|
| `clamp` | `clamp(value, min, max)`，纯数值钳制。 |
| `fade` | `fade(runtime, element, {from,to,duration,interval,onComplete})`；alpha 限制在 0–1，返回停止函数，完成时自动停表。 |
| `blink` | `blink(runtime, element, {interval,onAlpha,offAlpha})`；返回停止函数。 |
| `makeDraggable` | `makeDraggable(runtime, element, bounds)`；支持鼠标和触摸，`bounds` 可用 `[left,top,right,bottom]` 或同名对象，返回解绑函数。 |
| `stepProperty` | `stepProperty(element, property, amount, min, max)`；返回 `step(direction)`，按方向和边界更新任意数值属性。 |
| `sequenceMatcher` | `sequenceMatcher(sequence, onComplete, onReset)`；返回 `match(key)`，另有 `progress()`、`reset()`；错误输入重置进度。 |
| `countTo` | `countTo(target, onComplete, onChange)`；返回 `count(amount)`，另有 `value()`、`reset()`；每轮到达目标只完成一次。 |

`fade`、`blink`、`makeDraggable` 的清理都经由传入的 `runtime` 注册，因此 `runtime.dispose()` 可统一回收；其返回值可单独提前停止。其余 helper 不持有 listener/timer，不伪造 runtime 参数，也不自动连接元素事件。

## 投递脚本与 UTF-8 剪贴板 fallback

优先使用当前环境已验证可靠的脚本写入方式；没有可靠写入接口时：

1. 将完整脚本以 **UTF-8** 保存为项目目录内的 `.js` 文件。
2. 将完整 UTF-8 文本写入系统剪贴板；自动剪贴板不可用时，请用户打开该 UTF-8 文件、全选复制，再粘贴到木疙瘩脚本窗口。不要逐字符输入，也不要把中文强制转成别的文件编码。
3. 粘贴后关闭脚本窗口并保存作品。
4. **保存并重载/重新加载作品**，再进入预览做持久化和行为验证。

**Ace 可见文本不是持久化证据。** 调用 Ace `setValue`、看到编辑器屏幕有字，或让隐藏 textarea 持有文本，都不能证明平台已经保存脚本。

## 预览 DOM 事件派发与回读

预览 iframe 中优先读取 `previewIframe.contentWindow.Mugeda.currentAni`。需要模拟交互时，通过运行时对象的 `obj.dom` 派发真实 DOM 事件，而不是只直接调用业务 handler：

```js
var node = objects.action.dom;
node.dispatchEvent(new MouseEvent("click", {
  bubbles: true,
  cancelable: true,
  view: node.ownerDocument.defaultView
}));
```

跨 iframe 执行时，用该 iframe 的 `contentWindow.MouseEvent` 构造事件。派发后必须回读 `Mugeda.currentAni` 中的真实对象属性，确认点击确实改变状态；必要时同时检查截图。离线 fake-object 测试只证明通用逻辑，不证明当前木疙瘩 UI 或线上保存成功。

最终验收顺序：投递脚本 → 保存 → 重载作品 → 新预览中确认脚本仍存在 → 派发 DOM 事件 → 回读对象状态。任何一步未完成，都不能宣称持久化或在线端到端验证通过。

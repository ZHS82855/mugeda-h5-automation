/* 木疙瘩舞台脚本 · 交互配方库
 * 用法：按需取用下面的代码块拼进一个 IIFE，改 NAMES / 参数即可。
 * 量纲：alpha 用 0–1（运行时），不是 IDE 面板的 0–100。
 * 铁律：脚本按「元素名称」取对象，先确认名字，再谈逻辑。
 */

/* ============ 0. 外壳（每个脚本都要） ============ */
(function boot() {
  var api = null;
  try { api = (window.Mugeda && window.Mugeda.currentAni) || null; } catch (e) {}
  if (!api && typeof mugeda !== "undefined") api = mugeda;
  if (!api) { setTimeout(boot, 100); return; }      // 播放器还没就绪，重试

  function init() {
    var scene = api.scene;

    /* ---------- 1. 取对象 + 校验（缺名字直接退出，别硬跑） ---------- */
    var NAMES = { a: "粉车", b: "蓝车", tip: "警示文字", bang: "感叹号" };
    var o = {}, miss = [];
    Object.keys(NAMES).forEach(function (k) {
      o[k] = scene.getObjectByName(NAMES[k]);
      if (!o[k]) miss.push(NAMES[k]);
    });
    if (miss.length) { console.warn("[脚本] 找不到：", miss.join("、")); return; }

    /* ---------- 2. 批量摆放（先尺寸后位置，避免中心缩放带动 left/top） ---------- */
    // [对象, 左, 上, 宽, 高]
    [ [o.a, 7, 184, 109, 80],
      [o.b, 394, 184, 109, 80] ].forEach(function (r) {
      r[0].width = r[3]; r[0].height = r[4];
      r[0].left  = r[1]; r[0].top    = r[2];
    });

    /* ---------- 3. 点击步进 + 临界钳制（"两车相撞"型） ---------- */
    var A_START = 7, A_STOP = 140, B_START = 394, B_STOP = 255, STEP = 8;
    var ax = A_START, bx = B_START, locked = false;
    function step() {
      if (locked) return;
      var na = Math.min(ax + STEP, A_STOP);
      var nb = Math.max(bx - STEP, B_STOP);
      if (na === A_STOP || nb === B_STOP) { na = A_STOP; nb = B_STOP; }  // 吸附
      ax = na; bx = nb;
      o.a.left = ax; o.b.left = bx;
      if (ax === A_STOP) locked = true;      // 到临界锁死
    }
    o.a.addEventListener("click", step);
    o.b.addEventListener("click", step);

    /* ---------- 4. 显隐 / 淡入淡出 ---------- */
    // 直接切：o.tip.visible = true;
    // 淡入（12 帧 ≈ 1s，步长按需改）
    function fadeIn(el, ms) {
      var t0 = new Date().getTime(), dur = ms || 300;
      el.visible = true; el.alpha = 0;
      var h = setInterval(function () {
        var p = Math.min((new Date().getTime() - t0) / dur, 1);
        el.alpha = p;
        if (p >= 1) clearInterval(h);
      }, 30);
    }

    /* ---------- 5. 闪烁（提示 / 警示） ---------- */
    var blinkTimer = null;
    function blink(el, ms) {
      if (blinkTimer) clearInterval(blinkTimer);
      var on = true;
      blinkTimer = setInterval(function () { on = !on; el.alpha = on ? 1 : 0; }, ms || 380);
    }

    /* ---------- 6. 拖拽（鼠标 + 触摸通用） ---------- */
    function draggable(el, bounds) {
      var sx = 0, sy = 0, ox = 0, oy = 0, down = false;
      el.addEventListener("mousedown", function (e) {
        down = true; sx = e.inputX; sy = e.inputY; ox = el.left; oy = el.top;
        e.preventDefault();
      });
      el.addEventListener("mousemove", function (e) {
        if (!down) return;
        var l = ox + (e.inputX - sx), t = oy + (e.inputY - sy);
        if (bounds) {
          l = Math.max(bounds[0], Math.min(l, bounds[2] - el.width));
          t = Math.max(bounds[1], Math.min(t, bounds[3] - el.height));
        }
        el.left = l; el.top = t;
      });
      el.addEventListener("mouseup", function () { down = false; });
      el.addEventListener("touchend", function () { down = false; });
    }

    /* ---------- 7. 计数通关（点对 N 次解锁） ---------- */
    var hits = 0, NEED = 5;
    function hit() {
      hits++;
      if (hits >= NEED) { /* 解锁：fadeIn(o.tip, 300); */ }
    }

    /* ---------- 8. 顺序判定（必须按顺序点） ---------- */
    var seq = ["a", "b", "bang"], idx = 0;
    function checkOrder(key) {
      if (key === seq[idx]) { idx++; if (idx === seq.length) { /* 全对 */ } }
      else { idx = 0; /* 重置并给错误反馈 */ }
    }

    /* ---------- 9. 跳页 / 跳帧 ---------- */
    // scene.gotoPage(1);                 // 下一页开头（带默认翻页效果）
    // scene.gotoPage(1, {transition:"fadein", exit:"none", duration:600});
    // scene.gotoAndPlay(30);             // 本页第 30 帧起播
    // scene.gotoAndPause(scene.getFrameidByName("结果页"));

    /* ---------- 10. 自动播放 / 定时序列 ---------- */
    // var i = 0, frames = [[0,"a"],[800,"b"],[1600,"tip"]];
    // var t = setInterval(function(){
    //   if (i >= frames.length) { clearInterval(t); return; }
    //   var it = frames[i++]; o[it[1]].visible = true;
    // }, 800);

    /* ---------- 11. 片段循环（局部循环一段动画） ---------- */
    // scene.setSegment("loop1", 0, 15, true);
    // scene.playSegment("loop1");

    /* ---------- 初始化状态 ---------- */
    o.tip.alpha = 0;
    o.bang.alpha = 0;
    o.tip.visible = true;      // visible 管"存不存在"，alpha 管"看不看得见"
    o.bang.visible = true;
  }

  // 守卫：renderready 可能已经触发过了
  if (api.scene) init();
  else api.addEventListener("renderready", init);
})();

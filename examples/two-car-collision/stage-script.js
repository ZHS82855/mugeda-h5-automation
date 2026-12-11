/* Historical regression behavior, scoped to this example. Load the generic runtime first. */
(function (root) {
  "use strict";

  if (!root || typeof root.bootMugedaRuntime !== "function") {
    throw new Error("Load the generic Mugeda runtime before the two-car regression example.");
  }

  root.bootMugedaRuntime({
    id: "two-car-collision-regression",
    names: {
      a: "粉车",
      b: "蓝车",
      tip: "警示文字",
      bang: "感叹号"
    },
    layout: [
      { key: "a", width: 109, height: 80, left: 7, top: 184 },
      { key: "b", width: 109, height: 80, left: 394, top: 184 }
    ],
    init: function (scene, objects, runtime) {
      var A_STOP = 140;
      var B_STOP = 255;
      var STEP = 8;
      var ax = 7;
      var bx = 394;
      var locked = false;

      function step() {
        if (locked) return;
        var nextA = Math.min(ax + STEP, A_STOP);
        var nextB = Math.max(bx - STEP, B_STOP);
        if (nextA === A_STOP || nextB === B_STOP) {
          nextA = A_STOP;
          nextB = B_STOP;
        }
        ax = nextA;
        bx = nextB;
        objects.a.left = ax;
        objects.b.left = bx;
        if (ax === A_STOP) locked = true;
      }

      runtime.on(objects.a, "click", step);
      runtime.on(objects.b, "click", step);
      objects.tip.alpha = 0;
      objects.bang.alpha = 0;
      objects.tip.visible = true;
      objects.bang.visible = true;
    }
  });
}(typeof window !== "undefined" ? window : this));

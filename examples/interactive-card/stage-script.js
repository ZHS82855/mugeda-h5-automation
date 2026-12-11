/* Example configuration only. Load assets/stage-script-template.js first. */
(function (root) {
  "use strict";

  if (!root || typeof root.bootMugedaRuntime !== "function") {
    throw new Error("Load the generic Mugeda runtime before the interactive-card example.");
  }

  root.bootMugedaRuntime({
    id: "interactive-card-example",
    names: {
      button: "ToggleButton",
      message: "Message"
    },
    layout: [
      { key: "message", width: 256, height: 60, left: 32, top: 258 },
      { key: "button", width: 180, height: 56, left: 70, top: 356 }
    ],
    init: function (scene, objects, runtime) {
      objects.message.visible = true;
      objects.message.alpha = 0;
      runtime.on(objects.button, "click", function () {
        objects.message.alpha = objects.message.alpha > 0 ? 0 : 1;
      });
    }
  });
}(typeof window !== "undefined" ? window : this));

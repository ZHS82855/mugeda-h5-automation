/* Generic Mugeda runtime template. Fill the config passed to bootMugedaRuntime. */
(function (root) {
  "use strict";

  var instances = Object.create(null);
  var pendingBoots = Object.create(null);
  var RETRY_DELAY = 100;
  var MAX_API_RETRIES = 100;

  function noop() {}

  function warn(id, message) {
    if (root.console && typeof root.console.warn === "function") {
      root.console.warn("[MugedaRuntime" + (id ? ":" + id : "") + "] " + message);
    }
  }

  function removeItem(list, item) {
    var index = list.indexOf(item);
    if (index !== -1) list.splice(index, 1);
  }

  function runtimeId(config) {
    return String(config.id || "default");
  }

  function inertController(id) {
    var disposed = false;
    var controller = {
      id: id,
      on: function () { return noop; },
      every: function () { return noop; },
      dispose: function () {
        if (disposed) return;
        disposed = true;
        if (instances[id] === controller) delete instances[id];
      }
    };
    instances[id] = controller;
    return controller;
  }

  function activeController(api, scene, objects, id) {
    var listeners = [];
    var timers = [];
    var disposed = false;
    var controller = { id: id, api: api, scene: scene, objects: objects };

    controller.on = function (element, type, callback) {
      if (disposed || !element || typeof element.addEventListener !== "function") return noop;
      var active = true;
      var record = { element: element, type: type, callback: callback, off: null };
      function off() {
        if (!active) return;
        active = false;
        if (typeof element.removeEventListener === "function") {
          element.removeEventListener(type, callback);
        }
        removeItem(listeners, record);
      }
      record.off = off;
      element.addEventListener(type, callback);
      listeners.push(record);
      return off;
    };

    controller.every = function (callback, milliseconds) {
      if (disposed) return noop;
      var active = true;
      var record = { id: null, cancel: null };
      function cancel() {
        if (!active) return;
        active = false;
        root.clearInterval(record.id);
        removeItem(timers, record);
      }
      record.cancel = cancel;
      record.id = root.setInterval(callback, milliseconds);
      timers.push(record);
      return cancel;
    };

    controller.dispose = function () {
      if (disposed) return;
      disposed = true;
      listeners.slice().forEach(function (record) { record.off(); });
      timers.slice().forEach(function (record) { record.cancel(); });
      if (instances[id] === controller) delete instances[id];
    };

    instances[id] = controller;
    return controller;
  }

  function applyLayout(objects, layout) {
    (layout || []).forEach(function (row) {
      var element = objects[row.key];
      if (!element) return;
      if (typeof row.width !== "undefined") element.width = row.width;
      if (typeof row.height !== "undefined") element.height = row.height;
      if (typeof row.left !== "undefined") element.left = row.left;
      if (typeof row.top !== "undefined") element.top = row.top;
    });
  }

  function createMugedaRuntime(api, config) {
    config = config || {};
    var id = runtimeId(config);
    cancelPendingBoot(id);
    if (instances[id]) instances[id].dispose();

    var scene = api && api.scene;
    if (!scene || typeof scene.getObjectByName !== "function") {
      warn(id, "Scene is unavailable; controller is inert.");
      return inertController(id);
    }

    var names = config.names || {};
    var objects = {};
    var missing = [];
    Object.keys(names).forEach(function (key) {
      var name = names[key];
      var element = scene.getObjectByName(name);
      if (element) objects[key] = element;
      else missing.push(key + "=\"" + name + "\"");
    });

    if (missing.length) {
      warn(id, "Missing objects: " + missing.join(", ") + "; controller is inert.");
      return inertController(id);
    }

    var controller = activeController(api, scene, objects, id);
    applyLayout(objects, config.layout);
    if (typeof config.init === "function") {
      try {
        config.init(scene, objects, controller);
      } catch (error) {
        controller.dispose();
        throw error;
      }
    }
    return controller;
  }

  function currentApi() {
    var api = null;
    try { api = (root.Mugeda && root.Mugeda.currentAni) || null; } catch (ignore) {}
    if (!api) {
      try { api = root.mugeda || null; } catch (ignoreFallback) {}
    }
    return api;
  }

  function isCurrentBoot(boot) {
    return !boot.cancelled && pendingBoots[boot.id] === boot;
  }

  function clearBoot(boot) {
    if (boot.cancelled) return;
    boot.cancelled = true;
    if (pendingBoots[boot.id] === boot) delete pendingBoots[boot.id];
    if (boot.retryId !== null) {
      root.clearTimeout(boot.retryId);
      boot.retryId = null;
    }
    if (boot.renderHandler && boot.api && typeof boot.api.removeEventListener === "function") {
      boot.api.removeEventListener("renderready", boot.renderHandler);
    }
    boot.renderHandler = null;
    boot.api = null;
  }

  function cancelPendingBoot(id) {
    var boot = pendingBoots[id];
    if (boot) clearBoot(boot);
  }

  function bootMugedaRuntime(config) {
    config = config || {};
    var id = runtimeId(config);
    var retries = 0;
    var started = false;
    var boot = {
      id: id,
      cancelled: false,
      retryId: null,
      api: null,
      renderHandler: null
    };
    cancelPendingBoot(id);
    pendingBoots[id] = boot;

    function startWithApi() {
      if (started || !isCurrentBoot(boot) || boot.renderHandler) return null;
      var api = boot.api;
      if (api.scene) {
        started = true;
        clearBoot(boot);
        return createMugedaRuntime(api, config);
      }
      if (typeof api.addEventListener !== "function") {
        started = true;
        clearBoot(boot);
        warn(config.id, "Scene is absent and renderready cannot be observed.");
        return null;
      }
      boot.renderHandler = function () {
        if (started || !isCurrentBoot(boot)) return;
        started = true;
        var readyApi = boot.api;
        clearBoot(boot);
        if (readyApi.scene) createMugedaRuntime(readyApi, config);
        else warn(config.id, "renderready fired without a scene.");
      };
      api.addEventListener("renderready", boot.renderHandler);
      return null;
    }

    function attempt() {
      if (started || !isCurrentBoot(boot) || boot.renderHandler) return null;
      boot.retryId = null;
      boot.api = currentApi();
      if (boot.api) return startWithApi();
      if (retries >= MAX_API_RETRIES) {
        started = true;
        clearBoot(boot);
        warn(config.id, "API unavailable after " + MAX_API_RETRIES + " retries.");
        return null;
      }
      retries += 1;
      boot.retryId = root.setTimeout(attempt, RETRY_DELAY);
      return null;
    }

    return attempt();
  }

  root.createMugedaRuntime = createMugedaRuntime;
  root.bootMugedaRuntime = bootMugedaRuntime;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      createMugedaRuntime: createMugedaRuntime,
      bootMugedaRuntime: bootMugedaRuntime
    };
  }
}(typeof window !== "undefined" ? window : this));

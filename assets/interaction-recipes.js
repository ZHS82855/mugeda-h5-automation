/* Explicit, reusable interaction recipes. Loading this file installs no behavior. */
(function (root) {
  "use strict";

  function noop() {}

  function finiteNumber(value, fallback) {
    return typeof value === "number" && isFinite(value) ? value : fallback;
  }

  function clamp(value, minimum, maximum) {
    return Math.max(minimum, Math.min(maximum, value));
  }

  function fade(runtime, element, options) {
    options = options || {};
    var from = clamp(finiteNumber(options.from, finiteNumber(element.alpha, 0)), 0, 1);
    var to = clamp(finiteNumber(options.to, 1), 0, 1);
    var duration = Math.max(0, finiteNumber(options.duration, 300));
    var interval = Math.max(1, finiteNumber(options.interval, 30));
    var elapsed = 0;
    var cancel = noop;
    var completed = false;

    function complete() {
      if (completed) return;
      completed = true;
      if (typeof options.onComplete === "function") options.onComplete(element);
    }
    function stop() { cancel(); }

    element.visible = true;
    element.alpha = from;
    if (duration === 0) {
      element.alpha = to;
      complete();
      return stop;
    }

    cancel = runtime.every(function () {
      elapsed += interval;
      var progress = Math.min(elapsed / duration, 1);
      element.alpha = clamp(from + (to - from) * progress, 0, 1);
      if (progress >= 1) {
        stop();
        complete();
      }
    }, interval);
    return stop;
  }

  function blink(runtime, element, options) {
    options = options || {};
    var interval = Math.max(1, finiteNumber(options.interval, 380));
    var onAlpha = clamp(finiteNumber(options.onAlpha, 1), 0, 1);
    var offAlpha = clamp(finiteNumber(options.offAlpha, 0), 0, 1);
    var showing = true;
    element.alpha = onAlpha;
    var cancel = runtime.every(function () {
      showing = !showing;
      element.alpha = showing ? onAlpha : offAlpha;
    }, interval);
    return function stop() { cancel(); };
  }

  function eventPoint(event) {
    var point = event;
    if (event.touches && event.touches.length) point = event.touches[0];
    else if (event.changedTouches && event.changedTouches.length) point = event.changedTouches[0];
    var x = finiteNumber(point.inputX, finiteNumber(point.clientX, point.pageX));
    var y = finiteNumber(point.inputY, finiteNumber(point.clientY, point.pageY));
    return typeof x === "number" && typeof y === "number" && isFinite(x) && isFinite(y) ? { x: x, y: y } : null;
  }

  function preventDefault(event) {
    if (event && typeof event.preventDefault === "function") event.preventDefault();
  }

  function makeDraggable(runtime, element, bounds) {
    var startX = 0;
    var startY = 0;
    var originLeft = 0;
    var originTop = 0;
    var dragging = false;
    var detached = false;
    var removers = [];

    function on(type, handler) {
      removers.push(runtime.on(element, type, handler));
    }
    function start(event) {
      var point = eventPoint(event || {});
      if (!point) return;
      preventDefault(event);
      dragging = true;
      startX = point.x;
      startY = point.y;
      originLeft = finiteNumber(element.left, 0);
      originTop = finiteNumber(element.top, 0);
    }
    function move(event) {
      if (!dragging) return;
      var point = eventPoint(event || {});
      if (!point) return;
      preventDefault(event);
      var left = originLeft + point.x - startX;
      var top = originTop + point.y - startY;
      if (bounds) {
        var leftBound = Array.isArray(bounds) ? bounds[0] : bounds.left;
        var topBound = Array.isArray(bounds) ? bounds[1] : bounds.top;
        var rightBound = Array.isArray(bounds) ? bounds[2] : bounds.right;
        var bottomBound = Array.isArray(bounds) ? bounds[3] : bounds.bottom;
        left = clamp(left, leftBound, rightBound - finiteNumber(element.width, 0));
        top = clamp(top, topBound, bottomBound - finiteNumber(element.height, 0));
      }
      element.left = left;
      element.top = top;
    }
    function end() { dragging = false; }
    function detach() {
      if (detached) return;
      detached = true;
      removers.slice().forEach(function (remove) { remove(); });
      removers.length = 0;
      end();
    }

    on("mousedown", start);
    on("mousemove", move);
    on("mouseup", end);
    on("mouseleave", end);
    on("touchstart", start);
    on("touchmove", move);
    on("touchend", end);
    on("touchcancel", end);
    return detach;
  }

  function stepProperty(element, property, amount, minimum, maximum) {
    var distance = finiteNumber(amount, 1);
    var low = finiteNumber(minimum, -Infinity);
    var high = finiteNumber(maximum, Infinity);
    return function step(direction) {
      var sign = finiteNumber(direction, 1);
      var value = finiteNumber(element[property], 0) + distance * sign;
      element[property] = clamp(value, low, high);
      return element[property];
    };
  }

  function sequenceMatcher(sequence, onComplete, onReset) {
    var expected = (sequence || []).slice();
    var index = 0;
    function match(key) {
      if (key !== expected[index]) {
        index = 0;
        if (typeof onReset === "function") onReset(key);
        return false;
      }
      index += 1;
      if (index === expected.length) {
        index = 0;
        if (typeof onComplete === "function") onComplete();
      }
      return true;
    }
    match.progress = function () { return index; };
    match.reset = function () { index = 0; };
    return match;
  }

  function countTo(target, onComplete, onChange) {
    var goal = Math.max(0, finiteNumber(target, 0));
    var current = 0;
    var completed = false;
    function count(amount) {
      var previous = current;
      current = clamp(current + finiteNumber(amount, 1), 0, goal);
      if (current !== previous && typeof onChange === "function") onChange(current, goal);
      if (current >= goal && !completed) {
        completed = true;
        if (typeof onComplete === "function") onComplete(current);
      }
      return current;
    }
    count.value = function () { return current; };
    count.reset = function (value) {
      current = clamp(finiteNumber(value, 0), 0, goal);
      completed = false;
      return current;
    };
    return count;
  }

  var recipes = {
    clamp: clamp,
    fade: fade,
    blink: blink,
    makeDraggable: makeDraggable,
    stepProperty: stepProperty,
    sequenceMatcher: sequenceMatcher,
    countTo: countTo
  };
  Object.keys(recipes).forEach(function (key) { root[key] = recipes[key]; });
  root.MugedaInteractionRecipes = recipes;
  if (typeof module !== "undefined" && module.exports) module.exports = recipes;
}(typeof window !== "undefined" ? window : this));

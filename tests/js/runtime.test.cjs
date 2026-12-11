'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../..');
const runtimePath = path.join(root, 'assets/stage-script-template.js');
const recipesPath = path.join(root, 'assets/interaction-recipes.js');
const docsPath = path.join(root, 'references/runtime-scripting.md');
const runtimeSource = fs.existsSync(runtimePath) ? fs.readFileSync(runtimePath, 'utf8') : '';
const recipesSource = fs.existsSync(recipesPath) ? fs.readFileSync(recipesPath, 'utf8') : '';

function fakeTimers() {
  let now = 0;
  let nextId = 1;
  const timers = new Map();

  function add(callback, delay, repeat) {
    const id = nextId++;
    const wait = Math.max(0, Number(delay) || 0);
    timers.set(id, { callback, at: now + wait, delay: wait, repeat });
    return id;
  }
  function remove(id) {
    timers.delete(id);
  }
  function next() {
    return Array.from(timers.entries())
      .sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
  }
  function runNext() {
    const entry = next();
    if (!entry) return false;
    const [id, timer] = entry;
    now = timer.at;
    if (timer.repeat) timer.at += timer.delay;
    else timers.delete(id);
    timer.callback();
    return true;
  }
  function tick(milliseconds) {
    const target = now + milliseconds;
    let entry = next();
    while (entry && entry[1].at <= target) {
      const [id, timer] = entry;
      now = timer.at;
      if (timer.repeat) timer.at += timer.delay;
      else timers.delete(id);
      timer.callback();
      entry = next();
    }
    now = target;
  }
  return {
    setTimeout(callback, delay) { return add(callback, delay, false); },
    clearTimeout: remove,
    setInterval(callback, delay) { return add(callback, delay, true); },
    clearInterval: remove,
    runNext,
    tick,
    pendingCount() { return timers.size; },
    delays() { return Array.from(timers.values()).map(timer => timer.delay); },
    nextCallback() { const entry = next(); return entry ? entry[1].callback : null; }
  };
}

function fakeEventTarget() {
  const listeners = Object.create(null);
  return {
    addEventListener(type, callback) {
      if (!listeners[type]) listeners[type] = [];
      listeners[type].push(callback);
    },
    removeEventListener(type, callback) {
      const list = listeners[type] || [];
      const index = list.indexOf(callback);
      if (index !== -1) list.splice(index, 1);
    },
    dispatch(type, event) {
      const value = event || {};
      if (!value.preventDefault) {
        value.preventDefault = function preventDefault() { value.defaultPrevented = true; };
      }
      (listeners[type] || []).slice().forEach(callback => callback(value));
      return value;
    },
    listenersFor(type) { return (listeners[type] || []).slice(); },
    listenerCount(type) {
      if (type) return (listeners[type] || []).length;
      return Object.keys(listeners).reduce((sum, key) => sum + listeners[key].length, 0);
    }
  };
}

function fakeObject(name, order) {
  const values = { alpha: 1, visible: true, left: 0, top: 0, width: 0, height: 0 };
  const object = fakeEventTarget();
  object.name = name;
  Object.keys(values).forEach(property => {
    Object.defineProperty(object, property, {
      configurable: true,
      enumerable: true,
      get() { return values[property]; },
      set(value) {
        if (order && ['width', 'height', 'left', 'top'].includes(property)) order.push(property);
        values[property] = value;
      }
    });
  });
  return object;
}

function fakeScene(objects, lookups) {
  return {
    getObjectByName(name) {
      if (lookups) lookups.push(name);
      return Object.prototype.hasOwnProperty.call(objects, name) ? objects[name] : null;
    }
  };
}

function fakeApi(scene) {
  const api = fakeEventTarget();
  api.scene = scene;
  return api;
}

function createHarness() {
  const timers = fakeTimers();
  const warnings = [];
  const sandbox = {
    console: {
      warn(...args) { warnings.push(args.join(' ')); },
      log() {},
      error(...args) { warnings.push(args.join(' ')); }
    },
    setTimeout: timers.setTimeout,
    clearTimeout: timers.clearTimeout,
    setInterval: timers.setInterval,
    clearInterval: timers.clearInterval
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(runtimeSource, sandbox, { filename: runtimePath });
  vm.runInContext(recipesSource, sandbox, { filename: recipesPath });
  return { sandbox, runtime: sandbox, recipes: sandbox, timers, warnings };
}

function createController(harness, objects) {
  const sceneObjects = objects || {};
  const api = fakeApi(fakeScene(sceneObjects));
  return harness.runtime.createMugedaRuntime(api, {
    id: 'recipe-host', names: {}, layout: [], init() {}
  });
}

test('resolves every arbitrary name before layout and init, then applies size before position', () => {
  const h = createHarness();
  const order = [];
  const lookups = [];
  const hero = fakeObject('hero', order);
  const label = fakeObject('label');
  const scene = fakeScene({ Hero: hero, Label: label }, lookups);
  let initOrder = null;

  const controller = h.runtime.createMugedaRuntime(fakeApi(scene), {
    id: 'arbitrary-card',
    names: { hero: 'Hero', label: 'Label' },
    layout: [{ key: 'hero', left: 12, top: 20, width: 100, height: 50 }],
    init(sceneArgument, objects, runtime) {
      assert.equal(sceneArgument, scene);
      assert.equal(objects.hero, hero);
      assert.equal(objects.label, label);
      assert.deepEqual(lookups, ['Hero', 'Label']);
      initOrder = order.slice();
      runtime.on(objects.hero, 'click', () => { objects.hero.alpha = 1; });
    }
  });

  hero.alpha = 0.25;
  assert.deepEqual(order.slice(0, 4), ['width', 'height', 'left', 'top']);
  assert.deepEqual(initOrder, ['width', 'height', 'left', 'top']);
  assert.equal(hero.width, 100);
  assert.equal(hero.height, 50);
  assert.equal(hero.left, 12);
  assert.equal(hero.top, 20);
  hero.dispatch('click');
  assert.equal(hero.alpha, 1);
  controller.dispose();
});

test('reports all missing names and returns an inert idempotent controller without init or layout', () => {
  const h = createHarness();
  const present = fakeObject('present');
  const scene = fakeScene({ Present: present });
  let initialized = false;
  const controller = h.runtime.createMugedaRuntime(fakeApi(scene), {
    id: 'missing-card',
    names: { first: 'Missing A', second: 'Missing B', present: 'Present' },
    layout: [{ key: 'present', left: 99, top: 99, width: 99, height: 99 }],
    init() { initialized = true; }
  });

  assert.equal(initialized, false);
  assert.equal(present.width, 0);
  assert.equal(present.left, 0);
  assert.match(h.warnings.join('\n'), /Missing A/);
  assert.match(h.warnings.join('\n'), /Missing B/);
  assert.doesNotMatch(h.warnings.join('\n'), /Missing objects[^\n]*Present/);

  const off = controller.on(present, 'click', () => { throw new Error('inert listener attached'); });
  const stop = controller.every(() => { throw new Error('inert timer attached'); }, 10);
  assert.equal(typeof off, 'function');
  assert.equal(typeof stop, 'function');
  assert.equal(present.listenerCount(), 0);
  assert.equal(h.timers.pendingCount(), 0);
  off();
  stop();
  controller.dispose();
  controller.dispose();
});

test('on and every support explicit cancellation and dispose removes all remaining resources', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  let firstClicks = 0;
  let secondClicks = 0;
  let firstTicks = 0;
  let secondTicks = 0;
  let removeFirstListener;
  let stopFirstTimer;
  const controller = h.runtime.createMugedaRuntime(fakeApi(fakeScene({ Hero: hero })), {
    id: 'cleanup-card', names: { hero: 'Hero' }, layout: [],
    init(scene, objects, runtime) {
      removeFirstListener = runtime.on(hero, 'click', () => { firstClicks += 1; });
      runtime.on(hero, 'click', () => { secondClicks += 1; });
      stopFirstTimer = runtime.every(() => { firstTicks += 1; }, 25);
      runtime.every(() => { secondTicks += 1; }, 50);
    }
  });

  assert.equal(h.timers.pendingCount(), 2);
  removeFirstListener();
  stopFirstTimer();
  hero.dispatch('click');
  h.timers.runNext();
  assert.equal(firstClicks, 0);
  assert.equal(secondClicks, 1);
  assert.equal(firstTicks, 0);
  assert.equal(secondTicks, 1);
  assert.equal(h.timers.pendingCount(), 1);

  controller.dispose();
  controller.dispose();
  hero.dispatch('click');
  assert.equal(secondClicks, 1);
  assert.equal(hero.listenerCount(), 0);
  assert.equal(h.timers.pendingCount(), 0);
  removeFirstListener();
  stopFirstTimer();
});

test('same-id reinitialization disposes the old controller and stale disposal cannot hurt the new one', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  const api = fakeApi(fakeScene({ Hero: hero }));
  let oldClicks = 0;
  let newClicks = 0;
  const oldController = h.runtime.createMugedaRuntime(api, {
    id: 'shared-id', names: { hero: 'Hero' }, layout: [],
    init(scene, objects, runtime) {
      runtime.on(hero, 'click', () => { oldClicks += 1; });
      runtime.every(() => {}, 20);
    }
  });
  const newController = h.runtime.createMugedaRuntime(api, {
    id: 'shared-id', names: { hero: 'Hero' }, layout: [],
    init(scene, objects, runtime) {
      runtime.on(hero, 'click', () => { newClicks += 1; });
    }
  });

  assert.notEqual(oldController, newController);
  assert.equal(h.timers.pendingCount(), 0);
  hero.dispatch('click');
  assert.equal(oldClicks, 0);
  assert.equal(newClicks, 1);
  oldController.dispose();
  hero.dispatch('click');
  assert.equal(newClicks, 2);
  newController.dispose();
});

test('boot starts synchronously when Mugeda.currentAni already has a scene', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  const api = fakeApi(fakeScene({ Hero: hero }));
  h.sandbox.Mugeda = { currentAni: api };
  let initializations = 0;
  const controller = h.runtime.bootMugedaRuntime({
    id: 'ready-boot', names: { hero: 'Hero' }, layout: [],
    init() { initializations += 1; }
  });
  assert.equal(initializations, 1);
  assert.equal(api.listenerCount('renderready'), 0);
  assert.equal(h.timers.pendingCount(), 0);
  assert.equal(typeof controller.dispose, 'function');
  controller.dispose();
});

test('boot falls back to mugeda and subscribes to renderready exactly once when scene is absent', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  const api = fakeApi(null);
  h.sandbox.mugeda = api;
  let initializations = 0;
  h.runtime.bootMugedaRuntime({
    id: 'event-boot', names: { hero: 'Hero' }, layout: [],
    init() { initializations += 1; }
  });

  assert.equal(initializations, 0);
  assert.equal(api.listenerCount('renderready'), 1);
  assert.equal(h.timers.pendingCount(), 0);
  api.scene = fakeScene({ Hero: hero });
  api.dispatch('renderready');
  api.dispatch('renderready');
  assert.equal(initializations, 1);
  assert.equal(api.listenerCount('renderready'), 0);
  assert.equal(hero.listenerCount(), 0);
});

test('boot retries a temporarily missing API after 100 ms and then starts normally', () => {
  const h = createHarness();
  let currentApi = null;
  h.sandbox.Mugeda = { get currentAni() { return currentApi; } };
  let initializations = 0;
  h.runtime.bootMugedaRuntime({ id: 'retry-boot', names: {}, layout: [], init() { initializations += 1; } });

  assert.equal(initializations, 0);
  assert.deepEqual(h.timers.delays(), [100]);
  currentApi = fakeApi(fakeScene({}));
  h.timers.runNext();
  assert.equal(initializations, 1);
  assert.equal(h.timers.pendingCount(), 0);
  assert.equal(h.warnings.length, 0);
});

test('boot stops after 100 API retries and emits a diagnostic without more timers', () => {
  const h = createHarness();
  h.sandbox.Mugeda = { currentAni: null };
  h.runtime.bootMugedaRuntime({ id: 'retry-limit', names: {}, layout: [], init() {} });

  for (let attempt = 1; attempt <= 100; attempt += 1) {
    assert.equal(h.timers.pendingCount(), 1, `retry ${attempt} should be scheduled`);
    h.timers.runNext();
  }
  assert.equal(h.timers.pendingCount(), 0);
  assert.equal(h.timers.runNext(), false);
  assert.match(h.warnings.join('\n'), /100/);
  assert.match(h.warnings.join('\n'), /Mugeda|API/i);
});

test('same-id pending renderready boot supersedes the old boot and stale callback', () => {
  const h = createHarness();
  const api = fakeApi(null);
  h.sandbox.Mugeda = { currentAni: api };
  const initializations = [];
  h.runtime.bootMugedaRuntime({
    id: 'pending-event-id', names: {}, layout: [], init() { initializations.push('first'); }
  });
  const staleRender = api.listenersFor('renderready')[0];
  h.runtime.bootMugedaRuntime({
    id: 'pending-event-id', names: {}, layout: [], init() { initializations.push('second'); }
  });

  api.scene = fakeScene({});
  staleRender();
  api.dispatch('renderready');
  assert.deepEqual(initializations, ['second']);
  assert.equal(api.listenerCount('renderready'), 0);
  assert.equal(h.timers.pendingCount(), 0);
});

test('ready same-id create invalidates a pending renderready boot without being disposed by it', () => {
  const h = createHarness();
  const oldApi = fakeApi(null);
  h.sandbox.Mugeda = { currentAni: oldApi };
  const initializations = [];
  h.runtime.bootMugedaRuntime({
    id: 'pending-event-create', names: {}, layout: [], init() { initializations.push('old'); }
  });
  const staleRender = oldApi.listenersFor('renderready')[0];

  const hero = fakeObject('hero');
  const newApi = fakeApi(fakeScene({ Hero: hero }));
  let clicks = 0;
  h.runtime.createMugedaRuntime(newApi, {
    id: 'pending-event-create', names: { hero: 'Hero' }, layout: [],
    init(scene, objects, runtime) {
      initializations.push('new');
      runtime.on(hero, 'click', () => { clicks += 1; });
    }
  });
  oldApi.scene = fakeScene({});
  staleRender();
  oldApi.dispatch('renderready');
  hero.dispatch('click');

  assert.deepEqual(initializations, ['new']);
  assert.equal(clicks, 1);
  assert.equal(oldApi.listenerCount('renderready'), 0);
});

test('same-id pending retry boot supersedes the old retry chain and stale callback', () => {
  const h = createHarness();
  let currentApi = null;
  h.sandbox.Mugeda = { get currentAni() { return currentApi; } };
  const initializations = [];
  h.runtime.bootMugedaRuntime({
    id: 'pending-retry-id', names: {}, layout: [], init() { initializations.push('first'); }
  });
  const staleRetry = h.timers.nextCallback();
  h.runtime.bootMugedaRuntime({
    id: 'pending-retry-id', names: {}, layout: [], init() { initializations.push('second'); }
  });

  currentApi = fakeApi(fakeScene({}));
  staleRetry();
  while (h.timers.runNext()) {}
  assert.deepEqual(initializations, ['second']);
  assert.equal(h.timers.pendingCount(), 0);
});

test('ready same-id create invalidates a pending retry chain and stale retry callback', () => {
  const h = createHarness();
  let currentApi = null;
  h.sandbox.Mugeda = { get currentAni() { return currentApi; } };
  const initializations = [];
  h.runtime.bootMugedaRuntime({
    id: 'pending-retry-create', names: {}, layout: [], init() { initializations.push('old'); }
  });
  const staleRetry = h.timers.nextCallback();

  const hero = fakeObject('hero');
  const newApi = fakeApi(fakeScene({ Hero: hero }));
  let clicks = 0;
  h.runtime.createMugedaRuntime(newApi, {
    id: 'pending-retry-create', names: { hero: 'Hero' }, layout: [],
    init(scene, objects, runtime) {
      initializations.push('new');
      runtime.on(hero, 'click', () => { clicks += 1; });
    }
  });
  currentApi = fakeApi(fakeScene({}));
  staleRetry();
  while (h.timers.runNext()) {}
  hero.dispatch('click');

  assert.deepEqual(initializations, ['new']);
  assert.equal(clicks, 1);
  assert.equal(h.timers.pendingCount(), 0);
});
test('clamp and stepProperty bound arbitrary numeric properties without installing behavior', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  hero.left = 20;
  assert.equal(h.recipes.clamp(5, 0, 10), 5);
  assert.equal(h.recipes.clamp(-1, 0, 10), 0);
  assert.equal(h.recipes.clamp(11, 0, 10), 10);
  const step = h.recipes.stepProperty(hero, 'left', 15, 0, 40);
  assert.equal(step(), 35);
  assert.equal(step(), 40);
  assert.equal(step(-1), 25);
  assert.equal(hero.listenerCount(), 0);
  assert.equal(h.timers.pendingCount(), 0);
});

test('fade animates alpha in the 0-1 range, completes once, and unregisters its timer', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  const controller = createController(h);
  let completions = 0;
  const stop = h.recipes.fade(controller, hero, {
    from: 0, to: 1, duration: 90, interval: 30,
    onComplete() { completions += 1; }
  });
  assert.equal(hero.visible, true);
  assert.equal(hero.alpha, 0);
  assert.equal(h.timers.pendingCount(), 1);
  h.timers.runNext();
  assert.ok(Math.abs(hero.alpha - 1 / 3) < 1e-9);
  h.timers.runNext();
  h.timers.runNext();
  h.timers.runNext();
  assert.equal(hero.alpha, 1);
  assert.equal(completions, 1);
  assert.equal(h.timers.pendingCount(), 0);
  stop();
  controller.dispose();
});

test('blink toggles configured alpha values and both stop and runtime.dispose clean up', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  const controller = createController(h);
  const stop = h.recipes.blink(controller, hero, { interval: 40, onAlpha: 0.8, offAlpha: 0.2 });
  assert.equal(hero.alpha, 0.8);
  h.timers.runNext();
  assert.equal(hero.alpha, 0.2);
  h.timers.runNext();
  assert.equal(hero.alpha, 0.8);
  stop();
  assert.equal(h.timers.pendingCount(), 0);

  h.recipes.blink(controller, hero, { interval: 40 });
  assert.equal(h.timers.pendingCount(), 1);
  controller.dispose();
  controller.dispose();
  assert.equal(h.timers.pendingCount(), 0);
});

test('makeDraggable handles mouse and touch, clamps bounds, and is fully disposable', () => {
  const h = createHarness();
  const hero = fakeObject('hero');
  hero.width = 20;
  hero.height = 10;
  hero.left = 5;
  hero.top = 5;
  const controller = createController(h);
  h.recipes.makeDraggable(controller, hero, [0, 0, 100, 80]);

  const down = hero.dispatch('mousedown', { inputX: 5, inputY: 5 });
  hero.dispatch('mousemove', { inputX: 95, inputY: 90 });
  assert.equal(down.defaultPrevented, true);
  assert.equal(hero.left, 80);
  assert.equal(hero.top, 70);
  hero.dispatch('mouseup');
  hero.dispatch('mousemove', { inputX: 0, inputY: 0 });
  assert.equal(hero.left, 80);
  assert.equal(hero.top, 70);

  hero.dispatch('touchstart', { touches: [{ inputX: 80, inputY: 70 }] });
  hero.dispatch('touchmove', { touches: [{ inputX: -10, inputY: -10 }] });
  assert.equal(hero.left, 0);
  assert.equal(hero.top, 0);
  hero.dispatch('touchend');
  controller.dispose();
  assert.equal(hero.listenerCount(), 0);
});

test('sequenceMatcher resets mismatches and reports a completed arbitrary sequence', () => {
  const h = createHarness();
  let completions = 0;
  let resets = 0;
  const match = h.recipes.sequenceMatcher(['north', 'east', 'south'], () => { completions += 1; }, () => { resets += 1; });
  assert.equal(match('north'), true);
  assert.equal(match.progress(), 1);
  assert.equal(match('west'), false);
  assert.equal(match.progress(), 0);
  assert.equal(resets, 1);
  assert.equal(match('north'), true);
  assert.equal(match('east'), true);
  assert.equal(match('south'), true);
  assert.equal(completions, 1);
  assert.equal(match.progress(), 0);
  match('north');
  match.reset();
  assert.equal(match.progress(), 0);
});

test('countTo supports explicit increments, completion once per cycle, and reset', () => {
  const h = createHarness();
  let completions = 0;
  const changes = [];
  const count = h.recipes.countTo(3, () => { completions += 1; }, value => { changes.push(value); });
  assert.equal(count(), 1);
  assert.equal(count(2), 3);
  assert.equal(count(), 3);
  assert.equal(completions, 1);
  assert.deepEqual(changes, [1, 3]);
  count.reset();
  assert.equal(count.value(), 0);
  assert.equal(count(), 1);
  assert.equal(count(2), 3);
  assert.equal(completions, 2);
});

test('runtime and recipes contain no historical auto-run logic, eval, or remote script loading', () => {
  [runtimeSource, recipesSource].forEach(source => {
    assert.ok(source.length > 0);
    assert.doesNotMatch(source, /\beval\s*\(/);
    assert.doesNotMatch(source, /\b(?:importScripts|appendChild)\s*\([^\n]*(?:script|\.js)/i);
    assert.doesNotMatch(source, /(?:src\s*=|fetch\s*\(|XMLHttpRequest|https?:\/\/)/i);
    ['粉车', '蓝车', '警示文字', '感叹号', 'A_START', 'B_START', 'A_STOP', 'B_STOP'].forEach(token => {
      assert.equal(source.includes(token), false, `historical token ${token}`);
    });
  });
  const h = createHarness();
  assert.equal(h.timers.pendingCount(), 0);
});

test('runtime delivery documentation covers persistence and preview verification requirements', () => {
  const docs = fs.existsSync(docsPath) ? fs.readFileSync(docsPath, 'utf8') : '';
  ['bootMugedaRuntime', 'createMugedaRuntime', 'dispose', 'init', 'UTF-8', 'Ace', 'dispatchEvent'].forEach(token => {
    assert.ok(docs.includes(token), `documentation should mention ${token}`);
  });
  assert.match(docs, /0\s*[–-]\s*1/);
  assert.match(docs, /弧度|radian/i);
  assert.match(docs, /剪贴板/);
  assert.match(docs, /保存[\s\S]*(?:重载|重新加载)/);
  assert.match(docs, /Ace[\s\S]*(?:不是|不能)[\s\S]*持久化/);
});

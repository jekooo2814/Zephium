import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

function documentWith(secure, topFrame = true) {
    const sent = [];
    const document = new EventTarget();
    const env = {
        location: {protocol: "https:"}, isSecureContext: secure,
        document, navigator: {userActivation: {isActive: false}},
        Event, EventTarget, CustomEvent, structuredClone, queueMicrotask, setTimeout() {},
        webkit: {messageHandlers: {zephiumNotice: {postMessage(data) {
            sent.push(JSON.parse(data));
        }}}}
    };
    env.top = topFrame ? env : {};
    env.window = env.self = env;
    for (const name of ["relay", "page"]) {
        const path = new URL("../crates/zephium-engine/src/host/notices/" + name + ".js", import.meta.url);
        vm.runInNewContext(readFileSync(path, "utf8"), env);
    }
    return {env, sent};
}

assert.equal(documentWith(false).env.Notification, undefined);
assert.equal(documentWith(true, false).env.Notification, undefined);
const {env, sent} = documentWith(true);
const Notice = env.Notification;
assert.throws(() => new Notice(), {name: "TypeError"});
assert.throws(() => new Notice(Symbol()), {name: "TypeError"});
assert.throws(() => new Notice("Invalid", {body: Symbol()}), {name: "TypeError"});
assert.throws(() => new Notice("Invalid", false), {name: "TypeError"});
assert.equal(new Notice("Empty", null).body, "");
assert.equal(new Notice("Explicit", {body: null}).body, "null");
const blocked = new Notice("Updates", {body: "Ready", data: 42});
let errors = 0;
blocked.onerror = () => errors++;
assert.equal(blocked.title, "Updates");
assert.equal(blocked.body, "Ready");
assert.equal(blocked.data, 42);
assert.equal(errors, 0);
await Promise.resolve();
assert.equal(errors, 1);
const payload = { items: [1] };
const snapshot = new Notice("Snapshot", {data: payload});
payload.items[0] = 2;
assert.equal(snapshot.data.items[0], 1);
assert.equal(Reflect.set(snapshot, "data", 3), false);
assert.equal(new Notice("Empty").data, null);
assert.throws(() => new Notice("Invalid", {data: () => {}}), {name: "DataCloneError"});
assert.equal(await Notice.requestPermission(), "default");
assert.deepEqual(sent, []);
env.navigator.userActivation.isActive = true;
const grant = Notice.requestPermission();
assert.deepEqual(sent, [["ask"]]);
env.__zephiumNoticeResult(0,"granted");
assert.equal(await grant,"granted");
const burst = Array.from({length:100}, (_,i) => new Notice("Page " + i,
    {body:"<a>plain</a>", icon:"https://elsewhere.test/unused"}));
await Promise.resolve();
assert.equal(sent.length, 2);
assert.deepEqual(sent.filter(row => row[0] === "show"), [["show",100,"Page 99","<a>plain</a>"]]);
const actions = [];
burst[99].onclick = () => actions.push("click");
burst[99].onclose = () => actions.push("close");
env.__zephiumNoticeResult(99, "click");
env.__zephiumNoticeResult(100, "click");
env.__zephiumNoticeResult(100, "close");
env.__zephiumNoticeResult(100, "click");
await Promise.resolve();
assert.deepEqual(actions, ["click","close"]);
const another = new Notice("more");
await Promise.resolve();
another.close();
assert.deepEqual(sent.at(-1), ["close",101]);

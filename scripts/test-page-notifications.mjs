import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";

function documentWith(secure, topFrame = true) {
    const sent = [];
    const document = new EventTarget();
    const env = {
        location: {protocol: "https:"}, isSecureContext: secure,
        document, navigator: {userActivation: {isActive: false}},
        Event, EventTarget, CustomEvent, queueMicrotask, setTimeout() {},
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
assert.equal(await Notice.requestPermission(), "default");
assert.deepEqual(sent, []);
env.navigator.userActivation.isActive = true;
const grant = Notice.requestPermission();
assert.deepEqual(sent, [["ask"]]);
env.__zephiumNoticeResult(0,"granted");
assert.equal(await grant,"granted");

// Replacing the active notification is internal, even for a subclass.
{
    const {env, sent} = documentWith(true);
    env.__zephiumNoticeResult(0, "granted");
    class CustomNotice extends env.Notification {
        close() { this.called = true; }
    }
    const first = new CustomNotice("First");
    let closed = 0;
    first.onclose = () => closed++;
    await Promise.resolve();
    const second = new env.Notification("Second");
    await Promise.resolve();
    assert.deepEqual(sent, [["show", 1, "First", ""], ["close", 1], ["show", 2, "Second", ""]]);
    assert.equal(closed, 1);
    assert.equal(first.called, undefined);
    second.close();
    assert.deepEqual(sent.at(-1), ["close", 2]);
}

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

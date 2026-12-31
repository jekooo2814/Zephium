// Main document only. A single live object per page, including during bursts.
(() => {
    if (location.protocol !== "https:" || !isSecureContext || top !== self) return;
    const send = (kind, ...args) => document.dispatchEvent(new CustomEvent("__zephiumNotice", {
        detail: JSON.stringify([kind, ...args])
    }));
    let permission = "default", pending, settle, current, next = 0, posted = 0, queued = false;
    const finish = (object) => {
        if (object !== current) return;
        current = undefined;
        queueMicrotask(() => object.dispatchEvent(new Event("close")));
    };
    const handler = (name) => {
        const callbacks = new WeakMap();
        function dispatch(event) {
            if (Reflect.apply(callbacks.get(this), this, [event]) === false) event.preventDefault();
        }
        return {
            get() { return callbacks.get(this) ?? null; },
            set(fn) {
                if (typeof fn === "function") {
                    if (!callbacks.has(this)) this.addEventListener(name, dispatch);
                    callbacks.set(this, fn);
                } else if (callbacks.delete(this)) {
                    this.removeEventListener(name, dispatch);
                }
            }
        };
    };
    class Notification extends EventTarget {
        static get permission() { return permission; }
        static requestPermission(callback) {
            if (permission === "default" && !pending && navigator.userActivation.isActive) {
                pending = new Promise(resolve => { settle = resolve; });
                send("ask");
                // Let the browser settle its 125-second permission watchdog first.
                setTimeout(() => { if (settle) decide("denied"); }, 130000);
            }
            const result = pending ?? Promise.resolve(permission);
            if (typeof callback === "function") result.then(callback);
            return result;
        }
        constructor(title, options = {}) {
            super();
            if (!arguments.length) throw new TypeError("Notification requires a title");
            const text = `${title}`;
            if (options != null && typeof options !== "object" && typeof options !== "function")
                throw new TypeError("Notification options must be an object");
            const actions = options?.actions;
            if (actions !== undefined) {
                if (actions === null || (typeof actions !== "object" && typeof actions !== "function"))
                    throw new TypeError("Notification actions must be a sequence");
                for (const action of actions)
                    throw new TypeError("Actions require a persistent notification");
            }
            const rawBody = options?.body;
            const body = rawBody === undefined ? "" : `${rawBody}`;
            const data = options?.data;
            const rawDir = options?.dir;
            const dir = rawDir === undefined ? "auto" : `${rawDir}`;
            if (dir !== "auto" && dir !== "ltr" && dir !== "rtl")
                throw new TypeError("Invalid notification direction");
            const rawLang = options?.lang;
            const lang = rawLang === undefined ? "" : `${rawLang}`;
            const renotify = options?.renotify;
            const silent = options?.silent;
            const rawTag = options?.tag;
            const tag = rawTag === undefined ? "" : `${rawTag}`;
            if (silent && options?.vibrate !== undefined)
                throw new TypeError("Silent notifications cannot vibrate");
            if (renotify && !tag)
                throw new TypeError("Renotify requires a non-empty tag");
            Object.defineProperties(this, {
                title: {value: text.slice(0,240).toWellFormed()},
                dir: {value: dir},
                lang: {value: lang},
                tag: {value: tag},
                body: {value: body.slice(0,720).toWellFormed()},
                data: {value: structuredClone(data ?? null)}
            });
            if (permission !== "granted") {
                queueMicrotask(() => this.dispatchEvent(new Event("error")));
                return;
            }
            if (current) current.close();
            current = this;
            next++;
            if (!queued) {
                queued = true;
                queueMicrotask(() => {
                    queued = false;
                    if (current) {
                        posted = next;
                        send("show", next, current.title, current.body);
                    }
                });
            }
        }
        close() {
            if (this !== current) return;
            if (next === posted) send("close", next);
            finish(this);
        }
    }
    function decide(value) {
        permission = value;
        settle?.(value);
        settle = pending = undefined;
    }
    for (const name of ["click", "close", "show", "error"])
        Object.defineProperty(Notification.prototype, "on" + name, handler(name));
    Object.defineProperty(window, "__zephiumNoticeResult", {value(id, kind) {
        if (id === 0) { decide(kind); return; }
        if (next !== id || !current) return;
        if (kind === "close") finish(current);
        else current.dispatchEvent(new Event(kind, {cancelable: kind === "click"}));
    }});
    Object.defineProperty(window, "Notification", {value: Notification, configurable:true});
})();

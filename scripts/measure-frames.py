"""Real-window frames with forty notes and with two live pages, three rounds.

Usage: measure-frames.py <zephium-shell built by perf-report.sh>. Temporary profile only."""
import http.server, os, re, subprocess, sys, threading
from contextlib import contextmanager
from pathlib import Path
import runpy
memory = runpy.run_path(str(Path(__file__).with_name("check-app.py")))["memory"]
from measure_support import H, temporary_profile
import start_app

FAILURES = ("MEASURE failed", "MEASURE unknown", "MEASURE slow page")


@contextmanager
def page_server():
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), H) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


with page_server() as srv, temporary_profile("zephium-frames-") as folder, (folder / "err").open("wb") as err:
    tmp = str(folder)
    env = dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp, ZEPHIUM_MEASURE_URL=f"http://127.0.0.1:{srv.server_port}/")
    for key in ("ZEPHIUM_MEASURE_PAIR", "ZEPHIUM_MODEL_ORIGIN", "ZEPHIUM_SEARCH_ORIGIN"):
        env.pop(key, None)
    with subprocess.Popen(start_app.command(sys.argv[1], "--temporary", "--measure"), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err) as app:
        dog = threading.Timer(300, app.kill); dog.start()
        def wait(*words):
            for raw in iter(app.stdout.readline, b""):
                t = raw.decode("utf-8", "replace").strip()
                if t.startswith("MEASURE "):
                    if t in FAILURES:
                        raise RuntimeError(f"{t} while waiting for {words}")
                    if t[8:].partition(" ")[0] in words: return t
                    if not t.startswith(("MEASURE interactive", "MEASURE draws")): print("  ", t)
            raise SystemExit(f"app ended while waiting for {words}; exit {app.poll()}; " + Path(err.name).read_text(encoding="utf-8", errors="replace")[-1500:])
        def ask(step, *words):
            app.stdin.write((step + "\n").encode()); app.stdin.flush(); return wait(*(words or (step,)))
        def rss(): return memory(app) if os.name == "nt" else int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(app.pid)])) / 1024
        try:
            wait("ready"); print(f"start: {rss():.0f} MiB resident")
            for scene in ("cards", "pair"):
                response = ask(scene)
                if scene == "pair" and response != "MEASURE pair 2":
                    raise RuntimeError("Frame measurement requires two live pages")
                print(response); print(f"{scene}: {rss():.0f} MiB resident")
                for n in range(3):
                    for how in ("pan", "zoom"):
                        sample = ask(how)
                        match = re.fullmatch(
                            rf"MEASURE {how} steps [0-9]+ drawn [0-9]+ on-time [0-9]+ "
                            r"late [0-9]+ missed [0-9]+ draw ([0-9]{1,20}) ([0-9]{1,20}) ([0-9]{1,20})", sample
                        )
                        if not match or not int(match[1]) <= int(match[2]) <= int(match[3]):
                            raise RuntimeError(f"Invalid {how} frame measurement")
                        print(f"{scene} {n+1}", sample)
            app.stdin.write(b"quit\n"); app.stdin.flush()
            dog.cancel()
            dog = threading.Timer(30, app.kill)
            dog.start()
            clean = failed = False
            for raw in app.stdout:
                line = raw.decode("utf-8", "replace").strip()
                clean |= line == "MEASURE clean"
                failed |= line in FAILURES
            app.wait()
            print("exit", app.returncode)
            if app.returncode:
                raise RuntimeError(f"Frame measurement failed (exit {app.returncode})")
            if failed or not clean:
                raise RuntimeError("Frame measurement shutdown was not clean")
        finally:
            if app.poll() is None:
                app.stdin.close()
                app.wait()
            dog.cancel()

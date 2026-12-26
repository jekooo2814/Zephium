import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "crates/zephium-search/tests/fixtures/answers"
HOST = ROOT / "crates/zephium-engine/src/host"
SCRIPTS = "\n".join((HOST / name).read_text(encoding="utf-8")
                    for name in ("results_snapshot.js", "answers_snapshot.js"))
PROJECT = """
html => {
  const page = new DOMParser().parseFromString(html, "text/html");
  return [...page.querySelectorAll("template")].map(sample => {
    const document = new DOMParser().parseFromString(
      '<div id="search">' + sample.innerHTML + '</div>', 'text/html');
    const apply = Reflect.apply;
""" + SCRIPTS + """
    return [sample.id, results("google", 0).slice(1).replace(/^<!--settled-->/, "")];
  });
}
"""


def unique_samples(pairs):
    samples = {}
    for name, value in pairs:
        if not name.strip():
            raise ValueError("missing answer sample id")
        if name in samples:
            raise ValueError(f"duplicate answer sample: {name}")
        samples[name] = value
    return samples


def replay(engine, fixtures=FIXTURES):
    pages = {path.stem for path in fixtures.glob("*.html")}
    snapshots = {path.stem for path in fixtures.glob("*.json")}
    if pages != snapshots:
        raise AssertionError(f"Unpaired answer fixtures: {sorted(pages ^ snapshots)}")
    if not pages:
        raise AssertionError(f"No answer fixtures in {fixtures}")
    browser = engine.launch(headless=True)
    try:
        page = browser.new_page(offline=True, service_workers="block")
        page.route("**/*", lambda route: route.abort())
        for name in sorted(pages):
            fixture = fixtures / f"{name}.html"
            try:
                expected = json.loads(fixture.with_suffix(".json").read_text(encoding="utf-8"),
                                      object_pairs_hook=unique_samples)
                if not isinstance(expected, dict) or not expected:
                    raise ValueError("expected a nonempty map of answer samples")
                if not all(isinstance(value, str) for value in expected.values()):
                    raise ValueError("expected a string for each answer sample")
                actual = unique_samples(page.evaluate(PROJECT, fixture.read_text(encoding="utf-8")))
            except ValueError as error:
                raise AssertionError(f"{engine.name} {fixture.name}: {error}") from error
            changed = [key for key in actual.keys() | expected.keys()
                       if actual.get(key) != expected.get(key)]
            if changed:
                raise AssertionError(f"{engine.name} {fixture.name}: {sorted(changed)}")
            print(engine.name, fixture.name, len(actual))
    finally:
        browser.close()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        for engine in (playwright.chromium, playwright.webkit):
            replay(engine)

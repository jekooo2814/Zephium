"""List failed tests and tests that passed on a retry, from a nextest JUnit report."""

import os
import sys
import xml.etree.ElementTree as ET

try:
    root = ET.parse(sys.argv[1]).getroot()
except FileNotFoundError:
    sys.exit(0)

failed = []
flaky = []
for case in root.iter("testcase"):
    name = f"{case.get('classname')} {case.get('name')}"
    if case.find("failure") is not None or case.find("error") is not None:
        failed.append(name)
    elif case.find("flakyFailure") is not None or case.find("flakyError") is not None:
        flaky.append(name)

flaky.sort()
for name in flaky:
    print(f"::warning title=Flaky test::{name} passed only on a retry")
summary = os.environ.get("GITHUB_STEP_SUMMARY")
if summary and (failed or flaky):
    with open(summary, "a", encoding="utf-8") as out:
        if failed:
            out.write("### Failed tests\n\n")
            out.writelines(f"- `{name}`\n" for name in sorted(failed))
        if flaky:
            if failed:
                out.write("\n")
            out.write("### Tests that passed only on a retry\n\n")
            out.writelines(f"- `{name}`\n" for name in flaky)

"""Runs the test suite in several processes, each with its own database.

    TEST_DATABASE_URL=postgresql://... python tests/run_parallel.py [processes] [modules]

Creates the databases test_1, test_2, ... next to the one it is given, so the
user needs the right to do that. Ends with an error if a test fails, or if the
number of tests that ran isn't the number that was found.
"""

import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg

TESTS = Path(__file__).resolve().parent


def names(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from names(item)
        else:
            yield item.id()


def connect(url):
    """The database may still be starting."""
    for _ in range(30):
        try:
            return psycopg.connect(url, autocommit=True)
        except psycopg.OperationalError:
            time.sleep(1)
    return psycopg.connect(url, autocommit=True)


def main() -> int:
    url = os.environ["TEST_DATABASE_URL"]
    count = int(sys.argv[1]) if len(sys.argv) > 1 else os.cpu_count() or 2
    modules = sys.argv[2:] or ["test_app"]
    sys.path.insert(0, str(TESTS))
    tests = list(names(unittest.defaultTestLoader.loadTestsFromNames(modules)))
    count = min(count, len(tests))
    with connect(url) as conn:
        for i in range(1, count + 1):
            conn.execute("DROP DATABASE IF EXISTS test_%d" % i)
            conn.execute("CREATE DATABASE test_%d" % i)
    print("Running %d tests in %d groups at the same time. Please wait..." % (len(tests), count), flush=True)
    start, running = time.time(), {}
    for i in range(1, count + 1):
        out = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
        env = dict(os.environ, TEST_DATABASE_URL=urlunsplit(urlsplit(url)._replace(path="/test_%d" % i)))
        running[i] = (out, subprocess.Popen([sys.executable, "-m", "unittest", *tests[i - 1::count]], cwd=TESTS, env=env,
                                            stdout=out, stderr=subprocess.STDOUT))
    ran, failures, failed = 0, [], False
    while running:
        time.sleep(0.5)
        for i, (out, process) in list(running.items()):
            if process.poll() is None:
                continue
            del running[i]
            out.seek(0)
            text = out.read()
            here = sum(int(n) for n in re.findall(r"^Ran (\d+) tests? in", text, re.M))
            ran += here
            if process.returncode:
                failed = True
                failures += re.findall(r"^(?:FAIL|ERROR): (.+)$", text, re.M)
                at = text.find("\n" + "=" * 70)                  # the reports, without the log before them
                print(text[at:] if at >= 0 else text, flush=True)
            print("Group %d: %d tests, %s" % (i, here, "FAILED" if process.returncode else "OK"), flush=True)
    for name in dict.fromkeys(failures):
        print("FAILED: " + name)
    ok = not failed and ran == len(tests)
    print("%d of %d tests ran in %d seconds: %s" % (ran, len(tests), time.time() - start, "OK" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

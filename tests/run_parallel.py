"""Runs the test suite in several processes, each with its own database.

    TEST_DATABASE_URL=postgresql://... python tests/run_parallel.py [processes] [module]

Creates the databases test_1, test_2, ... next to the one it is given, so the
user needs the right to do that. Ends with an error if a test fails, or if the
number of tests that ran isn't the number that was found.
"""

import os
import re
import subprocess
import sys
import tempfile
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


def main() -> int:
    url = os.environ["TEST_DATABASE_URL"]
    count = int(sys.argv[1]) if len(sys.argv) > 1 else os.cpu_count() or 2
    module = sys.argv[2] if len(sys.argv) > 2 else "test_app"
    sys.path.insert(0, str(TESTS))
    tests = list(names(unittest.defaultTestLoader.loadTestsFromName(module)))
    running = []
    with psycopg.connect(url, autocommit=True) as conn:
        for i in range(1, count + 1):
            conn.execute("DROP DATABASE IF EXISTS test_%d" % i)
            conn.execute("CREATE DATABASE test_%d" % i)
    for i in range(1, count + 1):
        mine = tests[i - 1::count]
        if not mine:
            continue
        out = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
        env = dict(os.environ, TEST_DATABASE_URL=urlunsplit(urlsplit(url)._replace(path="/test_%d" % i)))
        running.append((out, subprocess.Popen([sys.executable, "-m", "unittest", "-v", *mine], cwd=TESTS, env=env,
                                              stdout=out, stderr=subprocess.STDOUT)))
    ran, failed = 0, False
    for out, process in running:
        code = process.wait()
        out.seek(0)
        text = out.read()
        ran += sum(int(n) for n in re.findall(r"^Ran (\d+) tests? in", text, re.M))
        failed = failed or code != 0
        print(text if code else "\n".join(text.strip().splitlines()[-3:]), flush=True)
    print("%d of %d tests ran: %s" % (ran, len(tests), "FAILED" if failed or ran != len(tests) else "OK"))
    return 1 if failed or ran != len(tests) else 0


if __name__ == "__main__":
    sys.exit(main())

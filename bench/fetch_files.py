#!/usr/bin/env python3
"""Fetch the contents of a benchmark's files from Software Heritage, by their sha1_git.

    fetch_files.py bench-cobol [bench-… …]

synid-bench stores the contents of three benchmarks only; for the others its build_cases.py
rebuilds them from pinned sources, which for some (bench-cobol) needs more than a clone. This
script needs only cases.csv: each missing files/<sha1_git> is downloaded from the archive's API and
checked against its identifier. Anonymous access is rate-limited (about 120 requests an hour):
set $SWH_TOKEN (a token from archive.softwareheritage.org) for more than a handful of files. A
file the archive does not hold is reported and skipped."""
import hashlib, os, sys, time, urllib.error, urllib.request
import ts_matrix as tm

API = "https://archive.softwareheritage.org/api/1/content/sha1_git:{}/raw/"


def main():
    token = os.environ.get("SWH_TOKEN")
    for bench in sys.argv[1:]:
        d = os.path.join(tm.BENCH_ROOT, bench, "files")
        os.makedirs(d, exist_ok=True)
        todo = [sha for _, sha in tm.cases(bench) if not os.path.exists(os.path.join(d, sha))]
        print(f"{bench}: {len(todo)} files to fetch", flush=True)
        got = missing = 0
        for sha in todo:
            req = urllib.request.Request(API.format(sha), headers={"Authorization": f"Bearer {token}"} if token else {})
            while True:
                try:
                    data = urllib.request.urlopen(req, timeout=60).read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 429:  # rate limit: wait for the reset the API announces
                        wait = max(30, int(e.headers.get("X-RateLimit-Reset", time.time() + 60)) - int(time.time()))
                        print(f"  rate limit; waiting {wait} s (set $SWH_TOKEN to avoid this)", flush=True)
                        time.sleep(wait + 1)
                        continue
                    data = None
                    print(f"  {sha}: HTTP {e.code}", flush=True)
                    break
            if data is None:
                missing += 1
                continue
            if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != sha:
                print(f"  {sha}: the content does not match its identifier; not written", flush=True)
                missing += 1
                continue
            with open(os.path.join(d, sha), "wb") as f:
                f.write(data)
            got += 1
        print(f"{bench}: {got} fetched, {missing} not available")


if __name__ == "__main__":
    main()

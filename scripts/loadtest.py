"""Run authenticated NearCollab load scenarios against a disposable loopback environment."""

import argparse
import asyncio
import base64
import json
import os
import random
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp
import psycopg
from psycopg.rows import dict_row

CSRF = "internal-load-test-csrf"
PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRcQAAAAASUVORK5CYII="
)


def percentile(values, fraction):
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(len(ordered) * fraction))] * 1000, 1) if ordered else None


def counters():
    return Path("/sys/fs/cgroup/cpu.stat").read_text() if Path("/sys/fs/cgroup/cpu.stat").exists() else ""


async def run(args, users):
    results = defaultdict(list)
    connector = aiohttp.TCPConnector(limit=0, force_close=False)
    timeout = aiohttp.ClientTimeout(total=args.timeout)
    gate = asyncio.Event()
    active = peak = 0

    video = Path(args.video).read_bytes() if args.video else None
    async with aiohttp.ClientSession(connector=connector, timeout=timeout, cookie_jar=aiohttp.DummyCookieJar()) as client:
        async def request(label, method, path, cookie, expected=(200,), **kwargs):
            nonlocal active, peak
            started = time.monotonic()
            active += 1
            peak = max(active, peak)
            try:
                async with client.request(
                    method, f"{args.base}{path}", allow_redirects=False,
                    headers={"Cookie": cookie, "X-CSRF-Token": CSRF}, **kwargs,
                ) as response:
                    data = await response.read()
                    outcome = "ok" if response.status in expected else str(response.status)
                    return data if outcome == "ok" else None
            except (aiohttp.ClientError, TimeoutError) as error:
                outcome = type(error).__name__
                return None
            finally:
                active -= 1
                results[label].append((time.monotonic() - started, outcome))

        async def visitor(index, user):
            rng = random.Random(args.seed + index)
            business = index % 2 == 0
            role = "owner" if business else "creator"
            cookie = f"nearcollab_session={user[role + '_token']}; nearcollab_csrf={CSRF}"
            booking = f"/bookings/{user['booking']}"
            campaign = f"/campaigns/{user['campaign']}"
            cursor = 0
            media = video if video and not business else PHOTO
            media_type = "video/mp4" if args.video and not business else "image/png"

            async def create_post():
                reservation = await request("reserve", "POST", "/feed/uploads", cookie, expected=(201,), json={
                    "caption": "Synthetic load test post", "media_type": media_type, "size": len(media),
                })
                if reservation is None:
                    return
                post = json.loads(reservation)
                payload = await request("upload", "PUT", post["url"], cookie, expected=(204,), data=media)
                if payload is not None:
                    await request("publish", "POST", f"/feed/uploads/{post['id']}/publish", cookie, expected=(202, 204))

            routes = [
                ("feed", "/feed", 20), ("discover", "/discover?locality=Noida&radius=10&budget=3500", 15),
                ("account", "/account", 14), ("activity", campaign if business else "/offers", 12),
                ("notifications", "/notifications", 8), ("bookings", booking, 8),
                ("checkout/profile", f"/checkout/{user['booking']}" if business else "/creator/profile", 5),
                ("chat updates", "", 10), ("send message", "", 2), ("post media", "", 1),
                ("home/static", "/" if index % 4 == 0 else "/static/feed.css", 5),
            ]

            await gate.wait()
            if args.burst:
                await request("feed burst", "GET", "/feed", cookie)
                return
            await asyncio.sleep(rng.uniform(0, args.think))
            while time.monotonic() < end:
                (label, path, _) = rng.choices(routes, weights=[route[2] for route in routes])[0]
                if label == "post media":
                    await create_post()
                elif label == "send message":
                    await request(label, "POST", f"{booking}/messages", cookie, expected=(303,), data={
                        "csrf": CSRF, "body": "Synthetic load test message",
                    })
                elif label == "chat updates":
                    data = await request(label, "GET", f"{booking}/messages?after={cursor}", cookie)
                    if data:
                        messages = json.loads(data)["messages"]
                        if messages:
                            cursor = messages[-1]["id"]
                else:
                    await request(label, "GET", path, cookie)
                await asyncio.sleep(rng.uniform(args.think * .6, args.think * 1.4))

        tasks = [asyncio.create_task(visitor(index, row)) for index, row in enumerate(users)]
        before = counters()
        start = time.monotonic()
        end = start + args.seconds
        gate.set()
        await asyncio.gather(*tasks)

    elapsed = time.monotonic() - start
    all_requests = [item for measurements in results.values() for item in measurements]

    def summarize(measurements):
        durations = [duration for duration, status in measurements]
        ok = [duration for duration, status in measurements if status == "ok"]
        return {
            "requests": len(durations), "outcomes": dict(Counter(status for _, status in measurements)),
            "p50_ms": percentile(ok, .50), "p95_ms": percentile(ok, .95), "p99_ms": percentile(ok, .99),
        }

    return {
        "users": len(users), "elapsed_seconds": round(elapsed, 2), "peak_in_flight": peak,
        "requests_per_sec": round(len(all_requests) / elapsed, 2), "all": summarize(all_requests),
        "routes": {name: summarize(values) for name, values in sorted(results.items())},
        "cgroup_cpu_before": before, "cgroup_cpu_after": counters(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:3010")
    parser.add_argument("--users", type=int, required=True, choices=(100, 1000, 2000))
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--think", type=float, default=5)
    parser.add_argument("--timeout", type=float, default=15)
    parser.add_argument("--seed", type=int, default=7004)
    parser.add_argument("--burst", action="store_true")
    parser.add_argument("--video", help="Optional short MP4 used by half of post attempts.")
    args = parser.parse_args()
    url = urlsplit(args.base)
    if url.scheme != "http" or url.hostname != "127.0.0.1" or url.path or url.username:
        parser.error("Use an isolated 127.0.0.1 HTTP origin.")
    with psycopg.connect(os.environ["NEARCOLLAB_LOAD_DATABASE_URL"], row_factory=dict_row) as connection:
        pairs = connection.execute(
            "SELECT * FROM load_pairs ORDER BY n LIMIT %s", (args.users // 2,),
        ).fetchall()
    assert len(pairs) * 2 == args.users, "Load fixtures are missing."
    print(json.dumps(asyncio.run(run(args, [pair for pair in pairs for _ in range(2)])), indent=2))


if __name__ == "__main__":
    main()

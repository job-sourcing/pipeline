#!/usr/bin/env python3
"""S51: verify the new fc key batch through the kit netlify relay (never direct).
Free credit-usage endpoint per key. Staggered 1.5s."""
import json, time, urllib.request, urllib.error, sys

FLEET = [
    "https://6aa8a8afa9946d3915ee8b77--fetchkit-fleet.netlify.app",
    "https://6aa8a8b091af9bc97cd1e3ca--fetchkit-fleet.netlify.app",
    "https://6aa8a8b2c1889d90d5c6ae33--fetchkit-fleet.netlify.app",
    "https://6aa8a8b36bc83b70d742c71b--fetchkit-fleet.netlify.app",
]
TOKEN = "nfp_1726094b4720d049e8503ff04f1068a3de20604c"

NEW_KEYS = """fc-071e655e51224aebb07531277a055301 trinitylivy@gmail.com
fc-f56786329ace4304bed281333e02aecf bobatoutside@gmail.com
fc-c30f85d008fa4786b883614f408410b5 chiamakakenaniah@gmail.com
fc-24ca9b0429f54cb3b486aa32999f828f laguerita648@gmail.com
fc-7fccc6b645f646979cde67fe935fc606 liberwayra@gmail.com
fc-320acb0dd13a4f7cbcc4272b50c730af maribelbronislav@gmail.com
fc-fc8de07be5354a6c86d21cd7960af52c melodietex59@gmail.com
fc-d2980ab90c71459981c6d13c4277ec58 reynoldadekunle@gmail.com
fc-00400462c9e448e3a5630312db90016e starbucktowncenter@gmail.com
fc-6eb309b37e744ea396060db8b64618b1 viviendagny@hotmail.com
fc-140e2724110e463fa878a2e446153527 vladseema@gmail.com
fc-27413e21c80d4b6c955c0dc47d2a8f08 vratislavdjehutimesu@outlook.com
fc-2271263f6d7340ea8c5d0cca929e926b warinherimeginhard@gmail.com
fc-bd147bd7a0994a50898c7291a327526b wesisadora005@gmail.com
fc-6cb57a547b9f47f5ab0adcc19684654f xfnwfpho1@gmail.com
fc-9a34ba83853c4e90996af4f3252d91de zm.pc.01@outlook.com""".strip().splitlines()
# note: 17 lines in the user batch; one dupe account? count them
rows = [l.split() for l in NEW_KEYS]
print(f"{len(rows)} keys in batch")
total = 0
for i, (key, owner) in enumerate(rows):
    base = FLEET[i % len(FLEET)]
    job = {"url": "https://api.firecrawl.dev/v1/team/credit-usage", "method": "GET",
           "engine": "fetch", "headers": {"Authorization": f"Bearer {key}"}}
    req = urllib.request.Request(
        base + "/api/scrape", data=json.dumps({"jobs": [job], "result_mode": "inline"}).encode(),
        method="POST", headers={"Content-Type": "application/json", "Authorization": f"Bearer {TOKEN}"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            j = json.loads(r.read().decode())
            res = j["results"][0]
            body = json.loads(res["inline_body"])
            rem = (body.get("data") or {}).get("remaining_credits", "?")
            plan = (body.get("data") or {}).get("plan_credits", "?")
            total += rem if isinstance(rem, int) else 0
            print(f"OK   {key[:14]}… {owner:42} remaining={rem} plan={plan}")
    except Exception as e:
        print(f"FAIL {key[:14]}… {owner:42} {type(e).__name__}: {str(e)[:80]}")
    time.sleep(1.5)
print(f"\nTOTAL new-batch credits: {total}")

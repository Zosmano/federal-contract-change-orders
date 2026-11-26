"""Download the latest contracts file from open.canada.ca when it has changed.

The Treasury Board's "Contracts over $10,000" file is republished daily as departments add each quarter's awards and
amendments. The open data portal's API reports when the file last changed; this step downloads it only when that
date differs from the copy on disk, and says whether the cached, parsed copy must be rebuilt.
"""
import json
import shutil
import urllib.request

from . import config as C

API = "https://open.canada.ca/data/api/action/resource_show?id=" + C.CONTRACTS_RESOURCE
UA = {"User-Agent": "fco/1.0 (monthly analysis refresh; github.com/Zosmano/federal-contract-change-orders)"}
STATE = C.RAW / "contracts_source.json"


def latest():
    """The portal's record of the file: download URL, last change and size."""
    with urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=60) as r:
        res = json.load(r)["result"]
    return {"url": res["url"], "last_modified": res.get("last_modified") or res.get("metadata_modified"),
            "size": res.get("size")}


def run():
    """Download contracts.csv if the published file changed. Returns True when the data changed."""
    C.RAW.mkdir(parents=True, exist_ok=True)
    info = latest()
    have = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if C.CONTRACTS_CSV.exists() and have.get("last_modified") == info["last_modified"]:
        print(f"contracts.csv is current (published {info['last_modified']})")
        return False
    tmp = C.CONTRACTS_CSV.with_suffix(".part")
    with urllib.request.urlopen(urllib.request.Request(info["url"], headers=UA), timeout=1800) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, length=1 << 20)
    if info.get("size") and tmp.stat().st_size != int(info["size"]):
        tmp.unlink()
        raise RuntimeError(f"download incomplete: {tmp.stat().st_size if tmp.exists() else 0:,} of {int(info['size']):,} bytes")
    tmp.replace(C.CONTRACTS_CSV)
    STATE.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"downloaded contracts.csv ({C.CONTRACTS_CSV.stat().st_size / 1e6:,.0f} MB, published {info['last_modified']})")
    return True

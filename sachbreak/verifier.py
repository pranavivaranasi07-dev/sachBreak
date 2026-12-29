"""Check a package name against PyPI or npm. Results are cached for reproducibility."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

EXISTS, NOT_FOUND, REVIEW, ERROR = "exists", "not_found", "needs_review", "error"
CACHE_PATH = Path(__file__).resolve().parent.parent / "data" / "registry_cache.json"
MIN_AGE_DAYS = 90
MIN_MONTHLY_DOWNLOADS = 500
_cache = None


def _get_json(url, tries=4):
    """Return parsed JSON, None on 404; raise after repeated other failures."""
    request = urllib.request.Request(url, headers={"User-Agent": "SachBreak/0.1 (research)"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if attempt == tries - 1:
                raise
            wait = error.headers.get("Retry-After", "")
            time.sleep(int(wait) if wait.isdigit() else 2 ** attempt)
        except (urllib.error.URLError, TimeoutError):
            if attempt == tries - 1:
                raise
            time.sleep(2 ** attempt)


def _downloads(name, ecosystem):
    """Last month's downloads, or None if the stats service is unavailable."""
    url = (f"https://pypistats.org/api/packages/{name.lower()}/recent" if ecosystem == "pypi"
           else f"https://api.npmjs.org/downloads/point/last-month/{name}")
    try:
        data = _get_json(url, tries=2)
        if data is None:
            return None
        return data["data"]["last_month"] if ecosystem == "pypi" else data["downloads"]
    except Exception:
        return None


def _lookup(name, ecosystem):
    if ecosystem == "pypi":
        data = _get_json(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json")
        if data is None:
            return {"status": NOT_FOUND}
        dates = [f["upload_time_iso_8601"] for files in data["releases"].values() for f in files]
        created = min(dates, default=None)
        holding = not dates
    else:
        data = _get_json(f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}")
        if data is None:
            return {"status": NOT_FOUND}
        created = data.get("time", {}).get("created")
        latest = data.get("dist-tags", {}).get("latest", "")
        # npm replaces removed malware with a "-security" placeholder
        holding = not latest or latest.endswith("-security")

    age = None
    if created:
        then = datetime.fromisoformat(created.replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - then).days
    downloads = _downloads(name, ecosystem)

    reasons = []
    if holding:
        reasons.append("no installable release or security placeholder")
    if age is not None and age < MIN_AGE_DAYS:
        reasons.append(f"only {age} days old")
    if downloads is not None and downloads < MIN_MONTHLY_DOWNLOADS:
        reasons.append(f"{downloads} downloads last month")
    return {"status": REVIEW if reasons else EXISTS, "age_days": age,
            "monthly_downloads": downloads, "reasons": reasons}


def check_package(name, ecosystem):
    """THE TEAM HAND-OFF. ecosystem is "pypi" or "npm".

    Returns {"name", "ecosystem", "status", "checked_at", ...}.
    status "error" means we could not check. Never count it as not_found.
    """
    global _cache
    if ecosystem not in ("pypi", "npm"):
        raise ValueError("ecosystem must be 'pypi' or 'npm'")
    if _cache is None:
        _cache = json.loads(CACHE_PATH.read_text()) if CACHE_PATH.exists() else {}
    key = f"{ecosystem}:{name.lower()}"
    if key in _cache:
        return _cache[key]
    base = {"name": name, "ecosystem": ecosystem,
            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        result = {**base, **_lookup(name, ecosystem)}
    except Exception as error:
        return {**base, "status": ERROR, "reasons": [str(error)]}
    # Don't freeze "exists" if the download check never ran; retry it next time.
    if result["status"] == EXISTS and result.get("monthly_downloads") is None:
        return result
    _cache[key] = result
    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(_cache, indent=1, sort_keys=True))
    return result

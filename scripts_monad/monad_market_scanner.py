import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CONTRACT_ADDRESS = "0x3bd359C1119dA7Da1D913D1C4D2B7c461115433A"
BASE_URL = "https://api.blockvision.org/v2/monad"


def load_blockvision_key() -> str | None:
    env_key = os.environ.get("BLOCKVISION_API_KEY", "").strip()
    if env_key and "your_actual" not in env_key:
        return env_key

    for env_path in (Path(".env"), Path.home() / ".env"):
        if not env_path.is_file():
            continue
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "BLOCKVISION_API_KEY":
                val = v.strip().strip('"').strip("'")
                if val and "your_actual" not in val:
                    return val
    return None


def bv_get(endpoint: str, params: dict, api_key: str) -> dict | None:
    url = f"{BASE_URL}{endpoint}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url,
        headers={"accept": "application/json", "x-api-key": api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raw_body = err.read().decode("utf-8", errors="replace")
        print(f"[{endpoint}] HTTP {err.code} {err.reason}: {raw_body}")
        return None


def main() -> None:
    api_key = load_blockvision_key()
    if not api_key:
        raise SystemExit("Set a valid BLOCKVISION_API_KEY first.")

    trades = bv_get(
        "/token/trades",
        {"contractAddress": CONTRACT_ADDRESS, "type": "buy,sell", "limit": 20},
        api_key,
    )
    pools = bv_get(
        "/token/pools",
        {"contractAddress": CONTRACT_ADDRESS, "limit": 20},
        api_key,
    )

    if trades is not None:
        print("=== TRADES ===")
        print(json.dumps(trades, indent=2))
    if pools is not None:
        print("=== POOLS ===")
        print(json.dumps(pools, indent=2))


if __name__ == "__main__":
    main()

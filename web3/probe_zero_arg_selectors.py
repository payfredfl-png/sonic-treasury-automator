from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CALLER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

TARGETS = {
    "Contract_B": Web3.to_checksum_address("0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    "Contract_C": Web3.to_checksum_address("0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
}

SELECTORS = [
    "0x084bf5a0",
    "0x2a41fea0",
    "0x60906cd4",
    "0xfa159237",
]


def main() -> None:
    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id})\n")

    for name, addr in TARGETS.items():
        print(f"=== {name} ({addr}) ===")
        for sel in SELECTORS:
            try:
                res = w3.eth.call({"from": CALLER, "to": addr, "data": sel})
                hex_res = res.hex() if hasattr(res, "hex") else str(res)
                print(f"  {sel} -> OK (len={len(bytes(res))}B): 0x{hex_res.removeprefix('0x')}")
            except Exception as exc:
                print(f"  {sel} -> REVERT/ERR: {exc}")
        print()


if __name__ == "__main__":
    main()

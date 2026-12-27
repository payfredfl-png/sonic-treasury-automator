from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"

TARGETS = [
    {
        "name": "Contract_C",
        "address": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
        "tx_hash": "0xb3bedf591a2cee38a8fffc51ecf85b475297cea7ddd8173a6ebfc5b9c4290a67",
    },
    {
        "name": "Contract_B",
        "address": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
        "tx_hash": "0xd633cfaeed6fe92be044d0ac3fdf3afe6f0935b18b3cf3e785f47e7bdfa549e5",
    },
]


def to_clean_hex(val) -> str:
    if val is None:
        return ""
    raw = val.hex() if hasattr(val, "hex") else str(val)
    return raw.removeprefix("0x").lower()


def main() -> None:
    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id})\n")

    for item in TARGETS:
        name = item["name"]
        addr = Web3.to_checksum_address(item["address"])
        tx_hash = item["tx_hash"]

        tx = w3.eth.get_transaction(tx_hash)
        input_raw = tx.get("input") if tx.get("input") is not None else tx.get("data")
        init_hex = to_clean_hex(input_raw)
        rt_hex = to_clean_hex(w3.eth.get_code(addr))

        init_bytes_len = len(init_hex) // 2
        rt_bytes_len = len(rt_hex) // 2

        print(f"=== {name} ({addr}) ===")
        print(f"  Creation Tx       : {tx_hash}")
        print(f"  Creation Input Len: {init_bytes_len} bytes")
        print(f"  Runtime Code Len  : {rt_bytes_len} bytes")
        print(f"  Length Delta      : {init_bytes_len - rt_bytes_len} bytes")

        if not rt_hex:
            print("  [!] No runtime bytecode found.\n")
            continue

        pos_chars = init_hex.find(rt_hex)
        if pos_chars != -1:
            prefix_bytes = pos_chars // 2
            trailing_start_chars = pos_chars + len(rt_hex)
            trailing_hex = init_hex[trailing_start_chars:]
            trailing_bytes = len(trailing_hex) // 2

            print(f"  [+] Exact runtime slice found at byte offset {prefix_bytes} (0x{prefix_bytes:x})")
            print(f"      Prefix (init stub) : {prefix_bytes} bytes -> 0x{init_hex[:pos_chars]}")
            print(f"      Trailing bytes     : {trailing_bytes} bytes -> 0x{trailing_hex if trailing_hex else ''}")
            if trailing_bytes >= 32:
                words = [trailing_hex[i : i + 64] for i in range(0, len(trailing_hex), 64)]
                for idx, w in enumerate(words):
                    print(f"        32B word [{idx}]   : 0x{w}")
        else:
            print("  [-] Exact contiguous runtime substring not found inside initcode (may contain immutables patched at deploy time).")
            # Show first/last 64 bytes of each for visual comparison
            print(f"      Init first 64B     : 0x{init_hex[:128]}")
            print(f"      Code first 64B     : 0x{rt_hex[:128]}")
            print(f"      Init last  64B     : 0x{init_hex[-128:]}")
            print(f"      Code last  64B     : 0x{rt_hex[-128:]}")
        print()


if __name__ == "__main__":
    main()

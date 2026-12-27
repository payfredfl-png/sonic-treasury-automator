import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]

# Common 4-byte selectors to label if matched
KNOWN_SELECTORS = {
    "0x8da5cb5b": "owner()",
    "0x715018a6": "renounceOwnership()",
    "0xf2fde38b": "transferOwnership(address)",
    "0x5c975abb": "paused()",
    "0x06fdde03": "name()",
    "0x95d89b41": "symbol()",
    "0x313ce567": "decimals()",
    "0x18160ddd": "totalSupply()",
    "0x70a08231": "balanceOf(address)",
}


def extract_push4_selectors(code: bytes) -> list[str]:
    """Walk EVM bytecode instructions to collect PUSH4 (0x63) immediate 4-byte values."""
    selectors: list[str] = []
    seen: set[str] = set()
    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if op == 0x63 and i + 4 < n:
            sel = "0x" + code[i + 1 : i + 5].hex()
            if sel not in seen:
                seen.add(sel)
                selectors.append(sel)
            i += 5
        elif 0x60 <= op <= 0x7F:
            # PUSH1 (0x60) .. PUSH32 (0x7F) skip 1..32 immediate bytes
            push_len = op - 0x5F
            i += 1 + push_len
        else:
            i += 1
    return selectors


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract PUSH4 function selectors from Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")
    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        sels = extract_push4_selectors(code)
        print(f"=== {name}: {addr} ({len(code)} bytes, {len(sels)} unique PUSH4 selectors) ===")
        for s in sels:
            label = KNOWN_SELECTORS.get(s, "")
            suffix = f"  -> {label}" if label else ""
            print(f"  {s}{suffix}")
        print()


if __name__ == "__main__":
    main()

import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def extract_push4(code: bytes) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    i = 0
    while i < len(code):
        op = code[i]
        if op == 0x63 and i + 4 < len(code):
            sel = "0x" + code[i + 1 : i + 5].hex()
            if sel not in seen:
                seen.add(sel)
                out.append(sel)
            i += 5
        elif 0x60 <= op <= 0x7F:
            i += 1 + (op - 0x5F)
        else:
            i += 1
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Print SonicScan verification fingerprint summary for Contract_B & C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")
    for label, raw_addr in CONTRACTS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        rt_hash = "0x" + Web3.keccak(code).hex().removeprefix("0x")
        sels = extract_push4(code)
        bal_s = Decimal(w3.eth.get_balance(addr)) / Decimal(10**18)
        nonce = w3.eth.get_transaction_count(addr)

        print(f"=== {label} ===")
        print(f"  Address         : {addr}")
        print(f"  Runtime Bytes   : {len(code)}")
        print(f"  Runtime Keccak  : {rt_hash}")
        print(f"  Balance / Nonce : {bal_s:.8f} S | nonce={nonce}")
        print(f"  PUSH4 Selectors : {', '.join(sels) if sels else '(none)'}")

        # Quick check of the two known readable selectors
        try:
            n_val = int.from_bytes(bytes(w3.eth.call({"to": addr, "data": "0xfa159237"}))[-32:], "big")
        except Exception:
            n_val = None
        try:
            raw_b = bytes(w3.eth.call({"to": addr, "data": "0x2a41fea0"}))
            if len(raw_b) >= 64:
                off = int.from_bytes(raw_b[0:32], "big")
                ln = int.from_bytes(raw_b[off : off + 32], "big")
                tag_str = raw_b[off + 32 : off + 32 + ln].decode("utf-8", errors="replace")
            else:
                tag_str = ""
        except Exception:
            tag_str = ""
        print(f"  Read Fingerprint: 0xfa159237={n_val} | 0x2a41fea0={tag_str!r}\n")


if __name__ == "__main__":
    main()

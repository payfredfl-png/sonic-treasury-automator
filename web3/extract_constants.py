import argparse
import re
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def strip_meta(code: bytes) -> tuple[bytes, int]:
    if len(code) < 4:
        return code, 0
    meta_len = int.from_bytes(code[-2:], "big")
    end = len(code) - 2 - meta_len
    if meta_len > 0 and end >= 0:
        return code[:end], meta_len
    return code, 0


def extract_push32_and_literals(code: bytes) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    push32_items: list[tuple[int, str]] = []
    push32_spans: list[tuple[int, int]] = []
    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if op == 0x7F and i + 32 < n:  # PUSH32
            word_hex = "0x" + code[i + 1 : i + 33].hex()
            push32_items.append((i, word_hex))
            push32_spans.append((i + 1, i + 33))
            i += 33
        elif 0x60 <= op <= 0x7F:
            i += 1 + (op - 0x5F)
        else:
            i += 1

    # Find ASCII runs >= 6 chars that sit inside PUSH32 payloads (avoiding raw opcode/jump streams)
    literals: list[tuple[int, str]] = []
    for start, end in push32_spans:
        chunk = code[start:end]
        for m in re.finditer(rb"[\x20-\x7e]{6,}", chunk):
            txt = m.group(0).decode("ascii", errors="replace").rstrip("\x00")
            if len(txt) >= 6:
                literals.append((start + m.start(), txt))

    return push32_items, literals


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract PUSH32 32-byte words and literal strings from Contract_B & C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    for label, raw_addr in CONTRACTS:
        addr = Web3.to_checksum_address(raw_addr)
        raw = bytes(w3.eth.get_code(addr))
        stripped, meta_len = strip_meta(raw)
        push32_items, literals = extract_push32_and_literals(stripped)

        print(f"=== {label}: {addr} (stripped={len(stripped)}B, meta={meta_len}B) ===")
        print(f"  PUSH32 constants ({len(push32_items)}):")
        for off, hx in push32_items:
            print(f"    offset={off:>4} : {hx}")

        print(f"  Literal ASCII strings in PUSH32 ({len(literals)}):")
        if literals:
            for off, s in literals:
                print(f"    offset={off:>4} : {s!r}")
        else:
            print("    (none)")
        print()


if __name__ == "__main__":
    main()

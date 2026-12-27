from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"

CONTRACTS = {
    "Contract_B": Web3.to_checksum_address("0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    "Contract_C": Web3.to_checksum_address("0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
}


def extract_selectors(code: bytes) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """
    Scan bytecode (respecting PUSH opcode data spans) for:
      1. Direct selector comparisons: PUSH4 (0x63) <4-byte selector> followed by EQ (0x14)
      2. All PUSH4 (0x63) <4-byte selector> instructions in the code stream
    """
    eq_selectors: list[tuple[int, str]] = []
    all_push4: list[tuple[int, str]] = []
    seen_eq: set[str] = set()
    seen_push4: set[str] = set()

    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if op == 0x63 and i + 4 < n:
            sel_hex = "0x" + code[i + 1 : i + 5].hex()
            if sel_hex not in seen_push4:
                seen_push4.add(sel_hex)
                all_push4.append((i, sel_hex))
            if i + 5 < n and code[i + 5] == 0x14:
                if sel_hex not in seen_eq:
                    seen_eq.add(sel_hex)
                    eq_selectors.append((i, sel_hex))
            i += 5
            continue

        # Advance past PUSH1 (0x60) .. PUSH32 (0x7f) immediate operands
        if 0x60 <= op <= 0x7F:
            push_len = op - 0x5F
            i += 1 + push_len
        else:
            i += 1

    return eq_selectors, all_push4


def main() -> None:
    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id}, latest: {w3.eth.block_number})\n")

    for name, addr in CONTRACTS.items():
        print(f"=== {name} ({addr}) ===")
        print("  [Storage Slots 0..5]")
        for slot in range(6):
            raw = w3.eth.get_storage_at(addr, slot).hex()
            as_int = int(raw, 16)
            maybe_addr = Web3.to_checksum_address("0x" + raw[-40:]) if as_int != 0 else None
            extra = f" | low20B={maybe_addr}" if maybe_addr and (as_int >> 160) == 0 else ""
            print(f"    Slot {slot}: {raw} (uint={as_int}){extra}")

        code = bytes(w3.eth.get_code(addr))
        eq_sels, push4_sels = extract_selectors(code)

        print(f"\n  [Runtime Size: {len(code)} bytes]")
        print(f"  [PUSH4 + EQ Selectors ({len(eq_sels)})]")
        if eq_sels:
            for offset, sel in eq_sels:
                print(f"    offset {offset:4d} (0x{offset:04x}): {sel}")
        else:
            print("    None matched PUSH4 + EQ pattern.")

        print(f"  [All PUSH4 Operands ({len(push4_sels)})]")
        if push4_sels:
            for offset, sel in push4_sels:
                print(f"    offset {offset:4d} (0x{offset:04x}): {sel}")
        else:
            print("    None found.")
        print()


if __name__ == "__main__":
    main()

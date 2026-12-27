import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]

OP_NAMES = {
    0x00: "STOP", 0x01: "ADD", 0x02: "MUL", 0x03: "SUB", 0x04: "DIV",
    0x10: "LT", 0x11: "GT", 0x14: "EQ", 0x15: "ISZERO", 0x16: "AND",
    0x1B: "SHL", 0x1C: "SHR", 0x20: "KECCAK256", 0x33: "CALLER",
    0x34: "CALLVALUE", 0x35: "CALLDATALOAD", 0x36: "CALLDATASIZE",
    0x50: "POP", 0x51: "MLOAD", 0x52: "MSTORE", 0x53: "MSTORE8",
    0x54: "SLOAD", 0x55: "SSTORE", 0x56: "JUMP", 0x57: "JUMPI",
    0x5B: "JUMPDEST", 0x5F: "PUSH0",
    0xA0: "LOG0", 0xA1: "LOG1", 0xA2: "LOG2", 0xA3: "LOG3", 0xA4: "LOG4",
    0xF3: "RETURN", 0xFD: "REVERT", 0xFE: "INVALID",
}


def strip_meta(code: bytes) -> tuple[bytes, int]:
    if len(code) < 4:
        return code, 0
    meta_len = int.from_bytes(code[-2:], "big")
    end = len(code) - 2 - meta_len
    if meta_len > 0 and end >= 0:
        return code[:end], meta_len
    return code, 0


def disassemble(code: bytes) -> list[dict]:
    out = []
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            out.append({
                "offset": i,
                "mnemonic": f"PUSH{w}",
                "imm_hex": "0x" + imm.hex(),
            })
            i += 1 + w
        else:
            if 0x80 <= op <= 0x8F:
                m = f"DUP{op - 0x7F}"
            elif 0x90 <= op <= 0x9F:
                m = f"SWAP{op - 0x8F}"
            else:
                m = OP_NAMES.get(op, f"OP_0x{op:02x}")
            out.append({"offset": i, "mnemonic": m, "imm_hex": None})
            i += 1
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect LOG0..LOG4 instructions and context in Contract_B & C.")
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
        insns = disassemble(stripped)

        print(f"=== {label}: {addr} (stripped={len(stripped)}B, meta={meta_len}B) ===")
        logs = [(idx, x) for idx, x in enumerate(insns) if x["mnemonic"].startswith("LOG")]
        if not logs:
            print("  (no LOG instructions)\n")
            continue

        for idx, log_ins in logs:
            print(f"  -- {log_ins['mnemonic']} at offset {log_ins['offset']} --")
            start = max(0, idx - 12)
            end = min(len(insns), idx + 3)
            for w in insns[start:end]:
                marker = " <--" if w["offset"] == log_ins["offset"] else ""
                imm_str = f" {w['imm_hex']}" if w["imm_hex"] else ""
                print(f"    @{w['offset']:>4} : {w['mnemonic']}{imm_str}{marker}")
        print()


if __name__ == "__main__":
    main()

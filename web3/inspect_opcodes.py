import argparse
from collections import Counter
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]

OPCODE_NAMES: dict[int, str] = {
    0x00: "STOP",
    0x01: "ADD",
    0x02: "MUL",
    0x03: "SUB",
    0x04: "DIV",
    0x10: "LT",
    0x11: "GT",
    0x14: "EQ",
    0x15: "ISZERO",
    0x16: "AND",
    0x17: "OR",
    0x18: "XOR",
    0x19: "NOT",
    0x1A: "BYTE",
    0x1B: "SHL",
    0x1C: "SHR",
    0x20: "KECCAK256",
    0x30: "ADDRESS",
    0x31: "BALANCE",
    0x32: "ORIGIN",
    0x33: "CALLER",
    0x34: "CALLVALUE",
    0x35: "CALLDATALOAD",
    0x36: "CALLDATASIZE",
    0x37: "CALLDATACOPY",
    0x3D: "RETURNDATASIZE",
    0x3E: "RETURNDATACOPY",
    0x50: "POP",
    0x51: "MLOAD",
    0x52: "MSTORE",
    0x53: "MSTORE8",
    0x54: "SLOAD",
    0x55: "SSTORE",
    0x56: "JUMP",
    0x57: "JUMPI",
    0x5B: "JUMPDEST",
    0x5D: "TLOAD",
    0x5E: "TSTORE",
    0x5F: "PUSH0",
    0xF3: "RETURN",
    0xFD: "REVERT",
    0xFE: "INVALID",
}


def op_name(b: int) -> str:
    if b in OPCODE_NAMES:
        return OPCODE_NAMES[b]
    if 0x60 <= b <= 0x7F:
        return f"PUSH{b - 0x5F}"
    if 0x80 <= b <= 0x8F:
        return f"DUP{b - 0x7F}"
    if 0x90 <= b <= 0x9F:
        return f"SWAP{b - 0x8F}"
    if 0xA0 <= b <= 0xA4:
        return f"LOG{b - 0xA0}"
    return f"OP_0x{b:02x}"


def strip_meta(code: bytes) -> tuple[bytes, int]:
    if len(code) < 4:
        return code, 0
    meta_len = int.from_bytes(code[-2:], "big")
    end = len(code) - 2 - meta_len
    if meta_len > 0 and end >= 0:
        return code[:end], meta_len
    return code, 0


def analyze_code(code: bytes) -> dict:
    counts: Counter[str] = Counter()
    push0_offsets: list[int] = []
    push1_zero_offsets: list[int] = []
    ins_count = 0
    i = 0
    n = len(code)

    while i < n:
        op = code[i]
        name = op_name(op)
        counts[name] += 1
        ins_count += 1

        if op == 0x5F:
            push0_offsets.append(i)
            i += 1
        elif 0x60 <= op <= 0x7F:
            width = op - 0x5F
            imm = code[i + 1 : i + 1 + width]
            if op == 0x60 and imm == b"\x00":
                push1_zero_offsets.append(i)
            i += 1 + width
        else:
            i += 1

    return {
        "ins_count": ins_count,
        "counts": counts,
        "push0_offsets": push0_offsets,
        "push1_zero_offsets": push1_zero_offsets,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze PUSH0 and opcode patterns in Contract_B and Contract_C.")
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
        info = analyze_code(stripped)
        c = info["counts"]

        p0 = len(info["push0_offsets"])
        p1z = len(info["push1_zero_offsets"])
        total_pushes = sum(v for k, v in c.items() if k.startswith("PUSH"))
        total_dups = sum(v for k, v in c.items() if k.startswith("DUP"))
        total_swaps = sum(v for k, v in c.items() if k.startswith("SWAP"))

        print(f"=== {label}: {addr} ===")
        print(f"  Stripped bytes : {len(stripped)} B (meta={meta_len} B) | Instructions : {info['ins_count']}")
        print(f"  PUSH0 (0x5f)   : {p0} | PUSH1 0x00 (0x6000) : {p1z}")
        print(f"  PUSH0 offsets  : {info['push0_offsets'][:12]}{'...' if p0 > 12 else ''}")
        print(f"  Stack/Flow     : PUSH={total_pushes}, DUP={total_dups}, SWAP={total_swaps}, JUMPDEST={c['JUMPDEST']}")
        print(f"  Storage/Events : SLOAD={c['SLOAD']}, SSTORE={c['SSTORE']}, LOG0..4={sum(c[f'LOG{k}'] for k in range(5))}")

        top_ops = ", ".join(f"{k}:{v}" for k, v in c.most_common(10))
        print(f"  Top 10 opcodes : {top_ops}\n")


if __name__ == "__main__":
    main()

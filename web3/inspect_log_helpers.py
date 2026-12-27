import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

TARGETS_BY_CONTRACT = {
    "Contract_B": {
        "addr": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
        "offsets": [0x0511, 0x0550, 0x05B3],
    },
    "Contract_C": {
        "addr": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
        "offsets": [0x0395],
    },
}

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


def strip_meta(code: bytes) -> bytes:
    if len(code) < 4:
        return code
    meta_len = int.from_bytes(code[-2:], "big")
    end = len(code) - 2 - meta_len
    return code[:end] if (meta_len > 0 and end >= 0) else code


def disassemble(code: bytes) -> list[dict]:
    out = []
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            out.append({"offset": i, "mnemonic": f"PUSH{w}", "imm_hex": "0x" + imm.hex()})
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
    parser = argparse.ArgumentParser(description="Inspect code around jump destinations called prior to LOG2.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    for label, cfg in TARGETS_BY_CONTRACT.items():
        addr = Web3.to_checksum_address(cfg["addr"])
        stripped = strip_meta(bytes(w3.eth.get_code(addr)))
        insns = disassemble(stripped)
        idx_by_off = {x["offset"]: idx for idx, x in enumerate(insns)}

        print(f"=== {label}: {addr} ===")
        for target_off in cfg["offsets"]:
            pos = idx_by_off.get(target_off)
            print(f"  -- Target offset 0x{target_off:04x} ({target_off}) --")
            if pos is None:
                print("    (exact offset not on instruction boundary)\n")
                continue
            for w in insns[pos : min(len(insns), pos + 18)]:
                imm = f" {w['imm_hex']}" if w["imm_hex"] else ""
                print(f"    @{w['offset']:>4} : {w['mnemonic']}{imm}")
            print()


if __name__ == "__main__":
    main()

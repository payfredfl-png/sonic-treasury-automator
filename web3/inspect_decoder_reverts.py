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
    0x00: "STOP",
    0x01: "ADD",
    0x02: "MUL",
    0x03: "SUB",
    0x04: "DIV",
    0x10: "LT",
    0x11: "GT",
    0x12: "SLT",
    0x13: "SGT",
    0x14: "EQ",
    0x15: "ISZERO",
    0x16: "AND",
    0x17: "OR",
    0x18: "XOR",
    0x19: "NOT",
    0x1A: "BYTE",
    0x1B: "SHL",
    0x1C: "SHR",
    0x1D: "SAR",
    0x20: "KECCAK256",
    0x30: "ADDRESS",
    0x31: "BALANCE",
    0x32: "ORIGIN",
    0x33: "CALLER",
    0x34: "CALLVALUE",
    0x35: "CALLDATALOAD",
    0x36: "CALLDATASIZE",
    0x37: "CALLDATACOPY",
    0x38: "CODESIZE",
    0x39: "CODECOPY",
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
    0x58: "PC",
    0x59: "MSIZE",
    0x5A: "GAS",
    0x5B: "JUMPDEST",
    0x5F: "PUSH0",
    0xA0: "LOG0",
    0xA1: "LOG1",
    0xA2: "LOG2",
    0xA3: "LOG3",
    0xA4: "LOG4",
    0xF3: "RETURN",
    0xFD: "REVERT",
    0xFE: "INVALID",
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
    insns: list[dict] = []
    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            width = op - 0x5F
            imm = code[i + 1 : i + 1 + width]
            val = int.from_bytes(imm, "big") if imm else 0
            insns.append({
                "offset": i,
                "op": op,
                "mnemonic": f"PUSH{width}",
                "imm_hex": "0x" + imm.hex(),
                "imm_int": val,
                "size": 1 + width,
            })
            i += 1 + width
        else:
            if 0x80 <= op <= 0x8F:
                m = f"DUP{op - 0x7F}"
            elif 0x90 <= op <= 0x9F:
                m = f"SWAP{op - 0x8F}"
            else:
                m = OP_NAMES.get(op, f"OP_0x{op:02x}")
            insns.append({
                "offset": i,
                "op": op,
                "mnemonic": m,
                "imm_hex": None,
                "imm_int": None,
                "size": 1,
            })
            i += 1
    return insns


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect ABI decoder and revert jumps in Contract_B & C.")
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

        jumpdests = {x["offset"] for x in insns if x["mnemonic"] == "JUMPDEST"}
        reverts = [x["offset"] for x in insns if x["mnemonic"] in ("REVERT", "INVALID")]

        # Trace static PUSH destination right before JUMP/JUMPI
        branch_targets: list[tuple[int, str, int | None, bool]] = []
        for idx, x in enumerate(insns):
            if x["mnemonic"] in ("JUMP", "JUMPI"):
                prev_push = None
                for back in range(idx - 1, max(-1, idx - 5), -1):
                    if insns[back]["mnemonic"].startswith("PUSH"):
                        prev_push = insns[back]["imm_int"]
                        break
                is_valid_dest = prev_push in jumpdests if prev_push is not None else False
                branch_targets.append((x["offset"], x["mnemonic"], prev_push, is_valid_dest))

        # Highlight calldata / decoder / bounds opcodes
        decoder_ops = [
            x for x in insns
            if x["mnemonic"] in (
                "CALLDATALOAD", "CALLDATASIZE", "CALLDATACOPY",
                "LT", "GT", "SHL", "SHR", "ISZERO", "ADD", "MUL"
            )
        ]

        print(f"================ {label}: {addr} (stripped={len(stripped)}B, meta={meta_len}B) ================")
        print(f"  JUMPDESTs ({len(jumpdests)}): {sorted(jumpdests)[:18]}{' ...' if len(jumpdests) > 18 else ''}")
        print(f"  REVERT/INVALID offsets ({len(reverts)}): {reverts}")

        # Show short instruction window around each REVERT
        for r_off in reverts:
            pos = next((i for i, item in enumerate(insns) if item["offset"] == r_off), None)
            if pos is not None:
                win = insns[max(0, pos - 5) : min(len(insns), pos + 2)]
                fmt = " -> ".join(
                    f"@{w['offset']}:{w['mnemonic']}" + (f"({w['imm_hex']})" if w["imm_hex"] else "")
                    for w in win
                )
                print(f"    revert@{r_off}: {fmt}")

        # Show JUMPIs that jump directly to a REVERT offset or within 4 bytes before a REVERT
        revert_set = set(reverts)
        near_revert_jumps = [
            (j_off, j_mnem, tgt)
            for j_off, j_mnem, tgt, _ in branch_targets
            if tgt is not None and any(0 <= (r - tgt) <= 4 for r in revert_set)
        ]
        print(f"  JUMPI/JUMP targeting near-REVERT blocks ({len(near_revert_jumps)}):")
        for j_off, j_mnem, tgt in near_revert_jumps:
            print(f"    @{j_off} {j_mnem} -> target 0x{tgt:04x} ({tgt})")

        print(f"  Decoder/bounds opcodes ({len(decoder_ops)}) — first 24:")
        for d in decoder_ops[:24]:
            extra = f"({d['imm_hex']} / {d['imm_int']})" if d["imm_hex"] else ""
            print(f"    @{d['offset']:>4} : {d['mnemonic']}{extra}")
        print()


if __name__ == "__main__":
    main()

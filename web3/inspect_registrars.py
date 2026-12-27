import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

TARGETS = [
    ("ProjectsRegistrar", "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"),
    ("ContractsRegistrar", "0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830"),
    ("FeeM_Core", "0x0B5f073135dF3f5671710F08b08C0c9258aECc35"),
]

# Standard EIP-1967 storage slots
EIP1967_SLOTS = {
    "eip1967.proxy.implementation": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
    "eip1967.proxy.admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
    "eip1967.proxy.beacon": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",
}

OP_NAMES = {
    0x00: "STOP", 0x01: "ADD", 0x02: "MUL", 0x03: "SUB", 0x04: "DIV",
    0x14: "EQ", 0x15: "ISZERO", 0x16: "AND", 0x1C: "SHR", 0x30: "ADDRESS",
    0x33: "CALLER", 0x34: "CALLVALUE", 0x35: "CALLDATALOAD", 0x36: "CALLDATASIZE",
    0x37: "CALLDATACOPY", 0x3D: "RETURNDATASIZE", 0x3E: "RETURNDATACOPY",
    0x50: "POP", 0x51: "MLOAD", 0x52: "MSTORE", 0x54: "SLOAD", 0x55: "SSTORE",
    0x56: "JUMP", 0x57: "JUMPI", 0x5B: "JUMPDEST", 0x5F: "PUSH0",
    0xF1: "CALL", 0xF2: "CALLCODE", 0xF3: "RETURN", 0xF4: "DELEGATECALL",
    0xFA: "STATICCALL", 0xFD: "REVERT", 0xFE: "INVALID",
}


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
                "width": w,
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
            out.append({"offset": i, "width": 0, "mnemonic": m, "imm_hex": None})
            i += 1
    return out


def slot_to_addr(slot_hex: str) -> str | None:
    clean = slot_hex.lower().replace("0x", "").rjust(64, "0")
    raw_20 = bytes.fromhex(clean[-40:])
    if int.from_bytes(raw_20, "big") == 0:
        return None
    return Web3.to_checksum_address("0x" + raw_20.hex())


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only inspection of EIP-1967 slots and bytecode on registrar contracts.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        insns = disassemble(code)

        print(f"=== {name}: {addr} ({len(code)} bytes) ===")
        print(f"  Full hex : 0x{code.hex()}")

        print("  EIP-1967 slots:")
        for s_label, s_key in EIP1967_SLOTS.items():
            val = bytes(w3.eth.get_storage_at(addr, s_key)).hex()
            if not val.startswith("0x"):
                val = "0x" + val
            parsed_addr = slot_to_addr(val)
            addr_note = f" -> address {parsed_addr}" if parsed_addr else " (zero)"
            print(f"    {s_label:<32}: {val}{addr_note}")

        print("  Disassembly:")
        for x in insns:
            imm = f" {x['imm_hex']}" if x["imm_hex"] else ""
            # Flag 20-byte constants (often hardcoded target addresses)
            flag = " [20-byte literal]" if x["width"] == 20 else ""
            print(f"    0x{x['offset']:04x} ({x['offset']:>3}) : {x['mnemonic']}{imm}{flag}")
        print()


if __name__ == "__main__":
    main()

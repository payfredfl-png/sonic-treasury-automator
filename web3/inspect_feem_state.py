import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

FEEM_TARGETS = [
    ("ProjectsRegistrar", "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"),
    ("ContractsRegistrar", "0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830"),
    ("FeeM_Core", "0x0B5f073135dF3f5671710F08b08C0c9258aECc35"),
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]

# Common zero-arg view signatures to probe safely via eth_call
ZERO_ARG_SIGS = [
    "owner()",
    "registrationFee()",
    "fee()",
    "projectCount()",
    "nextProjectId()",
    "projectsRegistrar()",
    "contractsRegistrar()",
    "feem()",
    "treasury()",
    "paused()",
]


def pad_word(hex_or_addr: str) -> str:
    cleaned = hex_or_addr.lower().removeprefix("0x").rjust(64, "0")
    return "0x" + cleaned


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only inspection of Sonic FeeM contracts and Contract_B / Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--slots", type=int, default=8, help="Number of storage slots 0..N-1 to inspect per target (default: 8)")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID}) at {args.rpc_url}")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    for name, raw_addr in FEEM_TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        code_hash = "0x" + Web3.keccak(code).hex().removeprefix("0x")
        print(f"=== {name}: {addr} | code={len(code)} bytes | keccak={code_hash[:18]}... ===")
        if len(code) == 0:
            print("  [!] No bytecode at address.\n")
            continue

        for sig in ZERO_ARG_SIGS:
            sel = "0x" + Web3.keccak(text=sig).hex().removeprefix("0x")[:8]
            try:
                res = w3.eth.call({"to": addr, "data": sel})
                if res and len(res) > 0:
                    val_hex = "0x" + bytes(res).hex().removeprefix("0x")
                    as_int = int.from_bytes(bytes(res[-32:]), "big") if len(res) >= 32 else 0
                    print(f"  call {sig:<24} ({sel}) -> raw={val_hex[:66]} (uint256={as_int})")
            except Exception:
                continue

        for slot in range(args.slots):
            slot_val = w3.eth.get_storage_at(addr, slot)
            hex_val = "0x" + bytes(slot_val).hex().removeprefix("0x")
            if int.from_bytes(bytes(slot_val), "big") != 0:
                print(f"  slot[{slot}] -> {hex_val}")
        print()

    # Probe mapping(address => uint256 / struct) style lookups for Contract_B and Contract_C on ContractsRegistrar
    reg_addr = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")
    print("=== ContractsRegistrar Slot-Hash Probes for Contract_B & Contract_C ===")
    for label, target in [
        ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
        ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
    ]:
        for base_slot in range(8):
            key_slot = "0x" + Web3.keccak(hexstr=pad_word(target) + pad_word(hex(base_slot))).hex().removeprefix("0x")
            val = w3.eth.get_storage_at(reg_addr, key_slot)
            if int.from_bytes(bytes(val), "big") != 0:
                print(f"  {label} @ baseSlot={base_slot} -> 0x{bytes(val).hex().removeprefix('0x')}")


if __name__ == "__main__":
    main()

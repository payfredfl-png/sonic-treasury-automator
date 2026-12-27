import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
REG_ADDR = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def word32_hex(val: int | str) -> str:
    if isinstance(val, int):
        h = format(val, "x")
    else:
        h = val.lower().removeprefix("0x")
    return h.rjust(64, "0")


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe mapping storage slots on ContractsRegistrar.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--max-slot", type=int, default=16, help="Base slots 0..N-1 to probe (default: 16)")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Connected to Sonic Mainnet (block: {w3.eth.block_number})")
    print(f"=== ContractsRegistrar Slot Probes ({REG_ADDR}) ===")

    hits = 0
    for label, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        for base_slot in range(args.max_slot):
            preimage_hex = word32_hex(addr) + word32_hex(base_slot)
            key_slot = "0x" + Web3.keccak(hexstr=preimage_hex).hex().removeprefix("0x")
            raw_val = bytes(w3.eth.get_storage_at(REG_ADDR, key_slot))
            if int.from_bytes(raw_val, "big") != 0:
                hits += 1
                print(f"  {label} @ baseSlot={base_slot} (slot {key_slot[:18]}...) -> 0x{raw_val.hex()}")

    if hits == 0:
        print(f"  No non-zero mapping hits in base slots 0..{args.max_slot - 1} for Contract_B or Contract_C.")


if __name__ == "__main__":
    main()

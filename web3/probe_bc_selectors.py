import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

SELECTORS = [
    "0x084bf5a0",
    "0x2a41fea0",
    "0x60906cd4",
    "0xfa159237",
]

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only eth_call probe for discovered selectors on Contract_B & Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")
    zero_word = "00" * 32

    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        print(f"=== {name}: {addr} ===")
        for sel in SELECTORS:
            # Probe 0 args, 1 word arg, and 2 word args via read-only eth_call
            variants = [
                ("0-arg", sel),
                ("1-word", sel + zero_word),
                ("2-word", sel + zero_word + zero_word),
            ]
            for v_label, calldata in variants:
                try:
                    out = bytes(w3.eth.call({"to": addr, "data": calldata}))
                    print(f"  {sel} [{v_label:<6}] -> OK ({len(out)} bytes): 0x{out.hex()[:66]}")
                except Exception as exc:
                    msg = str(exc)
                    if len(msg) > 90:
                        msg = msg[:90] + "..."
                    print(f"  {sel} [{v_label:<6}] -> revert/err: {msg}")
        print()


if __name__ == "__main__":
    main()

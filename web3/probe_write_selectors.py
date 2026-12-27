import argparse
from eth_abi import encode
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146
DEFAULT_SENDER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

SELECTORS = [
    "0x60906cd4",
    "0x084bf5a0",
]

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def build_cases(sender: str) -> list[tuple[str, str]]:
    one_addr = Web3.to_checksum_address("0x1111111111111111111111111111111111111111")
    return [
        ("uint256(1)", "0x" + encode(["uint256"], [1]).hex()),
        ("uint256(206572)", "0x" + encode(["uint256"], [206572]).hex()),
        ("address(sender)", "0x" + encode(["address"], [sender]).hex()),
        ("address(0x111...)", "0x" + encode(["address"], [one_addr]).hex()),
        ("uint256(1),uint256(1)", "0x" + encode(["uint256", "uint256"], [1, 1]).hex()),
        ("address(sender),uint256(1)", "0x" + encode(["address", "uint256"], [sender, 1]).hex()),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only eth_call and eth_estimateGas probe for 0x60906cd4 & 0x084bf5a0.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--sender", default=DEFAULT_SENDER, help=f"Simulated msg.sender (default: {DEFAULT_SENDER})")
    args = parser.parse_args()

    sender = Web3.to_checksum_address(args.sender)
    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number}) | sender={sender}\n")
    cases = build_cases(sender)

    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        print(f"=== {name}: {addr} ===")
        for sel in SELECTORS:
            for label, arg_hex in cases:
                data = sel + arg_hex.removeprefix("0x")
                tx_obj = {"from": sender, "to": addr, "data": data}

                call_status = ""
                try:
                    out = bytes(w3.eth.call(tx_obj))
                    call_status = f"call=OK({len(out)}B:0x{out.hex()[:24]})"
                except Exception as exc:
                    short_err = str(exc).splitlines()[0][:55]
                    call_status = f"call=REV({short_err})"

                gas_status = ""
                try:
                    est = int(w3.eth.estimate_gas(tx_obj))
                    gas_status = f"gas={est}"
                except Exception as exc:
                    short_err = str(exc).splitlines()[0][:55]
                    gas_status = f"gas=REV({short_err})"

                print(f"  {sel} | {label:<26} | {call_status} | {gas_status}")
        print()


if __name__ == "__main__":
    main()

import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

IMPLEMENTATIONS = [
    ("ProjectsRegistrar_Impl", "0x00eD801e03fF93476683d7a7A7152A2c15A26518"),
    ("ContractsRegistrar_Impl", "0x08bdF8C330C9F7b3cE9D5BEB7BE8D8e5D48B1422"),
    ("FeeM_Core_Impl", "0x1d7d642434003Fe49B82EfED4CF38dEf1AcA9736"),
]


def extract_push4_selectors(code: bytes) -> list[str]:
    selectors: list[str] = []
    seen: set[str] = set()
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            if w == 4 and len(imm) == 4:
                sel = "0x" + imm.hex()
                if sel not in seen:
                    seen.add(sel)
                    selectors.append(sel)
            i += 1 + w
        else:
            i += 1
    return selectors


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect implementation contracts behind Sonic FeeM proxies.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    for label, raw_addr in IMPLEMENTATIONS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        code_hash = Web3.keccak(code).hex()
        if not code_hash.startswith("0x"):
            code_hash = "0x" + code_hash
        sels = extract_push4_selectors(code)

        print(f"=== {label}: {addr} ===")
        print(f"  Runtime size : {len(code)} bytes")
        print(f"  Code hash    : {code_hash}")
        print(f"  PUSH4 count  : {len(sels)}")
        print(f"  Selectors    : {', '.join(sels[:25])}{' ...' if len(sels) > 25 else ''}\n")


if __name__ == "__main__":
    main()

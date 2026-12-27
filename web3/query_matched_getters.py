import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PROJECTS_PROXY = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
CONTRACTS_PROXY = "0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830"

CALLS = [
    ("ProjectsRegistrar", PROJECTS_PROXY, "registrationFee()", "0x14c44e09"),
    ("ProjectsRegistrar", PROJECTS_PROXY, "proxiableUUID()", "0x52d1902d"),
    ("ContractsRegistrar", CONTRACTS_PROXY, "projectsRegistrar()", "0xac57af46"),
    ("ContractsRegistrar", CONTRACTS_PROXY, "proxiableUUID()", "0x52d1902d"),
]


def decode_result(raw_bytes: bytes) -> str:
    if not raw_bytes:
        return "<empty response>"
    hex_str = "0x" + raw_bytes.hex()
    if len(raw_bytes) == 32:
        as_uint = int.from_bytes(raw_bytes, "big")
        as_addr = Web3.to_checksum_address("0x" + raw_bytes[-20:].hex())
        s_note = f", as_S={Decimal(as_uint)/Decimal(10**18):.8f}" if as_uint >= 10**15 else ""
        return f"{hex_str} | uint={as_uint}{s_note} | low20_addr={as_addr}"
    return hex_str


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only eth_call against matched registrar selectors.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--wallet", default=DEFAULT_WALLET, help="Wallet address for balance comparison")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    wallet = Web3.to_checksum_address(args.wallet)
    bal_wei = w3.eth.get_balance(wallet)
    bal_s = Decimal(bal_wei) / Decimal(10**18)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Wallet balance: {bal_s:.8f} S\n")

    for target_name, raw_to, sig, sel in CALLS:
        to_addr = Web3.to_checksum_address(raw_to)
        try:
            res = bytes(w3.eth.call({"to": to_addr, "data": sel}))
            formatted = decode_result(res)
        except Exception as exc:
            formatted = f"<revert/err: {exc.__class__.__name__}: {exc}>"
        print(f"  {target_name:<19} {sig:<22} ({sel}) -> {formatted}")


if __name__ == "__main__":
    main()

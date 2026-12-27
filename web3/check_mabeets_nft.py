import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
MABEETS_ADDR = "0x973670ce19594F857A7cD85EE834c7a74a941684"


def pad_addr(addr: str) -> str:
    return addr.lower().replace("0x", "").rjust(64, "0")


def pad_uint(val: int) -> str:
    return hex(val).replace("0x", "").rjust(64, "0")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only ERC-721 check for maBEETS Deposit positions.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--wallet", default=DEFAULT_WALLET, help="Wallet address to check")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    contract = Web3.to_checksum_address(MABEETS_ADDR)
    wallet = Web3.to_checksum_address(args.wallet)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Contract : {contract} (maBEETS Deposit)")
    print(f"[*] Wallet   : {wallet}\n")

    bal_raw = bytes(w3.eth.call({"to": contract, "data": "0x70a08231" + pad_addr(wallet)}))
    nft_count = int.from_bytes(bal_raw[:32].rjust(32, b"\x00"), "big") if bal_raw else 0
    print(f"  NFT position count (balanceOf): {nft_count}")

    for idx in range(nft_count):
        try:
            tid_raw = bytes(
                w3.eth.call({"to": contract, "data": "0x2f745c59" + pad_addr(wallet) + pad_uint(idx)})
            )
            token_id = int.from_bytes(tid_raw[:32].rjust(32, b"\x00"), "big")
            print(f"    Index {idx} -> tokenId = {token_id}")
            try:
                pos_raw = bytes(w3.eth.call({"to": contract, "data": "0x99fbab88" + pad_uint(token_id)}))
                print(f"      getPosition({token_id}) raw: 0x{pos_raw.hex()}")
            except Exception as p_exc:
                print(f"      getPosition({token_id}) err: {p_exc.__class__.__name__}")
        except Exception as e_exc:
            print(f"    Index {idx} -> err: {e_exc.__class__.__name__}")


if __name__ == "__main__":
    main()

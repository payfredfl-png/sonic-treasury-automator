import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

MABEETS_ADDR = "0x973670ce19594F857A7cD85EE834c7a74a941684"
TOKEN_IDS = [2492, 2504, 2517]


def pad_uint(val: int) -> str:
    return hex(val).replace("0x", "").rjust(64, "0")


def split_words(raw: bytes) -> list[int]:
    words = []
    for off in range(0, len(raw) - (len(raw) % 32), 32):
        words.append(int.from_bytes(raw[off : off + 32], "big"))
    return words


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only inspection of maBEETS positions via getPositionForId.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    addr = Web3.to_checksum_address(MABEETS_ADDR)
    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Contract : {addr} (maBEETS Deposit)\n")

    for tid in TOKEN_IDS:
        print(f"=== tokenId = {tid} ===")
        try:
            pos_raw = bytes(w3.eth.call({"to": addr, "data": "0xe48dc135" + pad_uint(tid)}))
            words = split_words(pos_raw)
            print(f"  getPositionForId({tid}) -> {len(words)} words ({len(pos_raw)} bytes)")
            for idx, w in enumerate(words):
                scaled = Decimal(w) / Decimal(10**18)
                print(f"    word[{idx}] : {w}  (1e18: {scaled:.8f})")
        except Exception as exc:
            print(f"  getPositionForId({tid}) -> <err: {exc.__class__.__name__}: {exc}>")

        try:
            rew_raw = bytes(w3.eth.call({"to": addr, "data": "0x12f7086c" + pad_uint(tid)}))
            rew_val = int.from_bytes(rew_raw[:32].rjust(32, b"\x00"), "big") if rew_raw else 0
            print(f"  pendingReward({tid})    -> {rew_val}  (1e18: {Decimal(rew_val)/Decimal(10**18):.8f})")
        except Exception as exc:
            print(f"  pendingReward({tid})    -> <err: {exc.__class__.__name__}: {exc}>")
        print()


if __name__ == "__main__":
    main()

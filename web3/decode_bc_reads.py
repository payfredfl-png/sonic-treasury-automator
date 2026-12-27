import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def decode_dynamic_bytes(raw: bytes) -> tuple[int, bytes, str]:
    """Decode standard ABI (offset, length, data) starting at offset 32."""
    if len(raw) < 64:
        return 0, b"", ""
    offset = int.from_bytes(raw[0:32], "big")
    if offset + 32 > len(raw):
        return 0, b"", ""
    length = int.from_bytes(raw[offset : offset + 32], "big")
    payload = raw[offset + 32 : offset + 32 + length]
    try:
        as_text = payload.decode("utf-8", errors="replace")
    except Exception:
        as_text = ""
    return length, payload, as_text


def main() -> None:
    parser = argparse.ArgumentParser(description="Decode 0x2a41fea0 and 0xfa159237 return values on Contract_B & C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")
    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        print(f"=== {name}: {addr} ===")

        r_num = bytes(w3.eth.call({"to": addr, "data": "0xfa159237"}))
        val_num = int.from_bytes(r_num[-32:], "big") if len(r_num) >= 32 else 0
        print(f"  0xfa159237 -> uint256={val_num} (hex=0x{val_num:x})")

        r_dyn = bytes(w3.eth.call({"to": addr, "data": "0x2a41fea0"}))
        length, payload, text = decode_dynamic_bytes(r_dyn)
        print(f"  0x2a41fea0 -> len={length} bytes | hex=0x{payload.hex()} | utf8={text!r}\n")


if __name__ == "__main__":
    main()

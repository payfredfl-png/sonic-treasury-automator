import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

PROJECTS_PROXY = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"

ZERO_ARG_SELECTORS = [
    "0x797669c9",
    "0xe63ab1e9",
    "0xe9347683",
    "0xee91ee83",
    "0xad3cb1cc",
    "0x7d0eef61",
    "0x62a2a47c",
    "0x3ac81b99",
    "0x14c44e09",  # registrationFee()
    "0x5c975abb",  # paused()
]

ROLE_LABELS = [
    "",
    "DEFAULT_ADMIN_ROLE",
    "ADMIN_ROLE",
    "PAUSER_ROLE",
    "UNPAUSER_ROLE",
    "REGISTRAR_ROLE",
    "PROJECT_REGISTRAR_ROLE",
    "CONTRACT_REGISTRAR_ROLE",
    "UPGRADER_ROLE",
    "OPERATOR_ROLE",
    "MANAGER_ROLE",
    "FEE_MANAGER_ROLE",
    "APPROVER_ROLE",
    "VERIFIER_ROLE",
]


def keccak_hex(text: str) -> str:
    h = Web3.keccak(text=text).hex().lower()
    return h if h.startswith("0x") else "0x" + h


def try_decode_abi_string(raw: bytes) -> str | None:
    if len(raw) < 96 or len(raw) % 32 != 0:
        return None
    offset = int.from_bytes(raw[0:32], "big")
    length = int.from_bytes(raw[32:64], "big")
    if offset != 32 or length > len(raw) - 64:
        return None
    payload = raw[64 : 64 + length]
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if text and all(ch.isprintable() for ch in text):
        return text
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Decode ABI strings and bytes32 values from ProjectsRegistrar getters.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--proxy", default=PROJECTS_PROXY, help="ProjectsRegistrar proxy address")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    proxy = Web3.to_checksum_address(args.proxy)
    known_hashes = {keccak_hex(lbl): lbl for lbl in ROLE_LABELS}

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Target Proxy : {proxy}\n")

    for sel in ZERO_ARG_SELECTORS:
        try:
            raw = bytes(w3.eth.call({"to": proxy, "data": sel}))
        except Exception as exc:
            print(f"  {sel} -> <revert/err: {exc.__class__.__name__}>")
            continue

        hex_raw = "0x" + raw.hex()
        decoded_str = try_decode_abi_string(raw)

        print(f"=== Selector {sel} ({len(raw)} bytes) ===")
        print(f"  Raw hex     : {hex_raw}")
        if decoded_str is not None:
            print(f"  ABI string  : {decoded_str!r}")

        if len(raw) == 32:
            val_uint = int.from_bytes(raw, "big")
            role_match = known_hashes.get(hex_raw.lower())
            maybe_addr = Web3.to_checksum_address("0x" + raw[-20:].hex()) if raw[:12] == b"\x00" * 12 and val_uint != 0 else None
            print(f"  uint256     : {val_uint}")
            if maybe_addr:
                print(f"  address     : {maybe_addr}")
            if role_match:
                print(f"  Role match  : {role_match}")
        elif len(raw) == 0:
            print("  Return      : empty (0x)")


if __name__ == "__main__":
    main()

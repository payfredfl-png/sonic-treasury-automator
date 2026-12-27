import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
CONTRACTS = {
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
}


def pad_addr(addr: str) -> str:
    return addr.lower().replace("0x", "").rjust(64, "0")


def pad_uint(val: int) -> str:
    return hex(val).replace("0x", "").rjust(64, "0")


def extract_push4_ordered(code: bytes) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            if w == 4 and len(imm) == 4:
                sel = "0x" + imm.hex().lower()
                if sel not in seen:
                    seen.add(sel)
                    out.append(sel)
            i += 1 + w
        else:
            i += 1
    return out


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
    return text if text and all(ch.isprintable() for ch in text) else None


def fmt_return(raw: bytes) -> str:
    if not raw:
        return "empty (0x)"
    s = try_decode_abi_string(raw)
    words = [raw[i : i + 32] for i in range(0, len(raw) - (len(raw) % 32), 32)]
    dec = [str(int.from_bytes(w, "big")) for w in words]
    extra = f" | str={s!r}" if s is not None else ""
    return f"{len(words)}w ({len(raw)}B): [{', '.join(dec)}]{extra} | 0x{raw.hex()}"


def try_call(w3: Web3, to_addr: str, data: str) -> tuple[bool, bytes]:
    try:
        raw = bytes(w3.eth.call({"to": to_addr, "data": data}))
        return True, raw
    except Exception:
        return False, b""


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only eth_call getter probe for Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    wallet = Web3.to_checksum_address(DEFAULT_WALLET)
    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")

    checksummed = {k: Web3.to_checksum_address(v) for k, v in CONTRACTS.items()}

    for name, addr in checksummed.items():
        code = bytes(w3.eth.get_code(addr))
        selectors = extract_push4_ordered(code)
        peer_name, peer_addr = next((k, v) for k, v in checksummed.items() if k != name)

        print(f"\n=== {name}: {addr} ({len(code)}B, {len(selectors)} PUSH4 selectors) ===")
        for sel in selectors:
            ok0, raw0 = try_call(w3, addr, sel)
            if ok0:
                print(f"  [0-ARG]       {sel} -> {fmt_return(raw0)}")

            for label, target in (("Wallet", wallet), (peer_name, peer_addr)):
                oka, rawa = try_call(w3, addr, sel + pad_addr(target))
                if oka:
                    print(f"  [ADDR:{label:<10}] {sel}({target}) -> {fmt_return(rawa)}")

            for u in (0, 1, 206572):
                oku, rawu = try_call(w3, addr, sel + pad_uint(u))
                if oku:
                    print(f"  [UINT:{u}] {sel}({u}) -> {fmt_return(rawu)}")


if __name__ == "__main__":
    main()

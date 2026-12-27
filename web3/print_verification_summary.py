import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

CONTRACTS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def extract_push4(code: bytes) -> list[str]:
    selectors: list[str] = []
    seen: set[str] = set()
    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if op == 0x63 and i + 4 < n:
            sel = "0x" + code[i + 1 : i + 5].hex()
            if sel not in seen:
                seen.add(sel)
                selectors.append(sel)
            i += 5
        elif 0x60 <= op <= 0x7F:
            i += 1 + (op - 0x5F)
        else:
            i += 1
    return selectors


def parse_cbor_map(data: bytes) -> dict:
    """Decode a CBOR map with major types 0, 2, 3, 4, 5."""
    if not data:
        return {}

    def read_uint(buf: bytes, pos: int, addl: int) -> tuple[int, int]:
        if addl < 24:
            return addl, pos
        sizes = {24: 1, 25: 2, 26: 4, 27: 8}
        if addl in sizes and pos + sizes[addl] <= len(buf):
            return int.from_bytes(buf[pos : pos + sizes[addl]], "big"), pos + sizes[addl]
        raise ValueError(f"Unsupported CBOR uint info {addl}")

    def decode_item(buf: bytes, pos: int):
        first = buf[pos]
        major = first >> 5
        addl = first & 0x1F
        val, idx = read_uint(buf, pos + 1, addl)
        if major == 0:
            return val, idx
        if major == 2:
            return buf[idx : idx + val], idx + val
        if major == 3:
            return buf[idx : idx + val].decode("utf-8", errors="replace"), idx + val
        if major == 4:
            arr = []
            cur = idx
            for _ in range(val):
                item, cur = decode_item(buf, cur)
                arr.append(item)
            return arr, cur
        if major == 5:
            obj = {}
            cur = idx
            for _ in range(val):
                k, cur = decode_item(buf, cur)
                v, cur = decode_item(buf, cur)
                obj[k] = v
            return obj, cur
        raise ValueError(f"Unsupported CBOR major type {major}")

    try:
        decoded, _ = decode_item(data, 0)
        return decoded if isinstance(decoded, dict) else {"_value": decoded}
    except Exception as exc:
        return {"_error": str(exc)}


def strip_metadata(code: bytes) -> tuple[bytes, bytes, dict]:
    total = len(code)
    if total < 4:
        return code, b"", {}
    meta_len = int.from_bytes(code[-2:], "big")
    suffix_start = total - 2 - meta_len
    if meta_len <= 0 or suffix_start < 0:
        return code, b"", {}
    meta_bytes = code[suffix_start : total - 2]
    stripped = code[:suffix_start]
    return stripped, meta_bytes, parse_cbor_map(meta_bytes)


def format_solc_version(raw_ver) -> str:
    if isinstance(raw_ver, bytes) and len(raw_ver) == 3:
        return f"{raw_ver[0]}.{raw_ver[1]}.{raw_ver[2]} (0x{raw_ver.hex()})"
    if isinstance(raw_ver, bytes):
        return f"0x{raw_ver.hex()}"
    return str(raw_ver)


def read_fingerprints(w3: Web3, addr: str) -> tuple[str, str]:
    try:
        r_num = bytes(w3.eth.call({"to": addr, "data": "0xfa159237"}))
        num_str = str(int.from_bytes(r_num[-32:], "big")) if len(r_num) >= 32 else "(short)"
    except Exception as exc:
        num_str = f"err({exc})"

    try:
        r_dyn = bytes(w3.eth.call({"to": addr, "data": "0x2a41fea0"}))
        if len(r_dyn) >= 64:
            off = int.from_bytes(r_dyn[0:32], "big")
            ln = int.from_bytes(r_dyn[off : off + 32], "big")
            tag_str = repr(r_dyn[off + 32 : off + 32 + ln].decode("utf-8", errors="replace"))
        else:
            tag_str = f"0x{r_dyn.hex()}"
    except Exception as exc:
        tag_str = f"err({exc})"

    return tag_str, num_str


def main() -> None:
    parser = argparse.ArgumentParser(description="Print SonicScan verification summary for Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    block_num = w3.eth.block_number
    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {block_num})\n")

    for label, raw_addr in CONTRACTS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        stripped, meta_bytes, meta_map = strip_metadata(code)

        full_hash = "0x" + Web3.keccak(code).hex().removeprefix("0x")
        stripped_hash = "0x" + Web3.keccak(stripped).hex().removeprefix("0x")
        sels = extract_push4(stripped)
        tag_val, num_val = read_fingerprints(w3, addr)

        solc_info = format_solc_version(meta_map.get("solc")) if "solc" in meta_map else "(not in CBOR)"
        ipfs_raw = meta_map.get("ipfs")
        ipfs_info = f"0x{ipfs_raw.hex()}" if isinstance(ipfs_raw, bytes) else "(none)"

        print(f"================ {label} ================")
        print(f"  Address          : {addr}")
        print(f"  Compiler (solc)  : {solc_info}")
        print(f"  Metadata CBOR    : {len(meta_bytes)} B (+2B len) | ipfs={ipfs_info}")
        print(f"  Sizes            : runtime={len(code)} B | stripped={len(stripped)} B")
        print(f"  Runtime Keccak   : {full_hash}")
        print(f"  Stripped Keccak  : {stripped_hash}")
        print(f"  PUSH4 Selectors  : {', '.join(sels) if sels else '(none)'}")
        print(f"  Read Checks      : 0x2a41fea0={tag_val} | 0xfa159237={num_val}")
        print()


if __name__ == "__main__":
    main()

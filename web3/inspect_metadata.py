import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

TARGETS = [
    ("Contract_B", "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"),
    ("Contract_C", "0x22d5598d45651eB117D00b38DdC679fa208493Ad"),
]


def parse_cbor_subset(data: bytes):
    """Lightweight CBOR decoder for Solidity metadata maps (major types 0, 2, 3, 4, 5)."""
    if not data:
        return None, 0

    def read_uint(buf: bytes, pos: int, addl: int) -> tuple[int, int]:
        if addl < 24:
            return addl, pos
        if addl == 24 and pos + 1 <= len(buf):
            return int.from_bytes(buf[pos : pos + 1], "big"), pos + 1
        if addl == 25 and pos + 2 <= len(buf):
            return int.from_bytes(buf[pos : pos + 2], "big"), pos + 2
        if addl == 26 and pos + 4 <= len(buf):
            return int.from_bytes(buf[pos : pos + 4], "big"), pos + 4
        if addl == 27 and pos + 8 <= len(buf):
            return int.from_bytes(buf[pos : pos + 8], "big"), pos + 8
        raise ValueError(f"Unsupported CBOR additional info {addl} at pos {pos}")

    def decode_item(buf: bytes, pos: int):
        if pos >= len(buf):
            raise ValueError("Unexpected end of CBOR buffer")
        first = buf[pos]
        major = first >> 5
        addl = first & 0x1F
        val, idx = read_uint(buf, pos + 1, addl)

        if major == 0:
            return val, idx
        if major == 2:
            end = idx + val
            if end > len(buf):
                raise ValueError("CBOR byte string overruns buffer")
            return buf[idx:end], end
        if major == 3:
            end = idx + val
            if end > len(buf):
                raise ValueError("CBOR text string overruns buffer")
            return buf[idx:end].decode("utf-8", errors="replace"), end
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
                obj[repr(k)] = v
            return obj, cur
        raise ValueError(f"Unsupported CBOR major type {major} at pos {pos}")

    try:
        return decode_item(data, 0)
    except Exception as exc:
        return f"<CBOR parse note: {exc}>", 0


def format_cbor_value(v) -> str:
    if isinstance(v, bytes):
        ver_hint = ""
        if len(v) == 3 and v[0] == 0:
            ver_hint = f" (solc {v[0]}.{v[1]}.{v[2]})"
        return f"bytes({len(v)}B): 0x{v.hex()}{ver_hint}"
    if isinstance(v, dict):
        parts = [f"{k}={format_cbor_value(val)}" for k, val in v.items()]
        return "{" + ", ".join(parts) + "}"
    return repr(v)


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect trailing Solidity metadata in Contract_B and Contract_C bytecode.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    for name, raw_addr in TARGETS:
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        total_len = len(code)
        print(f"=== {name}: {addr} | total runtime={total_len} bytes ===")

        if total_len < 4:
            print("  [!] Bytecode too short for trailing metadata length suffix.\n")
            continue

        meta_len = int.from_bytes(code[-2:], "big")
        suffix_start = total_len - 2 - meta_len

        print(f"  Last 2 bytes (big-endian uint16) : 0x{code[-2:].hex()} -> metadata_len={meta_len} bytes")
        if meta_len == 0 or suffix_start < 0 or suffix_start + meta_len > total_len - 2:
            print("  [!] No valid trailing CBOR metadata block found (meta_len=0 or out of bounds).")
            print(f"  Last 32 bytes of runtime code    : 0x{code[-32:].hex()}\n")
            continue

        meta_bytes = code[suffix_start : total_len - 2]
        code_without_meta = code[:suffix_start]
        print(f"  Code before metadata             : {len(code_without_meta)} bytes")
        print(f"  Metadata slice                   : bytes [{suffix_start}..{total_len - 2}] ({len(meta_bytes)} bytes)")
        print(f"  Metadata hex                     : 0x{meta_bytes.hex()}")

        printable = "".join(chr(ch) if 32 <= ch < 127 else "." for ch in meta_bytes)
        print(f"  Printable ASCII preview          : {printable}")

        decoded, consumed = parse_cbor_subset(meta_bytes)
        print(f"  CBOR consumed bytes              : {consumed} / {len(meta_bytes)}")
        if isinstance(decoded, dict):
            for k, val in decoded.items():
                print(f"    {k}: {format_cbor_value(val)}")
        else:
            print(f"  CBOR output                      : {format_cbor_value(decoded)}")
        print()


if __name__ == "__main__":
    main()

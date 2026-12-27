import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

ADDR_B = Web3.to_checksum_address("0xF0083B378f689fB71eD6dc91D8131dB36dA2688F")
ADDR_C = Web3.to_checksum_address("0x22d5598d45651eB117D00b38DdC679fa208493Ad")


def strip_metadata(code: bytes) -> tuple[bytes, bytes, int]:
    """Strip trailing CBOR metadata and its 2-byte big-endian length suffix if valid."""
    total = len(code)
    if total < 4:
        return code, b"", 0
    meta_len = int.from_bytes(code[-2:], "big")
    suffix_start = total - 2 - meta_len
    if meta_len <= 0 or suffix_start < 0:
        return code, b"", 0
    stripped = code[:suffix_start]
    meta_with_len = code[suffix_start:]
    return stripped, meta_with_len, meta_len


def main() -> None:
    parser = argparse.ArgumentParser(description="Strip trailing metadata and compare code slices of Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})\n")

    raw_b = bytes(w3.eth.get_code(ADDR_B))
    raw_c = bytes(w3.eth.get_code(ADDR_C))

    code_b, meta_b, mlen_b = strip_metadata(raw_b)
    code_c, meta_c, mlen_c = strip_metadata(raw_c)

    hash_b = "0x" + Web3.keccak(code_b).hex().removeprefix("0x")
    hash_c = "0x" + Web3.keccak(code_c).hex().removeprefix("0x")

    print(f"Contract_B ({ADDR_B}):")
    print(f"  Total runtime : {len(raw_b)} B | Stripped code : {len(code_b)} B | Meta+len : {len(meta_b)} B (meta={mlen_b} B)")
    print(f"  Stripped hash : {hash_b}")
    print(f"  Stripped hex  : 0x{code_b.hex()}\n")

    print(f"Contract_C ({ADDR_C}):")
    print(f"  Total runtime : {len(raw_c)} B | Stripped code : {len(code_c)} B | Meta+len : {len(meta_c)} B (meta={mlen_c} B)")
    print(f"  Stripped hash : {hash_c}")
    print(f"  Stripped hex  : 0x{code_c.hex()}\n")

    min_len = min(len(code_b), len(code_c))
    common_prefix = 0
    while common_prefix < min_len and code_b[common_prefix] == code_c[common_prefix]:
        common_prefix += 1

    same_at_same_offset = sum(1 for i in range(min_len) if code_b[i] == code_c[i])
    diff_at_same_offset = min_len - same_at_same_offset

    print("=== Stripped Code Comparison ===")
    print(f"  Length delta (B - C)         : {len(code_b) - len(code_c):+d} bytes ({len(code_b)} vs {len(code_c)})")
    print(f"  Identical leading prefix     : {common_prefix} bytes (0x{code_b[:common_prefix].hex() or ''})")
    print(f"  Compared overlap (0..{min_len - 1}) : {same_at_same_offset} same bytes, {diff_at_same_offset} differing bytes")

    # Show first divergence index and a short window around it
    if common_prefix < min_len:
        start = max(0, common_prefix - 8)
        end = min(min_len, common_prefix + 16)
        print(f"  First divergence at byte {common_prefix} (0x{common_prefix:x}):")
        print(f"    B[{start}..{end}] : 0x{code_b[start:end].hex()}")
        print(f"    C[{start}..{end}] : 0x{code_c[start:end].hex()}")
    elif len(code_b) != len(code_c):
        print(f"  Shorter contract is a prefix of the longer one up to byte {min_len}.")
    else:
        print("  Stripped bytecodes are 100% byte-for-byte identical.")


if __name__ == "__main__":
    main()

from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
FEEM_ADDRS = {
    "ProjectsRegistrar": "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f",
    "ProjectsContractsRegistrar": "0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830",
    "FeeM_Core": "0x0B5f073135dF3f5671710F08b08C0c9258aECc35",
    "Dispute_Resolver": "0xF2169D8A17aA40cc31e1b43E4FbB2d19CA099310",
}

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

codes = {}
for name, addr in FEEM_ADDRS.items():
    cs = Web3.to_checksum_address(addr)
    hx = w3.eth.get_code(cs).hex().removeprefix("0x").lower()
    codes[name] = (cs, hx)
    print(f"[*] {name:28s} ({cs}) -> {len(hx)//2} bytes")
    print(f"    0x{hx}")

names = list(codes.keys())
base_name = names[0]
_, base_hx = codes[base_name]

print(f"\n[*] Comparing against {base_name}:")
for name in names[1:]:
    _, other_hx = codes[name]
    if other_hx == base_hx:
        print(f"    [+] {name}: byte-for-byte IDENTICAL")
    else:
        diffs = [
            (idx, base_hx[idx : idx + 2], other_hx[idx : idx + 2])
            for idx in range(0, max(len(base_hx), len(other_hx)), 2)
            if base_hx[idx : idx + 2] != other_hx[idx : idx + 2]
        ]
        print(f"    [!] {name}: DIFFERS at {len(diffs)} byte offset(s): {diffs[:10]}")

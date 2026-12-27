from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
EIP1967_IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc54"

TARGETS = {
    "FeeM_Core": "0x0b5f073135df3f5671710f08b08c0c9258aecc35",
    "Dispute_Resolver": "0xF2169D8A17aA40cc31e1b43E4FbB2d19CA099310",
}

CANDIDATE_SIGS = [
    "owner()",
    "claim(uint256)",
    "claimRewards(uint256)",
    "withdraw(uint256)",
    "pendingRewards(uint256)",
    "rewards(uint256)",
    "projects(uint256)",
    "dispute(uint256,string)",
    "resolveDispute(uint256,bool)",
    "isDisputed(uint256)",
    "registrar()",
    "contractsRegistrar()",
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

selector_map = {
    w3.keccak(text=sig)[:4].hex().removeprefix("0x").lower(): sig
    for sig in CANDIDATE_SIGS
}

print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id})\n")

for label, addr in TARGETS.items():
    cs_addr = Web3.to_checksum_address(addr)
    code_bytes = w3.eth.get_code(cs_addr)
    hex_code = code_bytes.hex().removeprefix("0x").lower()
    total_bytes = len(hex_code) // 2

    print(f"=== {label}: {cs_addr} ===")
    if total_bytes == 0:
        print("  [-] No deployed bytecode at address.\n")
        continue

    print(f"  [*] Bytecode length: {total_bytes} bytes")

    slot_val = w3.eth.get_storage_at(cs_addr, EIP1967_IMPL_SLOT).hex().removeprefix("0x")
    if int(slot_val, 16) != 0:
        impl_addr = Web3.to_checksum_address("0x" + slot_val[-40:])
        print(f"  [+] EIP-1967 Implementation: {impl_addr}")
    else:
        print("  [*] EIP-1967 Implementation slot: 0x0 (none / non-standard slot)")

    push4_list = []
    i = 0
    while i < total_bytes:
        op = int(hex_code[i * 2 : i * 2 + 2], 16)
        if op == 0x63 and i + 4 < total_bytes:
            sel = hex_code[(i + 1) * 2 : (i + 5) * 2]
            matched_name = selector_map.get(sel, "unknown")
            push4_list.append((i, sel, matched_name))
            i += 5
        elif 0x60 <= op <= 0x7F:
            i += 1 + (op - 0x5F)
        else:
            i += 1

    print(f"  [+] PUSH4 selectors found ({len(push4_list)}):")
    for offset, sel, name in push4_list:
        print(f"      offset 0x{offset:04x} -> 0x{sel} ({name})")
    print()

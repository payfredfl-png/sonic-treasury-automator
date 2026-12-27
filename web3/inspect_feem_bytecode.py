from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACTS_REGISTRAR_HEX = "dc2b0d2dd2b7759d97d50db4eabdc36973110830"

TARGETS = {
    "Contract_A": "0x612ee9A8c9A28D236efdA9DD1aa76219Af5bEa37",
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
}

SIGNATURES = [
    "registerMe()",
    "registerMe(uint256)",
    "registerFeeM()",
    "registerFeeM(uint256)",
    "selfRegister(uint256)",
    "registerProject(uint256)",
    "owner()",
    "execute(address,uint256,bytes)",
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

selector_map = {
    sig: w3.keccak(text=sig)[:4].hex().removeprefix("0x")
    for sig in SIGNATURES
}
self_register_sel = selector_map["selfRegister(uint256)"]

print(f"[*] Connected to Sonic Mainnet (Chain ID: {w3.eth.chain_id})")
print(f"[*] Target FeeM ProjectsContractsRegistrar: 0x{CONTRACTS_REGISTRAR_HEX}")
print(f"[*] Target selfRegister(uint256) selector: 0x{self_register_sel}\n")

for label, addr in TARGETS.items():
    cs_addr = Web3.to_checksum_address(addr)
    code_bytes = w3.eth.get_code(cs_addr)
    bytecode = code_bytes.hex().removeprefix("0x").lower()

    print(f"=== {label}: {cs_addr} ===")
    if not bytecode:
        print("  [-] No deployed bytecode (EOA or empty contract)\n")
        continue

    print(f"  [*] Bytecode size: {len(code_bytes)} bytes")

    has_registrar = CONTRACTS_REGISTRAR_HEX in bytecode
    has_self_reg_sel = self_register_sel in bytecode
    print(f"  [{'+' if has_registrar else '-'}] Hardcoded ContractsRegistrar address: {has_registrar}")
    print(f"  [{'+' if has_self_reg_sel else '-'}] Embedded selfRegister(uint256) selector: {has_self_reg_sel}")

    matched_sigs = []
    for sig, sel in selector_map.items():
        # PUSH4 opcode (0x63) followed by 4-byte function selector
        if f"63{sel}" in bytecode:
            matched_sigs.append(f"{sig} (0x{sel})")

    if matched_sigs:
        print("  [+] Matched PUSH4 selectors:")
        for item in matched_sigs:
            print(f"      - {item}")
    else:
        print("  [-] No standard FeeM/owner PUSH4 selectors matched.")

    if "owner()" in [m.split(" ")[0] for m in matched_sigs]:
        try:
            owner_raw = w3.eth.call({"to": cs_addr, "data": "0x" + selector_map["owner()"]})
            if len(owner_raw) >= 32:
                owner_addr = Web3.to_checksum_address("0x" + owner_raw[-20:].hex())
                print(f"  [+] owner() -> {owner_addr}")
        except Exception as exc:
            print(f"  [-] owner() call reverted: {exc}")
    print()

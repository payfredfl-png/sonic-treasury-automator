from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACTS_REG = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")

CALLERS = {
    "Deployer": "0x2F716F6e776Bb2AAaDB160A3791c484157428718",
    "Contract_A": "0x612ee9A8c9A28D236efdA9DD1aa76219Af5bEa37",
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
}

VIEW_CANDIDATES = [
    "owner()",
    "projects(address)",
    "projectOf(address)",
    "getProject(address)",
    "getProjectId(address)",
    "contractToProject(address)",
    "registeredContracts(address)",
    "isRegistered(address)",
]

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

sel_self_reg = w3.keccak(text="selfRegister(uint256)")[:4].hex().removeprefix("0x")
calldata_self_reg_1 = "0x" + sel_self_reg + (1).to_bytes(32, "big").hex()

print(f"[*] Simulating selfRegister(1) on {CONTRACTS_REG} across callers:")
for label, addr in CALLERS.items():
    cs_caller = Web3.to_checksum_address(addr)
    try:
        res = w3.eth.call({"from": cs_caller, "to": CONTRACTS_REG, "data": calldata_self_reg_1})
        print(f"    [+] {label:10s} ({cs_caller}) -> Succeeded! ret={res.hex()}")
    except Exception as exc:
        print(f"    [-] {label:10s} ({cs_caller}) -> {exc}")

print(f"\n[*] Probing read-only getters on {CONTRACTS_REG} for Deployer & Contract_A:")
for sig in VIEW_CANDIDATES:
    s_hex = w3.keccak(text=sig)[:4].hex().removeprefix("0x")
    if sig.endswith("()"):
        data = "0x" + s_hex
        try:
            out = w3.eth.call({"to": CONTRACTS_REG, "data": data})
            print(f"    [+] {sig:28s} -> {out.hex()}")
        except Exception:
            pass
    elif sig.endswith("(address)"):
        for target_label, target_addr in [("Deployer", CALLERS["Deployer"]), ("Contract_A", CALLERS["Contract_A"])]:
            padded = Web3.to_checksum_address(target_addr).lower().removeprefix("0x").rjust(64, "0")
            data = "0x" + s_hex + padded
            try:
                out = w3.eth.call({"to": CONTRACTS_REG, "data": data})
                if len(out) >= 32:
                    val_int = int.from_bytes(out[-32:], "big")
                    print(f"    [+] {sig:28s} [{target_label}] -> uint/word={val_int} (hex={out.hex()})")
            except Exception:
                pass

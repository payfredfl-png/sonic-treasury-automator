import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

IMPLEMENTATIONS = {
    "ProjectsRegistrar_Impl": "0x00eD801e03fF93476683d7a7A7152A2c15A26518",
    "ContractsRegistrar_Impl": "0x08bdF8C330C9F7b3cE9D5BEB7BE8D8e5D48B1422",
}

REGISTRATION_CANDIDATES = [
    # Sonic FeeM project registration & contract self-registration signatures
    "register(address,address,string,string)",
    "register(address,address,string)",
    "register(string,string)",
    "selfRegister(uint256)",
    "selfRegister(uint256,address)",

    # Project registration variations
    "registerProject(address,address,string,string)",
    "registerProject(address,address,string)",
    "registerProject(address,string,string)",
    "registerProject(string,string)",
    "registerProject(string)",
    "registerProject(uint256,address)",
    "createProject(address,address,string,string)",
    "createProject(address,address,string)",
    "createProject(string,string)",
    "createProject(string)",

    # Contract attachment / linking / registration variations
    "registerContract(uint256,address,address)",
    "registerContract(address,address)",
    "registerContracts(uint256,address,address[])",
    "registerContracts(address[])",
    "addContract(uint256,address,address)",
    "addContract(address,address)",
    "addContracts(uint256,address[])",
    "linkContract(uint256,address,address)",
    "linkContract(address,address)",
    "attachContract(uint256,address)",
    "bindContract(uint256,address)",
    "verifyContract(uint256,address)",
    "verifyContract(address)",

    # Project / contract lookup & recipient updates
    "getProjectInfo(uint256)",
    "projectInfo(uint256)",
    "projectOwner(uint256)",
    "isProjectOwner(uint256,address)",
    "getContracts(uint256)",
    "contractsOf(uint256)",
    "projectContracts(uint256)",
    "contractProject(address)",
    "setRewardsRecipient(address,address)",
    "updateRewardsRecipient(uint256,address)",
]


def extract_push4_selectors(code: bytes) -> set[str]:
    selectors: set[str] = set()
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            if w == 4 and len(imm) == 4:
                selectors.add("0x" + imm.hex().lower())
            i += 1 + w
        else:
            i += 1
    return selectors


def selector_of(sig: str) -> str:
    h = Web3.keccak(text=sig).hex()
    if not h.startswith("0x"):
        h = "0x" + h
    return h[:10].lower()


def main() -> None:
    parser = argparse.ArgumentParser(description="Test project registration and contract linking selectors.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    by_sel: dict[str, list[str]] = {}
    for sig in REGISTRATION_CANDIDATES:
        sel = selector_of(sig)
        by_sel.setdefault(sel, []).append(sig)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] Testing {len(REGISTRATION_CANDIDATES)} registration/linking signatures ({len(by_sel)} unique selectors)\n")

    for label, raw_addr in IMPLEMENTATIONS.items():
        addr = Web3.to_checksum_address(raw_addr)
        code = bytes(w3.eth.get_code(addr))
        push4_set = extract_push4_selectors(code)
        hits = sorted(by_sel.keys() & push4_set)

        print(f"=== {label}: {addr} ===")
        if not hits:
            print("  No matches in this batch.\n")
            continue
        for sel in hits:
            for sig in by_sel[sel]:
                print(f"  [MATCH] {sel} -> {sig}")
        print()


if __name__ == "__main__":
    main()

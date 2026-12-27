import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PROJECTS_PROXY = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
PROJECTS_IMPL = "0x00eD801e03fF93476683d7a7A7152A2c15A26518"
CONTRACTS_IMPL = "0x08bdF8C330C9F7b3cE9D5BEB7BE8D8e5D48B1422"

TARGETS = {
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
    "Wallet": DEFAULT_WALLET,
}

ZERO_ARG_GETTERS = [
    "registrationFee()",
    "fee()",
    "projectCount()",
    "projectsCount()",
    "nextProjectId()",
    "owner()",
    "paused()",
]

ADDRESS_GETTERS = [
    "projectIdOf(address)",
    "getProjectId(address)",
    "contractToProject(address)",
    "contractsToProjects(address)",
    "projectOf(address)",
    "isRegistered(address)",
    "projectsByOwner(address)",
]


def pad_addr(addr: str) -> str:
    return addr.lower().replace("0x", "").rjust(64, "0")


def sel_of(sig: str) -> str:
    h = Web3.keccak(text=sig).hex()
    if not h.startswith("0x"):
        h = "0x" + h
    return h[:10].lower()


def extract_push4(code: bytes) -> set[str]:
    out: set[str] = set()
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            w = op - 0x5F
            imm = code[i + 1 : i + 1 + w]
            if w == 4 and len(imm) == 4:
                out.add("0x" + imm.hex().lower())
            i += 1 + w
        else:
            i += 1
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only probe of FeeM registrar getters for Contract_B and Contract_C.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--contracts-proxy", default="", help="Optional ContractsRegistrar proxy address if known")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    proj_proxy = Web3.to_checksum_address(PROJECTS_PROXY)
    proj_impl = Web3.to_checksum_address(PROJECTS_IMPL)
    ctrl_impl = Web3.to_checksum_address(CONTRACTS_IMPL)

    proj_sels = extract_push4(bytes(w3.eth.get_code(proj_impl)))
    ctrl_sels = extract_push4(bytes(w3.eth.get_code(ctrl_impl)))

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    print(f"[*] ProjectsRegistrar Proxy : {proj_proxy}")
    print(f"[*] ProjectsRegistrar Impl  : {proj_impl} ({len(proj_sels)} PUSH4 selectors)")
    print(f"[*] ContractsRegistrar Impl : {ctrl_impl} ({len(ctrl_sels)} PUSH4 selectors)\n")

    print("=== Matched Candidate Selectors in Implementations ===")
    for sig in ZERO_ARG_GETTERS + ADDRESS_GETTERS:
        s = sel_of(sig)
        in_p = "ProjectsImpl" if s in proj_sels else ""
        in_c = "ContractsImpl" if s in ctrl_sels else ""
        locs = ", ".join(x for x in (in_p, in_c) if x)
        if locs:
            print(f"  [MATCH] {s} -> {sig:<30} ({locs})")

    print("\n=== Read-Only 0-Arg Calls on ProjectsRegistrar Proxy ===")
    for sig in ZERO_ARG_GETTERS:
        s = sel_of(sig)
        if s not in proj_sels:
            continue
        try:
            raw = bytes(w3.eth.call({"to": proj_proxy, "data": s}))
            val_int = int.from_bytes(raw[:32].rjust(32, b"\x00"), "big") if raw else 0
            extra = f" ({Decimal(val_int)/Decimal(10**18):.8f} S)" if "fee" in sig.lower() else ""
            print(f"  {sig:<22} -> {val_int}{extra}  [raw=0x{raw.hex()}]")
        except Exception as exc:
            print(f"  {sig:<22} -> <err: {exc.__class__.__name__}>")

    print("\n=== Read-Only Address Getters on ProjectsRegistrar Proxy ===")
    for label, raw_addr in TARGETS.items():
        addr = Web3.to_checksum_address(raw_addr)
        print(f"  -- {label}: {addr} --")
        for sig in ADDRESS_GETTERS:
            s = sel_of(sig)
            if s not in proj_sels:
                continue
            try:
                raw = bytes(w3.eth.call({"to": proj_proxy, "data": s + pad_addr(addr)}))
                val_int = int.from_bytes(raw[:32].rjust(32, b"\x00"), "big") if raw else 0
                print(f"    {sig:<28} -> {val_int}  [raw=0x{raw.hex()}]")
            except Exception as exc:
                print(f"    {sig:<28} -> <err: {exc.__class__.__name__}>")

    if args.contracts_proxy:
        c_proxy = Web3.to_checksum_address(args.contracts_proxy)
        print(f"\n=== Read-Only Address Getters on ContractsRegistrar Proxy ({c_proxy}) ===")
        for label, raw_addr in TARGETS.items():
            addr = Web3.to_checksum_address(raw_addr)
            print(f"  -- {label}: {addr} --")
            for sig in ADDRESS_GETTERS:
                s = sel_of(sig)
                if s not in ctrl_sels:
                    continue
                try:
                    raw = bytes(w3.eth.call({"to": c_proxy, "data": s + pad_addr(addr)}))
                    val_int = int.from_bytes(raw[:32].rjust(32, b"\x00"), "big") if raw else 0
                    print(f"    {sig:<28} -> {val_int}  [raw=0x{raw.hex()}]")
                except Exception as exc:
                    print(f"    {sig:<28} -> <err: {exc.__class__.__name__}>")


if __name__ == "__main__":
    main()

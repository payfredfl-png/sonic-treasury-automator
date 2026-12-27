import argparse
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PROJECTS_PROXY = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
PROJECTS_IMPL = "0x00eD801e03fF93476683d7a7A7152A2c15A26518"
CONTRACTS_IMPL = "0x08bdF8C330C9F7b3cE9D5BEB7BE8D8e5D48B1422"

ADDR_TARGETS = {
    "Contract_B": "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F",
    "Contract_C": "0x22d5598d45651eB117D00b38DdC679fa208493Ad",
    "Wallet": DEFAULT_WALLET,
}

KNOWN_NON_GETTERS = {
    "0x01ffc9a7",  # supportsInterface(bytes4)
    "0x14c44e09",  # registrationFee()
    "0x1e60fd14",  # selfRegister(uint256)
    "0x248a9ca3",  # getRoleAdmin(bytes32)
    "0x2f2ff15d",  # grantRole(bytes32,address)
    "0x36568abe",  # renounceRole(bytes32,address)
    "0x3f4ba83a",  # unpause()
    "0x4e487b71",  # Panic(uint256)
    "0x4f1ef286",  # upgradeToAndCall(address,bytes)
    "0x52d1902d",  # proxiableUUID()
    "0x5c975abb",  # paused()
    "0x676bea67",  # register(address,address,string,string)
    "0x8456cb59",  # pause()
    "0x91d14854",  # hasRole(bytes32,address)
    "0xa217fddf",  # DEFAULT_ADMIN_ROLE()
    "0xd547741f",  # revokeRole(bytes32,address)
    "0xffffffff",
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


def try_call(w3: Web3, to_addr: str, data: str) -> tuple[bool, bytes]:
    try:
        raw = bytes(w3.eth.call({"to": to_addr, "data": data}))
        return True, raw
    except Exception:
        return False, b""


def fmt_word_summary(raw: bytes) -> str:
    if not raw:
        return "empty (0x)"
    words = [raw[i : i + 32] for i in range(0, len(raw) - (len(raw) % 32), 32)]
    parts = []
    for idx, w in enumerate(words[:4]):
        u = int.from_bytes(w, "big")
        maybe_addr = Web3.to_checksum_address("0x" + w[-20:].hex()) if w[:12] == b"\x00" * 12 and u != 0 else None
        if maybe_addr:
            parts.append(f"w[{idx}]={u} (addr:{maybe_addr})")
        else:
            parts.append(f"w[{idx}]={u}")
    more = f" ... (+{len(words) - 4} words)" if len(words) > 4 else ""
    return f"{len(words)}w ({len(raw)}B): " + ", ".join(parts) + more


def probe_proxy_for_impl(w3: Web3, impl_label: str, impl_addr: str, proxy_addr: str) -> None:
    sels = [s for s in extract_push4_ordered(bytes(w3.eth.get_code(impl_addr))) if s not in KNOWN_NON_GETTERS]
    print(f"\n=== {impl_label} -> Proxy {proxy_addr} ({len(sels)} unmatched selectors) ===")

    hits = 0
    for sel in sels:
        # 1. 0-arg getter
        ok, raw = try_call(w3, proxy_addr, sel)
        if ok:
            hits += 1
            print(f"  [0-ARG]  {sel} -> {fmt_word_summary(raw)} | 0x{raw.hex()}")

        # 2. address arg (Contract_B, Contract_C, Wallet)
        for label, target in ADDR_TARGETS.items():
            ok_a, raw_a = try_call(w3, proxy_addr, sel + pad_addr(target))
            if ok_a:
                hits += 1
                print(f"  [ADDR:{label:<10}] {sel}({target}) -> {fmt_word_summary(raw_a)} | 0x{raw_a.hex()}")

        # 3. uint256 arg (0, 1, 2)
        for u in (0, 1, 2):
            ok_u, raw_u = try_call(w3, proxy_addr, sel + pad_uint(u))
            if ok_u:
                hits += 1
                print(f"  [UINT:{u}] {sel}({u}) -> {fmt_word_summary(raw_u)} | 0x{raw_u.hex()}")

    print(f"  Total non-reverting probe hits: {hits}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only eth_call probe for unmatched selectors in FeeM registrars.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--projects-proxy", default=PROJECTS_PROXY, help="ProjectsRegistrar proxy address")
    parser.add_argument("--contracts-proxy", default="", help="Optional ContractsRegistrar proxy address")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {w3.eth.block_number})")
    probe_proxy_for_impl(
        w3,
        "ProjectsRegistrar_Impl",
        Web3.to_checksum_address(PROJECTS_IMPL),
        Web3.to_checksum_address(args.projects_proxy),
    )

    if args.contracts_proxy:
        probe_proxy_for_impl(
            w3,
            "ContractsRegistrar_Impl",
            Web3.to_checksum_address(CONTRACTS_IMPL),
            Web3.to_checksum_address(args.contracts_proxy),
        )


if __name__ == "__main__":
    main()

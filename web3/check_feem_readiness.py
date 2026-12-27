import argparse
from decimal import Decimal
from philosophy import get_framework  # noqa: F401
from web3 import Web3

DEFAULT_RPC = "https://rpc.soniclabs.com"
CHAIN_ID = 146

DEFAULT_WALLET = "0x2F716F6e776Bb2AAaDB160A3791c484157428718"
PROJECTS_REGISTRAR = "0x897d37f040Ec8DEFFD0ae1De743e1b1a14cf221f"
CONTRACTS_REGISTRAR = "0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830"
FEEM_CORE = "0x0B5f073135dF3f5671710F08b08C0c9258aECc35"

CONTRACT_B = "0xF0083B378f689fB71eD6dc91D8131dB36dA2688F"
CONTRACT_C = "0x22d5598d45651eB117D00b38DdC679fa208493Ad"

DEFAULT_DEPOSIT_S = Decimal("25.0")

# Candidate read-only selectors to probe via eth_call (0-arg getters)
READ_PROBES = [
    ("registrationFee()", "0x5c36b186"),
    ("fee()", "0xddca3f43"),
    ("deposit()", "0x0644ecee"),
    ("minDeposit()", "0x6703807b"),
    ("owner()", "0x8da5cb5b"),
    ("paused()", "0x5c975abb"),
]

# Address-keyed read probes (padded 32-byte address arg)
ADDR_PROBES = [
    ("isRegistered(address)", "0x3482534d"),
    ("registered(address)", "0xf25b224f"),
    ("contractToProject(address)", "0x6f9f0e4f"),
    ("projectsByOwner(address)", "0x8e578d24"),
]


def fmt_s(wei: int) -> str:
    return f"{Decimal(wei) / Decimal(10**18):.8f} S"


def try_0arg_call(w3: Web3, to_addr: str, selector: str) -> str:
    try:
        raw = w3.eth.call({"to": to_addr, "data": selector})
        b = bytes(raw)
        if not b:
            return "<empty bytes>"
        as_int = int.from_bytes(b[:32].rjust(32, b"\x00"), "big")
        return f"0x{b.hex()} (uint={as_int}, as_S={Decimal(as_int)/Decimal(10**18):.6f})"
    except Exception as exc:
        return f"<revert/err: {exc.__class__.__name__}>"


def try_addr_call(w3: Web3, to_addr: str, selector: str, arg_addr: str) -> str:
    padded = arg_addr.lower().replace("0x", "").rjust(64, "0")
    try:
        raw = w3.eth.call({"to": to_addr, "data": selector + padded})
        b = bytes(raw)
        if not b:
            return "<empty bytes>"
        as_int = int.from_bytes(b[:32].rjust(32, b"\x00"), "big")
        return f"0x{b.hex()} (uint={as_int})"
    except Exception as exc:
        return f"<revert/err: {exc.__class__.__name__}>"


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only check of S balance, FeeM deposit, and registrar state.")
    parser.add_argument("--rpc-url", default=DEFAULT_RPC, help=f"Sonic RPC URL (default: {DEFAULT_RPC})")
    parser.add_argument("--wallet", default=DEFAULT_WALLET, help="Wallet address to check balance for")
    parser.add_argument("--gas-buffer", default="0.10", help="Extra S buffer for gas (default: 0.10)")
    args = parser.parse_args()

    w3 = Web3(Web3.HTTPProvider(args.rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected() or w3.eth.chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Failed to connect to Sonic Mainnet ({CHAIN_ID})")

    block = w3.eth.block_number
    wallet = Web3.to_checksum_address(args.wallet)
    proj_reg = Web3.to_checksum_address(PROJECTS_REGISTRAR)
    cont_reg = Web3.to_checksum_address(CONTRACTS_REGISTRAR)
    feem_core = Web3.to_checksum_address(FEEM_CORE)

    bal_wei = w3.eth.get_balance(wallet)
    bal_s = Decimal(bal_wei) / Decimal(10**18)
    gas_buf = Decimal(args.gas_buffer)

    print(f"[*] Sonic Mainnet (Chain ID: {CHAIN_ID}, block: {block})")
    print(f"[*] Wallet : {wallet}")
    print(f"[*] Balance: {bal_s:.8f} S ({bal_wei} wei)\n")

    print("=== 1. ProjectsRegistrar Read-Only Checks ===")
    proj_code = bytes(w3.eth.get_code(proj_reg))
    print(f"  Address : {proj_reg} (code_bytes={len(proj_code)})")

    detected_fee_s: Decimal | None = None
    for label, sel in READ_PROBES:
        res = try_0arg_call(w3, proj_reg, sel)
        print(f"  {label:<22} -> {res}")
        if label in ("registrationFee()", "fee()", "deposit()", "minDeposit()") and "(uint=" in res:
            try:
                uint_val = int(res.split("(uint=")[1].split(",")[0])
                if 10**18 <= uint_val <= 10**24:
                    detected_fee_s = Decimal(uint_val) / Decimal(10**18)
            except ValueError:
                pass

    fee_s = detected_fee_s if detected_fee_s is not None else DEFAULT_DEPOSIT_S
    target_total_s = fee_s + gas_buf
    shortfall_s = max(Decimal("0"), target_total_s - bal_s)

    print(f"\n  Fee used for estimate : {fee_s} S ({'from getter' if detected_fee_s is not None else 'standard 25.0 S FeeM deposit'})")
    print(f"  Target with gas buffer: {target_total_s} S (deposit {fee_s} S + buffer {gas_buf} S)")
    print(f"  Current balance       : {bal_s:.8f} S")
    print(f"  Estimated shortfall   : {shortfall_s:.8f} S")

    print("\n=== 2. ContractsRegistrar & FeeM_Core Read-Only Checks ===")
    for name, c_addr in [
        ("ContractsRegistrar", cont_reg),
        ("FeeM_Core", feem_core),
        ("Contract_B", Web3.to_checksum_address(CONTRACT_B)),
        ("Contract_C", Web3.to_checksum_address(CONTRACT_C)),
    ]:
        code_len = len(bytes(w3.eth.get_code(c_addr)))
        print(f"  {name:<20} {c_addr} (code_bytes={code_len})")

    print("\n  Probing ContractsRegistrar for Contract_B & Contract_C:")
    for target_name, raw_t in [("Contract_B", CONTRACT_B), ("Contract_C", CONTRACT_C)]:
        t_chk = Web3.to_checksum_address(raw_t)
        print(f"    Target {target_name} ({t_chk}):")
        for p_label, p_sel in ADDR_PROBES:
            print(f"      {p_label:<26} -> {try_addr_call(w3, cont_reg, p_sel, t_chk)}")


if __name__ == "__main__":
    main()

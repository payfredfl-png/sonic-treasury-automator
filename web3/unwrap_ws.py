import argparse
import getpass
import os
from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CHAIN_ID = 146
WS_ADDR = Web3.to_checksum_address("0x039e2fB66102314Ce7b64Ce5Ce3E5183bc94aD38")
SENDER = Web3.to_checksum_address("0x2F716F6e776Bb2AAaDB160A3791c484157428718")

WS_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "account", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "", "type": "uint256"}],
        "payable": False,
        "stateMutability": "view",
        "type": "function",
    },
    {
        "constant": False,
        "inputs": [{"name": "wad", "type": "uint256"}],
        "name": "withdraw",
        "outputs": [],
        "payable": False,
        "stateMutability": "nonpayable",
        "type": "function",
    },
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Unwrap wS into native S on Sonic Mainnet (dry-run by default).")
    parser.add_argument("--amount-s", type=float, default=2.0, help="Amount of wS to unwrap into native S (default: 2.0)")
    parser.add_argument("--send", action="store_true", help="Sign and broadcast the transaction (default is dry-run only)")
    parser.add_argument("--private-key", default=None, help="Sender private key (or set PRIVATE_KEY env var)")
    args = parser.parse_args()

    if args.amount_s <= 0:
        raise SystemExit("[-] --amount-s must be greater than 0")

    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise SystemExit("[-] Failed to connect to Sonic RPC")

    live_chain_id = w3.eth.chain_id
    if live_chain_id != CHAIN_ID:
        raise SystemExit(f"[-] Unexpected chain ID {live_chain_id}, expected {CHAIN_ID}")

    amount_wei = w3.to_wei(args.amount_s, "ether")
    ws = w3.eth.contract(address=WS_ADDR, abi=WS_ABI)

    ws_bal_wei = ws.functions.balanceOf(SENDER).call()
    native_bal_wei = w3.eth.get_balance(SENDER)
    nonce = w3.eth.get_transaction_count(SENDER)

    print(f"[*] Connected to Sonic Mainnet (Chain ID: {live_chain_id})")
    print(f"[*] Sender     : {SENDER} (nonce={nonce})")
    print(f"[*] wS Contract: {WS_ADDR}")
    print(f"[*] Current wS : {w3.from_wei(ws_bal_wei, 'ether')} S ({ws_bal_wei} wei)")
    print(f"[*] Current S  : {w3.from_wei(native_bal_wei, 'ether')} S ({native_bal_wei} wei)")
    print(f"[*] Unwrap Amt : {args.amount_s} S ({amount_wei} wei)\n")

    if ws_bal_wei < amount_wei:
        raise SystemExit(
            f"[-] Insufficient wS balance: have {w3.from_wei(ws_bal_wei, 'ether')} S, need {args.amount_s} S"
        )

    call_fn = ws.functions.withdraw(amount_wei)
    calldata = call_fn._encode_transaction_data()
    print(f"[*] Encoded withdraw({amount_wei}) calldata: {calldata}")

    # Simulate execution via eth_call before estimating gas
    call_fn.call({"from": SENDER})
    est_gas = call_fn.estimate_gas({"from": SENDER})
    gas_limit = int(est_gas * 1.2) + 5000

    latest_blk = w3.eth.get_block("latest")
    base_fee = latest_blk.get("baseFeePerGas")
    if base_fee is not None:
        max_priority = w3.to_wei(1.5, "gwei")
        max_fee = int(base_fee * 2) + max_priority
        tx_dict = {
            "chainId": CHAIN_ID,
            "from": SENDER,
            "to": WS_ADDR,
            "nonce": nonce,
            "data": calldata,
            "gas": gas_limit,
            "maxFeePerGas": max_fee,
            "maxPriorityFeePerGas": max_priority,
        }
        est_cost_wei = gas_limit * max_fee
        print(f"[*] Estimated gas: {est_gas} (using limit {gas_limit}) | maxFee={w3.from_wei(max_fee, 'gwei')} gwei")
    else:
        gas_price = w3.eth.gas_price
        tx_dict = {
            "chainId": CHAIN_ID,
            "from": SENDER,
            "to": WS_ADDR,
            "nonce": nonce,
            "data": calldata,
            "gas": gas_limit,
            "gasPrice": gas_price,
        }
        est_cost_wei = gas_limit * gas_price
        print(f"[*] Estimated gas: {est_gas} (using limit {gas_limit}) | gasPrice={w3.from_wei(gas_price, 'gwei')} gwei")

    print(f"[*] Worst-case gas fee cap: {w3.from_wei(est_cost_wei, 'ether')} S")

    if not args.send:
        print("\n[DRY-RUN] No transaction signed or broadcast. Pass --send to execute on-chain.")
        return

    if native_bal_wei < est_cost_wei:
        raise SystemExit(
            f"[-] Native S balance ({w3.from_wei(native_bal_wei, 'ether')} S) may be too low for worst-case gas fee cap ({w3.from_wei(est_cost_wei, 'ether')} S)."
        )

    pk = args.private_key or os.environ.get("PRIVATE_KEY")
    if not pk:
        pk = getpass.getpass("Enter private key for 0x2F716F6e776Bb2AAaDB160A3791c484157428718: ").strip()
    if not pk.startswith("0x"):
        pk = "0x" + pk

    acct = w3.eth.account.from_key(pk)
    if acct.address.lower() != SENDER.lower():
        raise SystemExit(f"[-] Key address {acct.address} does not match expected sender {SENDER}")

    signed = w3.eth.account.sign_transaction(tx_dict, private_key=pk)
    raw_tx = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
    tx_hash = w3.eth.send_raw_transaction(raw_tx)
    tx_hex = tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
    print(f"\n[+] Broadcasted wS unwrap tx: {tx_hex}")

    rcpt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    status = rcpt.get("status")
    print(f"[+] Receipt status: {status} ({'SUCCESS' if status == 1 else 'FAILED'}) | block={rcpt.get('blockNumber')} | gasUsed={rcpt.get('gasUsed')}")

    new_ws_wei = ws.functions.balanceOf(SENDER).call()
    new_s_wei = w3.eth.get_balance(SENDER)
    print(f"[+] Post-unwrap wS: {w3.from_wei(new_ws_wei, 'ether')} S")
    print(f"[+] Post-unwrap S : {w3.from_wei(new_s_wei, 'ether')} S")


if __name__ == "__main__":
    main()

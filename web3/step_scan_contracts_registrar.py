import time
from philosophy import get_framework  # noqa: F401
from web3 import Web3

RPC_URL = "https://sonic.drpc.org"
CONTRACTS_REG = Web3.to_checksum_address("0xDC2B0D2Dd2b7759D97D50db4eabDC36973110830")
WINDOW_SIZE = 25
MAX_WINDOWS = 20
SLEEP_SEC = 0.25

w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 20}))
if not w3.is_connected():
    raise SystemExit("[-] Failed to connect to Sonic RPC")

latest = w3.eth.block_number
print(f"[*] Target: {CONTRACTS_REG} (Chain ID: {w3.eth.chain_id}, latest: {latest})")
print(f"[*] Stepping back {MAX_WINDOWS} windows of {WINDOW_SIZE + 1} blocks each...\n")

total_logs = 0
for w_idx in range(MAX_WINDOWS):
    to_blk = latest - (w_idx * (WINDOW_SIZE + 1))
    from_blk = max(0, to_blk - WINDOW_SIZE)
    if to_blk < 0:
        break

    try:
        logs = w3.eth.get_logs({
            "address": CONTRACTS_REG,
            "fromBlock": from_blk,
            "toBlock": to_blk,
        })
        if logs:
            total_logs += len(logs)
            print(f"[+] Window {from_blk}..{to_blk}: {len(logs)} log(s)")
            for lg in logs:
                topics = [t.hex() if hasattr(t, "hex") else str(t) for t in lg.get("topics", [])]
                data_hex = lg["data"].hex() if hasattr(lg.get("data"), "hex") else str(lg.get("data", "0x"))
                tx_hash = lg["transactionHash"].hex() if hasattr(lg.get("transactionHash"), "hex") else str(lg.get("transactionHash", ""))
                print(f"    - Block {lg['blockNumber']} | Tx {tx_hash} | topics={len(topics)} | data_len={len(data_hex)}")
    except Exception as exc:
        print(f"[-] Window {from_blk}..{to_blk} error: {exc}")

    time.sleep(SLEEP_SEC)

print(f"\n[*] Scan complete. Total logs found: {total_logs}")

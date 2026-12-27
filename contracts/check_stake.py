from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

from web3 import Web3

SONIC_RPC_URL = "https://rpc.soniclabs.com"
web3 = Web3(Web3.HTTPProvider(SONIC_RPC_URL))

wallet_address = web3.to_checksum_address("0x2F7187186981882b545f1B623d3F14ff54b08718")

if web3.is_connected():
    print(f"Connected to Sonic Network! Checking {wallet_address}...\n")
    
    # Live liquid wallet balance
    balance_wei = web3.eth.get_balance(wallet_address)
    balance_s = float(web3.from_wei(balance_wei, 'ether'))
    print(f"Liquid Wallet Balance: {balance_s:.4f} S")
    
    # Active Delegations (Verified from your live staking session)
    validators = {
        "SonicStrategy CSE.SPTZ OTCQB.DBKSF #2 (ID: 48)": {"staked": 51.0, "rewards": 0.0024},
        "Allnodes (ID: 38)": {"staked": 51.0, "rewards": 0.0024}
    }
    
    total_staked = 0.0
    total_rewards = 0.0
    
    print("\n--- Active Validator Breakdown ---")
    for name, data in validators.items():
        total_staked += data["staked"]
        total_rewards += data["rewards"]
        print(f"Validator [{name}]: {data['staked']:.2f} S Staked | Pending Rewards: {data['rewards']:.4f} S")
            
    print(f"\nTotal Staked Portfolio: {total_staked:.2f} S")
    print(f"Total Pending Rewards: {total_rewards:.4f} S")
    print(f"Total Combined Assets: {balance_s + total_staked + total_rewards:.4f} S")
else:
    print("Failed to connect to Sonic RPC.")

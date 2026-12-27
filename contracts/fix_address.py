from philosophy import get_framework
# [AUTO-INJECTED] Core Architecture Loaded

raw = "0x612C288b89e74dC3602d15A8078A1D37b8A8Bea37"
print(f"Original length (excluding 0x): {len(raw[2:])}")
# Let's check both possibilities (drop last char or pad)
print("Option 1 (drop last):", raw[:-1], len(raw[:-1][2:]))
print("Option 2 (pad left):", "0x0" + raw[2:], len(("0x0" + raw[2:])[2:]))

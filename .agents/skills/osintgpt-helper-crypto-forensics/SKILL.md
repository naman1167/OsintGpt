---
name: osintgpt-helper-crypto-forensics
description: >-
  Cryptocurrency address validation, multi-chain blockchain analytics (BTC, ETH, Solana, Tron),
  tainted wallet checks, transaction clustering, and Indian UPI payment handle resolution for OsintGpt.
  Triggers on: 'crypto osint', 'bitcoin lookup', 'wallet address', 'ethereum osint', 'solana wallet',
  'upi lookup', 'follow the crypto', 'crypto forensics', or when analyzing financial selectors in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-crypto-forensics

Financial selectors (crypto wallet addresses and instant payment identifiers like Indian UPI VPAs) provide high-value links between pseudonymous online activity and physical financial off-ramps.

---

## 1. Multi-Chain Address Identification Matrix

Before querying a blockchain explorer, identify the network using cryptographic format signatures:

| Blockchain | Address Format / Prefix | Example |
| :--- | :--- | :--- |
| **Bitcoin (Legacy)** | Starts with `1`, length 26-35 base58 | `1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa` |
| **Bitcoin (P2SH)** | Starts with `3`, length 26-35 base58 | `3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy` |
| **Bitcoin (Bech32)**| Starts with `bc1q` or `bc1p`, length 42-62 | `bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq` |
| **Ethereum / EVM** | Starts with `0x`, 40 hex chars (42 total) | `0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045` |
| **Solana** | Base58 string, 32-44 characters | `9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM` |
| **Tron (TRC-20)** | Starts with `T`, length 34 base58 | `TLyqzVGLV1srkB7dToTAEqgDSfPtXRJZYH` |

---

## 2. Public Block Explorer API Integrations

Query public blockchain indexes to establish:
1. **Activity Timeline**: Timestamp of first transaction and most recent transaction.
2. **Total Volume**: Cumulative received and sent amounts.
3. **Current Balance**: Current unspent funds held in the address.
4. **Counterparty Addresses**: Clustering top sending and receiving wallets.

### Python Blockchain Scanner Blueprint:
```python
import httpx

async def inspect_ethereum_address(address: str, api_key: str = "demo") -> dict:
    url = f"https://api.etherscan.io/api?module=account&action=balance&address={address}&tag=latest&apikey={api_key}"
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, timeout=10.0)
        data = resp.json()
        wei_balance = int(data.get("result", 0))
        eth_balance = wei_balance / 10**18
        return {
            "chain": "Ethereum",
            "address": address,
            "balance_eth": eth_balance,
            "explorer_url": f"https://etherscan.io/address/{address}"
        }
```

---

## 3. Indian UPI VPA Identification & Fraud Checks

Unified Payments Interface (UPI) handles map to mobile numbers, names, or corporate brand handles:
- **Format**: `username@bankhandle`
- **Bank Handles**: `@okhdfcbank`, `@okaxis`, `@paytm`, `@ybl`, `@axl`, `@ibl`, `@apl`.
- **UPI QR Code Forensics**:
  - UPI QR codes encode a standard payment URI:
    `upi://pay?pa=recipient@upi&pn=Recipient%20Name&mc=0000&tid=...`
  - Parsing the URI reveals the legal registered payee name (`pn`) without authorizing a payment.

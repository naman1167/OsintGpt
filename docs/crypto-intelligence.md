# Cryptocurrency & Public Blockchain Ledger Intelligence

## 1. Scope & Defensive Objectives

FraudTrace provides client-side syntactic address verification and passive, read-only public blockchain exploration for financial fraud and scam investigations.

### Core Capabilities:
- **Bitcoin Address Validation**: Base58Check (P2PKH `1...`, P2SH `3...`, Testnet `m/n...`, `2...`) and Bech32/Bech32m (SegWit `bc1q...`, Taproot `bc1p...`, Testnet `tb1...`).
- **Ethereum / EVM Address Validation**: 42-character `0x`-prefixed 40-hex addresses with EIP-55 mixed-case checksum validation.
- **Transaction Hash Verification**: Bitcoin (64 hex characters) and EVM (`0x` + 64 hex characters).
- **Read-Only Public Ledger Queries**: Blockstream Esplora API (`/address/{addr}` and `/tx/{txid}`) for confirmed balances and transaction timestamps.

---

## 2. Integrated Adapters & Review Status

| Adapter Name | Mode | Quota / Auth | Risk | Status |
|---|---|---|---|---|
| `bitcoin_format` | 100% Local Validation | Free / Offline Standard | Low | Verified Active |
| `ethereum_format` | 100% Local Validation | Free / Offline Standard | Low | Verified Active |
| `blockstream_esplora` | Read-Only Public API | Free (Esplora API) | Medium (Confirm Req) | Optional (Disabled) |
| `crypto_abuse_reports` | Reference Index | Free Reference | Medium (Confirm Req) | Verified Active |

---

## 3. Disclaimers & Posture

> *"Blockchain data is public ledger metadata. It does not prove who controls an address, who made a transaction, or whether an address owner committed fraud."*

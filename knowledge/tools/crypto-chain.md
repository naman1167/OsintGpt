---
id: tools/crypto-chain
tool_id: bitcoin_format,ethereum_format,blockstream_esplora
title: "Tool Runbook: Crypto Address and Blockchain Analysis"
category: tools
input_types: [crypto_address, transaction_hash]
risk_level: low
network_required: false
review_date: "2026-08-14"
version: "1.0"
---

# Crypto Address and Blockchain Analysis — Runbook

## Overview

Three-adapter stack for crypto fraud investigation. Local format tools run first; blockchain explorer second.

### Stack

1. **bitcoin_format** — Local, offline. BTC Base58Check and Bech32/Bech32m format validation.
2. **ethereum_format** — Local, offline. EVM 0x address and EIP-55 checksum + 32-byte tx hash validation.
3. **blockstream_esplora** — External. Blockstream public API. BTC/testnet blockchain query.

## When to Use

- Clue type is `crypto_address` or `transaction_hash`.
- User provides a wallet address or transaction hash as a fraud clue.

## What the Stack Produces

### bitcoin_format / ethereum_format
| Field          | Description                                     |
|----------------|-------------------------------------------------|
| address_type   | P2PKH / P2SH / Bech32 / EVM / checksum_valid   |
| is_valid       | Boolean format validity                         |
| script_type    | Bitcoin script type if applicable               |

### blockstream_esplora
| Field             | Description                                          |
|-------------------|------------------------------------------------------|
| confirmed         | Whether the transaction is confirmed                |
| block_height      | Block height of confirmation                        |
| fee_sat           | Transaction fee                                     |
| output_addresses  | Output addresses in the transaction                 |
| total_output_btc  | Total BTC moved                                     |
| tx_count          | Number of transactions for an address               |
| balance_btc       | Current balance of the address                     |

## Key Fraud Indicators to Note

- Address with many incoming + immediate outgoing transactions: Tumbling pattern.
- Very high transaction volume from a newly seen address: Exchange/scam hub.
- Transaction to a known exchange hot wallet: Possible off-ramp.
- Invalid address format: Likely typo or fake address in screenshot.
- EVM checksum failure: Address may have been manually tampered.

## Chaining Guidance

- Output addresses from blockchain → add as new `crypto_address` entities in correlation graph.
- If exchange hot wallet is identified → note as off-ramp; do not attempt further deanonymisation.

## Limitations

- Blockstream Esplora covers Bitcoin mainnet and testnet only (not ETH).
- Does not provide identity of address holders — blockchain data is pseudonymous.
- No heuristic clustering (CoinJoin detection, etc.) without additional paid services.
- Transaction history is public but does not prove criminal intent by itself.

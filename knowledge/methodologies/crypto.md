---
id: methodologies/crypto-investigation
title: "Investigation Methodology: Crypto Address / Transaction Hash"
category: methodologies
clue_type: crypto_address,transaction_hash
review_date: "2026-08-14"
version: "1.0"
---

# Crypto Address / Transaction Hash Investigation Methodology

## Objective

Validate address format, determine currency network, analyse public on-chain activity, and identify suspicious patterns (tumbling, high-velocity, exchange off-ramps).

## Phase 1 — Format Validation (Zero budget)

1. Run `bitcoin_format` → BTC address type, checksum validity.
2. Run `ethereum_format` → EVM address/hash, EIP-55 checksum.
3. If both fail → report "Address format did not match any supported crypto network."

## Phase 2 — On-Chain Analysis (Budget: 1 step)

4. If BTC confirmed → run `blockstream_esplora` → balance, tx count, output addresses.
5. For ETH/EVM → note that Esplora covers BTC only; log limitation.

## Phase 3 — Output Address Chaining (Budget: 1 step, if budget remains)

6. Extract output addresses from transaction → add as new `crypto_address` entities.
7. Note if any output address is a known exchange hot wallet (via public exchange address lists in knowledge).

## Phase 4 — Synthesis

8. Run `networkx_graph` to map address relationships.
9. Compile: address type, balance, tx count, output pattern, exchange off-ramp flags.

## Fraud Signal Checklist

- [ ] Address shows pattern: many small inputs → single large output (aggregation).
- [ ] Very high velocity (hundreds of transactions in short window).
- [ ] Address previously flagged in user-provided case context.
- [ ] Output goes directly to exchange hot wallet (off-ramp).
- [ ] EVM checksum failure (possible tampered address in screenshot).

## Report Guidance

State: "Crypto address `{masked_address}` has {N} on-chain transactions with a current balance of {X} BTC."
Do not claim address ownership. Do not deanonymise.
Confidence: **HIGH** for on-chain facts (Tier 1 source); **LOW** for behavioural inference.

## Known Exchange Hot Wallet Clusters (Reference Only)

Common patterns (not exhaustive; treat as LOW confidence indicator only):
- Binance: `1NDyJtNTjmwk5xPNhjgAMu4HDHigtobu1s` (historical reference)
- Coinbase: Multiple known address clusters
- Do not claim these as definitive without current-state verification.

# Private Material & Key Management Policy

## 1. Zero Private Key Storage & Processing

FraudTrace is strictly a **defensive, read-only investigation platform**.

### Prohibited Input Types:
- **Private Keys**: Bitcoin WIF private keys (`5...`, `K...`, `L...`, `9...`, `c...`), raw 64-hex private keys, and EVM private keys.
- **Mnemonic Seed Phrases**: BIP-39 12-, 15-, 18-, 21-, and 24-word recovery seed phrases.
- **Extended Private Keys**: `xprv`, `tprv`, `yprv`, `zprv` master keys.
- **Keystore / Wallet Backup Files**: JSON keystore files, `.dat` wallet files.

### Enforcement Mechanism:
When any private key or seed phrase pattern is detected in user input or API payloads:
1. The execution is aborted immediately with status `private_material_rejected`.
2. The raw value is replaced with `[REDACTED_PRIVATE_MATERIAL]` before passing to logs, databases, or evidence objects.
3. No signing, broadcasting, or transaction modification routines exist within the codebase.

# Security Policy — OpenTrace Local

OpenTrace Local is designed with strict defensive security boundaries to protect investigators, research subjects, and third-party infrastructure.

---

## 1. Core Security Guarantees

1. **Local-First Binding**:
   - Backend binds strictly to `127.0.0.1` by default.
   - Frontend binds strictly to `localhost`.
   - Docker Compose configuration disables public network exposure.
2. **Subprocess Isolation**:
   - Subprocesses are spawned exclusively via `asyncio.create_subprocess_exec` with `shell=False`.
   - Executable paths are strictly allowlisted against known local binaries (`exiftool`, `sherlock`, `maigret`).
   - Arguments are strictly validated and control characters / newlines are rejected.
   - All tool runs are capped at a strict 30-second timeout and 1MB stdout/stderr buffer.
3. **SSRF & Network Protection**:
   - Outbound network requests are filtered to prevent SSRF against loopback (`127.0.0.0/8`, `::1`), RFC1918 private ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local addresses (`169.254.0.0/16`), and cloud instance metadata services (`169.254.169.254`).
4. **Secret & Key Redaction**:
   - API keys and tokens are loaded strictly from environment variables and never stored in the database.
   - Keys are automatically masked in logs, UI outputs, exceptions, and exported evidence files.
5. **No Dangerous Tooling**:
   - OpenTrace Local strictly forbids credential stuffing, password cracking, private social-media scraping, CAPTCHA bypass, or active network exploitation.

---

## 2. Reporting Security Vulnerabilities

If you identify a security issue or policy bypass in OpenTrace Local, please report it responsibly by contacting the maintainers or opening an encrypted issue.

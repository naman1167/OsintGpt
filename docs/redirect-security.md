# Safe Redirect Chain Resolution Policy

## 1. Defensive Execution Rules

The FraudTrace **Safe URL Resolver** (`app/core/safe_url_resolver.py`) inspects shortened links, affiliate redirects, and tracking intermediaries commonly used in financial fraud and social engineering lures.

### Security Controls:
1. **Explicit User Confirmation**: Resolving external redirect chains requires explicit investigator sign-off (`user_confirmed=True`).
2. **Maximum 3 Hops**: Bounded recursion depth strictly stops after 3 redirect hops (`301`, `302`, `303`, `307`, `308`).
3. **SSRF & DNS-Rebinding Checks on Every Hop**: Before requesting any redirect destination, the destination URL's hostname is resolved and every IP address is evaluated against private network and cloud metadata blocks.
4. **Header-Only Inspection**: Uses HTTP `HEAD` or streamed requests that discard response bodies immediately without downloading arbitrary executables.
5. **No JavaScript Execution**: Prevents client-side script execution, zero-day browser exploits, or malicious cookie setting.
6. **Strict Timeout**: Enforces a 5.0-second timeout per hop.

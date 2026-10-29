import urllib.parse
from dataclasses import dataclass, field

import httpx

from app.core.url_validation import validate_and_normalize_url

MAX_REDIRECT_HOPS = 3
RESOLVER_TIMEOUT = 5.0


@dataclass
class RedirectHop:
    hop_index: int
    url: str
    status_code: int
    resolved_ip: str | None = None
    location_header: str | None = None
    server_header: str | None = None
    content_type: str | None = None


@dataclass
class ResolvedRedirectChain:
    initial_url: str
    final_url: str
    hop_count: int
    hops: list[RedirectHop] = field(default_factory=list)
    status: str = "success"
    is_safe: bool = True
    error_message: str | None = None


async def resolve_redirect_chain_safely(
    initial_url: str,
    user_confirmed: bool = False,
    max_hops: int = MAX_REDIRECT_HOPS,
    timeout_seconds: float = RESOLVER_TIMEOUT,
) -> ResolvedRedirectChain:
    """
    Safely follows and inspects HTTP redirect chains hop-by-hop without executing JS
    or downloading arbitrary body payloads. Validates every destination against SSRF
    and DNS rebinding guards before connecting.
    """
    if not user_confirmed:
        return ResolvedRedirectChain(
            initial_url=initial_url,
            final_url=initial_url,
            hop_count=0,
            status="confirmation_required",
            is_safe=False,
            error_message="User confirmation is required before resolving external URL redirect chains.",
        )

    current_url = initial_url
    hops: list[RedirectHop] = []

    for hop_idx in range(max_hops + 1):
        # 1. Validate URL and perform DNS rebinding pre-flight check
        val = validate_and_normalize_url(current_url, check_dns_rebinding=True)
        if not val.is_valid:
            return ResolvedRedirectChain(
                initial_url=initial_url,
                final_url=current_url,
                hop_count=len(hops),
                hops=hops,
                status="blocked",
                is_safe=False,
                error_message=f"Redirect hop #{hop_idx + 1} blocked: {val.error_reason}",
            )

        resolved_ip = val.resolved_ips[0] if val.resolved_ips else None

        # 2. Perform safe HEAD or limited GET request (no follow redirects in client)
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=False) as client:
                # Try HEAD first
                try:
                    resp = await client.head(
                        val.normalized_url,
                        headers={
                            "User-Agent": "FraudTrace-Security-Research/1.0 (Passive Safe Resolver)"
                        },
                    )
                except httpx.HTTPError:
                    # Fallback to streaming GET with early body cutoff
                    async with client.stream(
                        "GET",
                        val.normalized_url,
                        headers={
                            "User-Agent": "FraudTrace-Security-Research/1.0 (Passive Safe Resolver)"
                        },
                    ) as stream_resp:
                        resp = stream_resp

                status_code = resp.status_code
                location = resp.headers.get("Location") or resp.headers.get("location")
                server = resp.headers.get("Server") or resp.headers.get("server")
                content_type = resp.headers.get("Content-Type") or resp.headers.get("content-type")

                hop = RedirectHop(
                    hop_index=hop_idx,
                    url=val.normalized_url,
                    status_code=status_code,
                    resolved_ip=resolved_ip,
                    location_header=location,
                    server_header=server,
                    content_type=content_type,
                )
                hops.append(hop)

                # Check if it's a redirect status code
                if status_code in (301, 302, 303, 307, 308) and location:
                    if hop_idx >= max_hops:
                        return ResolvedRedirectChain(
                            initial_url=initial_url,
                            final_url=val.normalized_url,
                            hop_count=len(hops),
                            hops=hops,
                            status="redirect_limit_exceeded",
                            is_safe=False,
                            error_message=f"Redirect chain exceeded maximum limit of {max_hops} hops.",
                        )
                    # Resolve relative redirect locations
                    next_url = urllib.parse.urljoin(val.normalized_url, location)
                    current_url = next_url
                else:
                    # Final destination reached
                    return ResolvedRedirectChain(
                        initial_url=initial_url,
                        final_url=val.normalized_url,
                        hop_count=len(hops),
                        hops=hops,
                        status="success",
                        is_safe=True,
                    )

        except httpx.TimeoutException:
            return ResolvedRedirectChain(
                initial_url=initial_url,
                final_url=current_url,
                hop_count=len(hops),
                hops=hops,
                status="timeout",
                is_safe=False,
                error_message=f"Request timed out after {timeout_seconds}s at hop #{hop_idx + 1}.",
            )
        except Exception as e:
            return ResolvedRedirectChain(
                initial_url=initial_url,
                final_url=current_url,
                hop_count=len(hops),
                hops=hops,
                status="error",
                is_safe=False,
                error_message=f"Network error at hop #{hop_idx + 1}: {e!s}",
            )

    return ResolvedRedirectChain(
        initial_url=initial_url,
        final_url=current_url,
        hop_count=len(hops),
        hops=hops,
        status="success",
        is_safe=True,
    )

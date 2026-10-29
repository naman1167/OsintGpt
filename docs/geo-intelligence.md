# Geographic & Map Verification Architecture

## Overview
FraudTrace provides a defensive, privacy-preserving framework for geographic metadata verification and static map URL generation.

## Key Principles & Safety Boundaries
1. **Zero Person Tracking**: Tools only evaluate public place names and explicit coordinates. They never track individuals, monitor movement history, or attempt home-address identification.
2. **100% Local Validation**: Coordinate bounds checking and GeoJSON schema validation run entirely offline.
3. **Strict Rate Limiting**: Nominatim requests are throttled to ≤1 request per second in compliance with the OpenStreetMap Usage Policy.
4. **Mandatory Attribution**: All OpenStreetMap data outputs include the official © OpenStreetMap contributors attribution notice.
5. **No Bulk Geocoding**: Nominatim integration operates on a single-query-per-call basis. Bulk geocoding is blocked.

## Tools
- `map_links`: Local static map URL generator for OpenStreetMap, Google Maps, and Bing Maps.
- `nominatim`: Optional, confirmation-gated forward and reverse geocoding via the OpenStreetMap Nominatim API. Disabled by default (`ENABLE_NOMINATIM=false`).
- `geo_validation`: Local coordinate bounds checking, precision labelling, and GeoJSON schema validation.

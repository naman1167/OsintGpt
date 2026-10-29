---
id: tools/geo-tools
tool_id: nominatim,map_links
title: "Tool Runbook: Geographic and Map Tools"
category: tools
input_types: [geo_coordinates, address]
risk_level: low
network_required: true
review_date: "2026-08-14"
version: "1.0"
---

# Geographic and Map Tools — Runbook

## Overview

Two tools cover geographic verification. Both are low-risk and avoid tracking.

### nominatim
Reverse geocoding via OSM Nominatim. Converts GPS coordinates to human-readable address.
Network destination: nominatim.openstreetmap.org (public, no API key required).

### map_links
Generates static map links (OSM, Google Maps, Bing Maps) for human review.
100% local — no background network requests.

## When to Use

- EXIF metadata from `image_context` contains GPS coordinates.
- User provides a geographic coordinate as a clue.
- Need to confirm or disprove a claimed business location.

## What Nominatim Produces

| Field           | Description                                      |
|-----------------|--------------------------------------------------|
| display_name    | Full reverse-geocoded address                    |
| country         | Country name + ISO code                          |
| city            | City or town                                     |
| postcode        | Postal code if available                         |
| osm_type        | Type of OSM object (way, node, relation)         |

## Key Fraud Indicators to Note

- GPS coordinates in image resolve to a location inconsistent with claimed business address.
- Location is a residential area for a claimed commercial entity.
- Location is a known business address aggregator (mail forwarding centre).

## Privacy Constraint

Geographic tools must **only** be used for location clues provided directly by the investigator or derived from EXIF of an image submitted as a fraud clue.
**Never perform reverse geocoding on private individuals' estimated locations.**

## Chaining Guidance

- Reverse geocoded address → note in correlation graph as "Possible Location" node.
- Map links → return to user as investigation leads; never auto-navigate.

## Limitations

- Nominatim accuracy depends on OSM data completeness for the region.
- GPS in EXIF may reflect where image was taken, not where the entity operates.
- Do not make location ownership claims from GPS data alone.

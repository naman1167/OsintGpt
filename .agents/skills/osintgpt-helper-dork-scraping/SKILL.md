---
name: osintgpt-helper-dork-scraping
description: >-
  Advanced search engine dorking, anti-bot web scraping, paste site harvesting,
  and document metadata extraction for OsintGpt.
  Triggers on: 'google dork', 'dorking', 'web scraping', 'scrape website', 'dork crawler',
  'search operators', 'pastebin search', or when performing web intelligence queries in OsintGpt.
domain: osint
composable: true
---

# osintgpt-helper-dork-scraping

Search engine dorking turns public search indexes into specialized reconnaissance filters. When combined with automated web scraping, it extracts exposed credentials, unindexed directories, configuration leaks, and paste site drops without making intrusive requests to the target's infrastructure.

---

## 1. High-Impact Search Operators

| Operator | Function | High-Yield OSINT Example |
| :--- | :--- | :--- |
| `site:` | Restrict results to a domain or TLD | `site:github.com "target_username"` |
| `inurl:` | Filter URLs containing string | `inurl:resume "John Doe"` |
| `intitle:` | Filter page HTML `<title>` | `intitle:"index of" "backup"` |
| `filetype:` | Restrict file extension | `filetype:pdf "confidential" site:target.com` |
| `intext:` | Must appear in the body | `intext:"api_key" site:pastebin.com` |
| `-` | Negation operator (exclude terms) | `site:linkedin.com "John Doe" -site:linkedin.com/pulse` |

---

## 2. Strategic Dork Playbooks

### A. Discovering Hidden Social Accounts:
```text
"target_username" (site:twitter.com | site:instagram.com | site:github.com | site:medium.com | site:reddit.com | site:linkedin.com)
```

### B. Discovering Leaked Credentials & Pastes:
```text
"target@domain.com" (site:pastebin.com | site:ghostbin.com | site:rentry.co | site:justpaste.it)
```

### C. Discovering Corporate Infrastructure & Files:
```text
site:target-company.com (filetype:pdf | filetype:doc | filetype:docx | filetype:xls | filetype:xlsx | filetype:env | filetype:sql)
```

---

## 3. Anti-Bot Scraping & SERP Parsing

Search engines deploy CAPTCHAs and rate-limiters. When scraping search results or discovered pages in OsintGpt:
1. **Rotate User-Agents**: Never use default `python-requests` or `curl`. Use modern macOS/Windows Chrome user-agents.
2. **DuckDuckGo HTML Engine**: Use DuckDuckGo HTML (`html.duckduckgo.com/html`) for lightweight, API-free search extraction.
3. **Parse Clean Snippets**: Extract `<title>`, `<a href>`, and snippet `<p>`.

### Python Scraper Blueprint for DuckDuckGo:
```python
import httpx
from bs4 import BeautifulSoup

async def ddg_dork_search(query: str, max_results: int = 10) -> list:
    url = "https://html.duckduckgo.com/html/"
    data = {"q": query}
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://html.duckduckgo.com/"
    }
    
    results = []
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, data=data, headers=headers, timeout=10.0)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for result in soup.find_all("div", class_="result")[:max_results]:
                link_tag = result.find("a", class_="result__snippet")
                title_tag = result.find("a", class_="result__title")
                if title_tag:
                    results.append({
                        "title": title_tag.get_text(strip=True),
                        "url": title_tag.get("href"),
                        "snippet": link_tag.get_text(strip=True) if link_tag else ""
                    })
    return results
```

---

## 4. Deep Page Scraping Protocol

Once a candidate URL is returned:
1. Fetch full page content using streaming read.
2. Extract all regex patterns:
   - Email regex: `[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+`
   - Phone regex: `\+?[1-9]\d{1,14}`
   - Social links: `(twitter|github|instagram|linkedin)\.com\/([a-zA-Z0-9_.-]+)`
3. Emit new candidate selectors into the OsintGpt recursive discovery pipeline.

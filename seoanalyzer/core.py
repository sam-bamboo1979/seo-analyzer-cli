"""Core SEO analysis engine."""

import json
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

import httpx
from selectolax.parser import HTMLParser


@dataclass
class SEOIssue:
    """Represents a single SEO issue found during analysis."""

    category: str
    severity: str  # "error", "warning", "info"
    message: str


@dataclass
class SEOResult:
    """Structured results from SEO analysis of a single URL."""

    url: str
    status_code: int = 0
    load_time_ms: float = 0.0
    is_https: bool = False

    title: str = ""
    title_length: int = 0
    meta_description: str = ""
    meta_description_length: int = 0
    meta_keywords: str = ""
    canonical_url: str = ""
    robots_meta: str = ""

    h1_count: int = 0
    h1_texts: list[str] = field(default_factory=list)
    h2_count: int = 0
    h2_texts: list[str] = field(default_factory=list)
    h3_count: int = 0
    h4_count: int = 0
    h5_count: int = 0
    h6_count: int = 0

    total_images: int = 0
    images_with_alt: int = 0
    images_missing_alt: int = 0

    internal_links: int = 0
    external_links: int = 0
    total_links: int = 0

    og_title: str = ""
    og_description: str = ""
    og_image: str = ""
    og_type: str = ""
    og_url: str = ""

    has_structured_data: bool = False
    structured_data_types: list[str] = field(default_factory=list)

    score: int = 0
    issues: list[SEOIssue] = field(default_factory=list)
    error: Optional[str] = None


def _get_domain(url: str) -> str:
    parsed = urlparse(url)
    return parsed.netloc.lower()


def _extract_text(node) -> str:
    if node is None:
        return ""
    return node.text(strip=True)


def _get_meta_content(tree: HTMLParser, attr_name: str, attr_value: str) -> str:
    node = tree.css_first(f'meta[{attr_name}="{attr_value}"]')
    if node:
        return node.attributes.get("content", "").strip()
    return ""


def _count_headings(tree: HTMLParser, tag: str) -> tuple[int, list[str]]:
    nodes = tree.css(tag)
    texts = [_extract_text(n) for n in nodes if _extract_text(n)]
    return len(nodes), texts


def analyze_url(url: str, timeout: float = 30.0) -> SEOResult:
    """Analyze a single URL for SEO metrics."""
    result = SEOResult(url=url)

    # Ensure URL has a scheme
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
        result.url = url

    result.is_https = url.startswith("https://")
    domain = _get_domain(url)

    try:
        start = time.monotonic()
        response = httpx.get(
            url,
            timeout=timeout,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; SEOAnalyzer/1.0; +https://github.com/seo-analyzer)"
            },
        )
        elapsed = (time.monotonic() - start) * 1000
        result.status_code = response.status_code
        result.load_time_ms = round(elapsed, 2)

        html = response.text
        tree = HTMLParser(html)

        # Title
        title_node = tree.css_first("title")
        result.title = _extract_text(title_node)
        result.title_length = len(result.title)

        # Meta tags
        result.meta_description = _get_meta_content(tree, "name", "description")
        result.meta_description_length = len(result.meta_description)
        result.meta_keywords = _get_meta_content(tree, "name", "keywords")
        result.robots_meta = _get_meta_content(tree, "name", "robots")

        # Canonical
        canonical = tree.css_first('link[rel="canonical"]')
        if canonical:
            result.canonical_url = canonical.attributes.get("href", "")

        # Headings
        result.h1_count, result.h1_texts = _count_headings(tree, "h1")
        result.h2_count, result.h2_texts = _count_headings(tree, "h2")
        result.h3_count, h3_texts = _count_headings(tree, "h3")
        result.h4_count, _ = _count_headings(tree, "h4")
        result.h5_count, _ = _count_headings(tree, "h5")
        result.h6_count, _ = _count_headings(tree, "h6")

        # Images
        images = tree.css("img")
        result.total_images = len(images)
        for img in images:
            alt = img.attributes.get("alt", None)
            if alt is not None and alt.strip():
                result.images_with_alt += 1
            else:
                result.images_missing_alt += 1

        # Links
        links = tree.css("a[href]")
        for link in links:
            href = link.attributes.get("href", "")
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            result.total_links += 1
            link_domain = _get_domain(href)
            if not link_domain or link_domain == domain:
                result.internal_links += 1
            else:
                result.external_links += 1

        # Open Graph
        result.og_title = _get_meta_content(tree, "property", "og:title")
        result.og_description = _get_meta_content(tree, "property", "og:description")
        result.og_image = _get_meta_content(tree, "property", "og:image")
        result.og_type = _get_meta_content(tree, "property", "og:type")
        result.og_url = _get_meta_content(tree, "property", "og:url")

        # Structured data (JSON-LD)
        script_ld_nodes = tree.css('script[type="application/ld+json"]')
        for node in script_ld_nodes:
            try:
                data = json.loads(node.text())
                result.has_structured_data = True
                if isinstance(data, dict):
                    t = data.get("@type", "")
                    if t:
                        result.structured_data_types.append(str(t))
                elif isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            t = item.get("@type", "")
                            if t:
                                result.structured_data_types.append(str(t))
            except (json.JSONDecodeError, TypeError):
                pass

        # Score and issues
        result.score, result.issues = _calculate_score(result)

    except httpx.ConnectError as exc:
        result.error = f"Connection error: {exc}"
    except httpx.TimeoutException as exc:
        result.error = f"Timeout: {exc}"
    except httpx.TooManyRedirects as exc:
        result.error = f"Too many redirects: {exc}"
    except Exception as exc:
        result.error = f"Unexpected error: {exc}"

    return result


def _calculate_score(result: SEOResult) -> tuple[int, list[SEOIssue]]:
    """Calculate an SEO score from 0-100 and collect issues."""
    score = 100
    issues: list[SEOIssue] = []

    # HTTPS (10 pts)
    if not result.is_https:
        score -= 10
        issues.append(SEOIssue("Security", "error", "Site does not use HTTPS"))

    # HTTP status (15 pts)
    if result.status_code != 200:
        score -= 15
        issues.append(
            SEOIssue("Status", "error", f"HTTP status code is {result.status_code}, expected 200")
        )

    # Title (10 pts)
    if not result.title:
        score -= 10
        issues.append(SEOIssue("Title", "error", "Missing page title"))
    elif result.title_length < 30:
        score -= 5
        issues.append(
            SEOIssue(
                "Title",
                "warning",
                f"Title too short ({result.title_length} chars, recommended 30-60)",
            )
        )
    elif result.title_length > 60:
        score -= 5
        issues.append(
            SEOIssue(
                "Title",
                "warning",
                f"Title too long ({result.title_length} chars, recommended 30-60)",
            )
        )

    # Meta description (10 pts)
    if not result.meta_description:
        score -= 10
        issues.append(SEOIssue("Meta", "error", "Missing meta description"))
    elif result.meta_description_length < 120:
        score -= 5
        issues.append(
            SEOIssue(
                "Meta",
                "warning",
                f"Meta description too short ({result.meta_description_length} chars, recommended 120-160)",
            )
        )
    elif result.meta_description_length > 160:
        score -= 5
        issues.append(
            SEOIssue(
                "Meta",
                "warning",
                f"Meta description too long ({result.meta_description_length} chars, recommended 120-160)",
            )
        )

    # H1 (10 pts)
    if result.h1_count == 0:
        score -= 10
        issues.append(SEOIssue("Headings", "error", "Missing H1 heading"))
    elif result.h1_count > 1:
        score -= 5
        issues.append(
            SEOIssue(
                "Headings",
                "warning",
                f"Multiple H1 headings found ({result.h1_count}), recommended to have exactly 1",
            )
        )

    # Images missing alt (10 pts)
    if result.images_missing_alt > 0:
        penalty = min(10, result.images_missing_alt * 2)
        score -= penalty
        issues.append(
            SEOIssue(
                "Images",
                "warning",
                f"{result.images_missing_alt} of {result.total_images} images missing alt text",
            )
        )

    # Canonical (5 pts)
    if not result.canonical_url:
        score -= 5
        issues.append(SEOIssue("Canonical", "info", "No canonical URL specified"))

    # Open Graph (5 pts)
    og_missing = []
    if not result.og_title:
        og_missing.append("og:title")
    if not result.og_description:
        og_missing.append("og:description")
    if not result.og_image:
        og_missing.append("og:image")
    if og_missing:
        score -= 5
        issues.append(
            SEOIssue(
                "Social",
                "info",
                f"Missing Open Graph tags: {', '.join(og_missing)}",
            )
        )

    # Structured data (5 pts)
    if not result.has_structured_data:
        score -= 5
        issues.append(SEOIssue("Structured Data", "info", "No JSON-LD structured data found"))

    # Internal links (5 pts)
    if result.internal_links == 0:
        score -= 5
        issues.append(SEOIssue("Links", "warning", "No internal links found"))

    # Load time (10 pts)
    if result.load_time_ms > 5000:
        score -= 10
        issues.append(
            SEOIssue(
                "Performance",
                "error",
                f"Page load time is very slow ({result.load_time_ms:.0f}ms)",
            )
        )
    elif result.load_time_ms > 3000:
        score -= 5
        issues.append(
            SEOIssue(
                "Performance",
                "warning",
                f"Page load time is slow ({result.load_time_ms:.0f}ms)",
            )
        )

    # H2 headings bonus (5 pts)
    if result.h2_count == 0:
        score -= 5
        issues.append(SEOIssue("Headings", "info", "No H2 headings found"))

    score = max(0, min(100, score))
    return score, issues

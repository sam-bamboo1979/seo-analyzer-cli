"""CLI interface for SEO Analyzer."""

import argparse
import csv
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from seoanalyzer.core import SEOResult, analyze_url
from seoanalyzer import __version__


console = Console()


def _score_color(score: int) -> str:
    if score >= 80:
        return "green"
    elif score >= 50:
        return "yellow"
    return "red"


def _format_table(results: list[SEOResult]) -> None:
    """Display results as a rich table."""
    table = Table(title="SEO Analysis Results", show_lines=True)
    table.add_column("URL", style="cyan", max_width=40, overflow="fold")
    table.add_column("Status", justify="center")
    table.add_column("Score", justify="center")
    table.add_column("Title", max_width=30, overflow="fold")
    table.add_column("H1", max_width=25, overflow="fold")
    table.add_column("Desc Len", justify="center")
    table.add_column("Images", justify="center")
    table.add_column("Links (I/E)", justify="center")
    table.add_column("Load (ms)", justify="center")

    for r in results:
        if r.error:
            table.add_row(
                r.url,
                "[red]ERR[/]",
                "-",
                "-",
                "-",
                "-",
                "-",
                "-",
                "-",
            )
            continue

        table.add_row(
            r.url,
            f"{'[green]' if r.status_code == 200 else '[red]'}{r.status_code}[/]",
            f"[{_score_color(r.score)}]{r.score}[/]",
            (r.title[:28] + "…") if len(r.title) > 30 else r.title,
            (r.h1_texts[0][:23] + "…") if r.h1_texts and len(r.h1_texts[0]) > 25 else (r.h1_texts[0] if r.h1_texts else "[dim]none[/]"),
            str(r.meta_description_length),
            f"{r.images_with_alt}/{r.total_images}",
            f"{r.internal_links}/{r.external_links}",
            f"{r.load_time_ms:.0f}",
        )

    console.print(table)


def _format_csv(results: list[SEOResult]) -> None:
    """Print results as CSV to stdout."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "url",
            "status_code",
            "score",
            "title",
            "title_length",
            "meta_description_length",
            "h1_count",
            "total_images",
            "images_missing_alt",
            "internal_links",
            "external_links",
            "load_time_ms",
            "is_https",
            "has_structured_data",
            "canonical_url",
            "error",
        ]
    )
    for r in results:
        writer.writerow(
            [
                r.url,
                r.status_code,
                r.score,
                r.title,
                r.title_length,
                r.meta_description_length,
                r.h1_count,
                r.total_images,
                r.images_missing_alt,
                r.internal_links,
                r.external_links,
                r.load_time_ms,
                r.is_https,
                r.has_structured_data,
                r.canonical_url,
                r.error or "",
            ]
        )
    console.print(output.getvalue(), end="")


def _format_json(results: list[SEOResult]) -> None:
    """Print results as JSON to stdout."""
    data = []
    for r in results:
        entry = {
            "url": r.url,
            "status_code": r.status_code,
            "score": r.score,
            "error": r.error,
            "title": r.title,
            "title_length": r.title_length,
            "meta_description": r.meta_description,
            "meta_description_length": r.meta_description_length,
            "meta_keywords": r.meta_keywords,
            "h1_count": r.h1_count,
            "h1_texts": r.h1_texts,
            "h2_count": r.h2_count,
            "total_images": r.total_images,
            "images_with_alt": r.images_with_alt,
            "images_missing_alt": r.images_missing_alt,
            "internal_links": r.internal_links,
            "external_links": r.external_links,
            "load_time_ms": r.load_time_ms,
            "is_https": r.is_https,
            "canonical_url": r.canonical_url,
            "robots_meta": r.robots_meta,
            "og_title": r.og_title,
            "og_description": r.og_description,
            "og_image": r.og_image,
            "has_structured_data": r.has_structured_data,
            "structured_data_types": r.structured_data_types,
            "issues": [{"category": i.category, "severity": i.severity, "message": i.message} for i in r.issues],
        }
        data.append(entry)
    console.print_json(json.dumps(data, ensure_ascii=False))


def _print_details(result: SEOResult) -> None:
    """Print detailed analysis for a single URL."""
    if result.error:
        console.print(f"\n[red bold]Error:[/] {result.error}\n")
        return

    console.print(f"\n[bold]SEO Analysis: {result.url}[/]\n")
    console.print(f"  Status:       {result.status_code}")
    console.print(f"  Score:        [{_score_color(result.score)}]{result.score}/100[/]")
    console.print(f"  HTTPS:        {'✅' if result.is_https else '❌'}")
    console.print(f"  Load Time:    {result.load_time_ms:.0f}ms\n")

    console.print("[bold]Content[/]")
    console.print(f"  Title:        {result.title}")
    console.print(f"  Title Length: {result.title_length} (optimal: 30-60)")
    console.print(f"  Description:  {result.meta_description[:80]}{'…' if len(result.meta_description) > 80 else ''}")
    console.print(f"  Desc Length:  {result.meta_description_length} (optimal: 120-160)")
    console.print(f"  Keywords:     {result.meta_keywords or '[dim]none[/]'}")
    console.print(f"  Canonical:    {result.canonical_url or '[dim]none[/]'}")
    console.print(f"  Robots:       {result.robots_meta or '[dim]none[/]'}\n")

    console.print("[bold]Headings[/]")
    console.print(f"  H1: {result.h1_count} — {', '.join(result.h1_texts) if result.h1_texts else 'none'}")
    console.print(f"  H2: {result.h2_count} — {', '.join(result.h2_texts[:3]) if result.h2_texts else 'none'}{'…' if result.h2_count > 3 else ''}")
    console.print(f"  H3: {result.h3_count}, H4: {result.h4_count}, H5: {result.h5_count}, H6: {result.h6_count}\n")

    console.print("[bold]Images & Links[/]")
    console.print(f"  Images:       {result.total_images} total, {result.images_with_alt} with alt, {result.images_missing_alt} missing alt")
    console.print(f"  Links:        {result.total_links} total ({result.internal_links} internal, {result.external_links} external)\n")

    console.print("[bold]Social & Structured Data[/]")
    console.print(f"  OG Title:     {result.og_title or '[dim]none[/]'}")
    console.print(f"  OG Desc:      {result.og_description or '[dim]none[/]'}")
    console.print(f"  OG Image:     {result.og_image or '[dim]none[/]'}")
    console.print(f"  JSON-LD:      {', '.join(result.structured_data_types) if result.has_structured_data else '[dim]none[/]'}\n")

    if result.issues:
        console.print("[bold]Issues[/]")
        for issue in result.issues:
            icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}.get(issue.severity, "•")
            style = {"error": "red", "warning": "yellow", "info": "dim"}.get(issue.severity, "")
            console.print(f"  {icon} [{style}]{issue.category}: {issue.message}[/]")
    console.print()


def _read_urls_from_file(filepath: str) -> list[str]:
    """Read URLs from a text file, one per line."""
    urls = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)
    return urls


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="seoanalyzer",
        description="SEO Analyzer — batch-check website SEO metrics",
    )
    parser.add_argument("url", nargs="?", help="URL to analyze")
    parser.add_argument("-f", "--file", help="File with URLs (one per line)")
    parser.add_argument(
        "--format",
        choices=["table", "csv", "json"],
        default="table",
        help="Output format (default: table)",
    )
    parser.add_argument("-o", "--output", help="Write results to file")
    parser.add_argument("-w", "--workers", type=int, default=4, help="Number of concurrent workers (default: 4)")
    parser.add_argument("--timeout", type=float, default=30.0, help="Request timeout in seconds (default: 30)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show detailed per-URL analysis")
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args(argv)

    urls: list[str] = []
    if args.url:
        urls.append(args.url)
    if args.file:
        urls.extend(_read_urls_from_file(args.file))

    if not urls:
        parser.print_help()
        return 1

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_urls: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            unique_urls.append(u)

    results: list[SEOResult] = []

    if len(unique_urls) == 1:
        console.print(f"[bold]Analyzing:[/] {unique_urls[0]}")
        result = analyze_url(unique_urls[0], timeout=args.timeout)
        results.append(result)
        if args.verbose or args.format == "table":
            _print_details(result)
    else:
        console.print(f"[bold]Analyzing {len(unique_urls)} URLs with {args.workers} workers…[/]")
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Analyzing…", total=len(unique_urls))
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures = {
                    pool.submit(analyze_url, u, args.timeout): u for u in unique_urls
                }
                for future in as_completed(futures):
                    url = futures[future]
                    try:
                        result = future.result()
                    except Exception as exc:
                        result = SEOResult(url=url, error=str(exc))
                    results.append(result)
                    progress.advance(task)

        # Sort results in the order URLs were provided
        url_order = {u: i for i, u in enumerate(unique_urls)}
        results.sort(key=lambda r: url_order.get(r.url, 9999))

    # Output
    if args.output:
        output_content = io.StringIO()
        if args.format == "csv":
            writer = csv.writer(output_content)
            writer.writerow(
                [
                    "url", "status_code", "score", "title", "title_length",
                    "meta_description_length", "h1_count", "total_images",
                    "images_missing_alt", "internal_links", "external_links",
                    "load_time_ms", "is_https", "has_structured_data",
                    "canonical_url", "error",
                ]
            )
            for r in results:
                writer.writerow(
                    [
                        r.url, r.status_code, r.score, r.title, r.title_length,
                        r.meta_description_length, r.h1_count, r.total_images,
                        r.images_missing_alt, r.internal_links, r.external_links,
                        r.load_time_ms, r.is_https, r.has_structured_data,
                        r.canonical_url, r.error or "",
                    ]
                )
        elif args.format == "json":
            data = []
            for r in results:
                entry = {
                    "url": r.url, "status_code": r.status_code, "score": r.score,
                    "error": r.error, "title": r.title, "title_length": r.title_length,
                    "meta_description": r.meta_description,
                    "meta_description_length": r.meta_description_length,
                    "h1_count": r.h1_count, "h1_texts": r.h1_texts,
                    "total_images": r.total_images, "images_with_alt": r.images_with_alt,
                    "images_missing_alt": r.images_missing_alt,
                    "internal_links": r.internal_links, "external_links": r.external_links,
                    "load_time_ms": r.load_time_ms, "is_https": r.is_https,
                    "canonical_url": r.canonical_url, "robots_meta": r.robots_meta,
                    "og_title": r.og_title, "og_description": r.og_description,
                    "og_image": r.og_image, "has_structured_data": r.has_structured_data,
                    "structured_data_types": r.structured_data_types,
                    "issues": [{"category": i.category, "severity": i.severity, "message": i.message} for i in r.issues],
                }
                data.append(entry)
            output_content.write(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            # table format saved as text
            output_content.write(f"SEO Analysis Results ({len(results)} URLs)\n")
            output_content.write("=" * 80 + "\n\n")
            for r in results:
                output_content.write(f"URL:      {r.url}\n")
                output_content.write(f"Status:   {r.status_code}\n")
                output_content.write(f"Score:    {r.score}/100\n")
                output_content.write(f"Title:    {r.title}\n")
                output_content.write(f"H1:       {', '.join(r.h1_texts) if r.h1_texts else 'none'}\n")
                output_content.write(f"Images:   {r.total_images} ({r.images_missing_alt} missing alt)\n")
                output_content.write(f"Links:    {r.internal_links}i / {r.external_links}e\n")
                output_content.write(f"Load:     {r.load_time_ms:.0f}ms\n")
                if r.error:
                    output_content.write(f"Error:    {r.error}\n")
                output_content.write("\n")

        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output_content.getvalue())
        console.print(f"\n[green]Results saved to {args.output}[/]")
    else:
        if len(unique_urls) > 1 or args.format != "table":
            if args.format == "csv":
                _format_csv(results)
            elif args.format == "json":
                _format_json(results)
            else:
                _format_table(results)

    # Summary
    valid = [r for r in results if not r.error]
    if valid:
        avg_score = sum(r.score for r in valid) / len(valid)
        console.print(
            f"\n[bold]Summary:[/] {len(valid)} analyzed, "
            f"{len(results) - len(valid)} errors, "
            f"avg score: [{_score_color(int(avg_score))}]{avg_score:.0f}[/]"
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())

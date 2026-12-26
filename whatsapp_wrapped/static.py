"""Convert interactive reports into standalone chart snapshots using WebKit."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


async def _snapshot(source: Path, preview: Path | None = None) -> str:
    from plotly.offline import get_plotlyjs

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise ImportError("Install the static extra and Playwright WebKit first.") from exc

    async with async_playwright() as playwright:
        browser = await playwright.webkit.launch()
        try:
            page = await browser.new_page(
                viewport={"width": 1400, "height": 800}, device_scale_factor=1
            )
            # Use the Plotly version that produced the figures, even without a CDN.
            await page.route(
                "https://cdn.plot.ly/plotly*.js",
                lambda route: route.fulfill(
                    body=get_plotlyjs(), content_type="application/javascript"
                ),
            )
            await page.goto(source.as_uri(), wait_until="domcontentloaded")
            await page.wait_for_function(
                """() => {
                    const plots = [...document.querySelectorAll('.plotly-graph-div')];
                    return window.Plotly && plots.length > 0 && plots.every(
                        p => p.data && p.layout && p.querySelector('svg.main-svg')
                    );
                }""",
                timeout=120000,
            )
            # Wait for every redraw before removing the bootstrap code. Otherwise
            # opening a static file could try to run Plotly again on the saved SVG.
            await page.evaluate("""async () => {
                const plots = [...document.querySelectorAll('.plotly-graph-div')];
                for (const plot of plots) await Plotly.relayout(plot, {});
                document.querySelectorAll('script').forEach(node => node.remove());
            }""")
            if preview is not None:
                await page.screenshot(path=str(preview), type="jpeg", quality=75, scale="css")
            return await page.content()
        finally:
            await browser.close()


def generate_static_html(
    html_path: str | Path,
    output_path: str | Path | None = None,
    quiet: bool = False,
    *,
    preview: Path | None = None,
) -> Path:
    """Render the charts in a report, including from a running notebook event loop."""
    source = Path(html_path).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"HTML file not found: {source}")
    target = (
        Path(output_path).resolve()
        if output_path is not None
        else source.with_name(f"{source.stem}_static.html")
    )
    if source == target:
        raise ValueError("Static output must be different from the interactive report.")
    if not quiet:
        print("[*] Converting to static HTML with Playwright...")
    work = _snapshot(source) if preview is None else _snapshot(source, preview)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        html = asyncio.run(work)
    else:
        # Keep Playwright off Colab's running event loop without patching it.
        with ThreadPoolExecutor(max_workers=1) as executor:
            html = executor.submit(asyncio.run, work).result()

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    if not quiet:
        print(f"[+] Static HTML report saved: {target}")
    return target


if __name__ == "__main__":
    # Run WebKit in an isolated interpreter for notebook jobs.
    import sys

    generate_static_html(sys.argv[1], sys.argv[2], quiet=True, preview=Path(sys.argv[3]))

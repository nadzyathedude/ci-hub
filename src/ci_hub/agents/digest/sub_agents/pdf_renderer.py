"""PDFRendererSubAgent — convert Markdown digest to PDF via weasyprint."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from ci_hub.agents.base import BaseSubAgent
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_CSS = """\
@page {
    size: A4;
    margin: 2cm;
}
body {
    font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
    font-size: 11pt;
    line-height: 1.5;
    color: #222;
}
h1 { font-size: 22pt; color: #1a1a2e; border-bottom: 2px solid #4C72B0; padding-bottom: 6px; }
h2 { font-size: 16pt; color: #16213e; margin-top: 24px; }
h3 { font-size: 13pt; color: #0f3460; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; }
th, td { border: 1px solid #ccc; padding: 6px 10px; text-align: left; font-size: 10pt; }
th { background-color: #4C72B0; color: #fff; }
tr:nth-child(even) { background-color: #f5f5f5; }
img { max-width: 100%; height: auto; margin: 12px 0; }
hr { border: none; border-top: 1px solid #ddd; margin: 20px 0; }
code { background-color: #f0f0f0; padding: 2px 4px; font-size: 10pt; border-radius: 3px; }
blockquote { border-left: 3px solid #4C72B0; margin: 12px 0; padding-left: 12px; color: #555; }
ul, ol { margin: 8px 0; padding-left: 24px; }
"""

_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><style>{css}</style></head>
<body>{body}</body>
</html>"""


class PDFRendererSubAgent(BaseSubAgent):
    """Render Markdown to PDF using weasyprint."""

    name: str = "pdf_renderer"
    parent_agent: str = "digest_agent"

    async def execute(self, input_data: Any) -> str:
        """Convert Markdown string to PDF and return the file path.

        ``input_data`` is a dict with keys:
        - ``markdown``: str — the full Markdown digest
        - ``output_dir``: str | None — directory for the PDF (uses tempdir if None)
        - ``filename``: str — PDF filename (default: ``digest.pdf``)
        """
        markdown_text: str = input_data["markdown"]
        output_dir: str | None = input_data.get("output_dir")
        filename: str = input_data.get("filename", "digest.pdf")

        # Convert Markdown to HTML (lazy imports for system dependency isolation).
        import markdown as md
        extensions = ["tables", "fenced_code", "toc", "nl2br"]
        html_body = md.markdown(markdown_text, extensions=extensions)
        full_html = _HTML_TEMPLATE.format(css=_CSS, body=html_body)

        # Determine output path.
        if output_dir:
            out_path = Path(output_dir) / filename
            out_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            tmp = tempfile.mkdtemp(prefix="ci_hub_digest_")
            out_path = Path(tmp) / filename

        # Render PDF (lazy import for system dependency isolation).
        from weasyprint import HTML
        pdf_path = str(out_path)
        HTML(string=full_html).write_pdf(pdf_path)
        log.info("pdf_rendered", path=pdf_path, size_kb=out_path.stat().st_size // 1024)

        return pdf_path

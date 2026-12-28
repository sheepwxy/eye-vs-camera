"""Build this article from Markdown and add it to a NexT static-site checkout.

Usage:
    python3 -I build_post.py /path/to/sheepwxy.github.io /path/to/layout.html

The layout is the header and footer of the post HTML, not a working copy that
already contains generated article content. The script uses the standard
library only. It neither runs Git nor deploys the checkout.

Run from a clean checkout when adding navigation entries for the first time.
With all four entries already present, only the post artifact is rebuilt.
"""
from argparse import ArgumentParser
from datetime import datetime
from html import escape
from pathlib import Path
import re
from urllib.parse import quote

TITLE = "人眼不是相机，车规相机也不是人眼"
NAME = "人眼不是相机车规相机也不是人眼.html"
LINK = "/" + NAME
DATE = datetime(2026, 12, 28, 22, 0)


def inline_markup(text: str) -> str:
    """Render the small inline Markdown subset used by this article."""
    placeholders = []

    def stash(match):
        placeholders.append(match.group(0))
        return f"\0{len(placeholders) - 1}\0"

    text = re.sub(r"https?://[^\s)]+", stash, text)
    result = escape(text, quote=False)
    result = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", result)
    result = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", result)
    result = re.sub(
        r"\[([^]]+)\]\(([^)]+)\)",
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        result,
    )
    return re.sub(r"\0(\d+)\0", lambda m: placeholders[int(m.group(1))], result)


def render_markdown(text: str) -> tuple[str, str]:
    """Render headings, paragraphs, blockquotes and lists, keeping the excerpt."""
    parts = []
    list_items = []
    section = 0

    def close_list():
        if list_items:
            items = "".join(f"<li>{inline_markup(item)}</li>" for item in list_items)
            parts.append(f"<ul>{items}</ul>")
            list_items.clear()

    for line in text.splitlines():
        line = line.strip()
        if not line or line == "---" or line.startswith("# "):
            close_list()
            continue
        if line.startswith("## "):
            close_list()
            section += 1
            parts.append(f'<h2 id="sec-{section}">{inline_markup(line[3:])}</h2>')
        elif line.startswith("> "):
            close_list()
            parts.append(f"<blockquote><p>{inline_markup(line[2:])}</p></blockquote>")
        elif line.startswith("- "):
            list_items.append(line[2:])
        else:
            close_list()
            parts.append(f"<p>{inline_markup(line)}</p>")
            if sum(part.startswith("<p>") for part in parts) == 2:
                parts.append('<a id="more"></a>')
    close_list()
    excerpt = "\n".join(parts[:2])
    return "\n".join(parts), excerpt


def archive_entry() -> str:
    return f'''<article class="post post-type-normal" itemscope itemtype="http://schema.org/Article">
    <header class="post-header">
      <h3 class="post-title">
        <a class="post-title-link" href="{LINK}" itemprop="url">
          <span itemprop="name">{escape(TITLE)}</span>
        </a>
      </h3>
      <div class="post-meta">
        <time class="post-time" itemprop="dateCreated" datetime="{DATE.isoformat()}+08:00" content="{DATE:%Y-%m-%d}">
          {DATE:%m-%d}
        </time>
      </div>
    </header>
  </article>
'''


def markdown_text(text: str) -> str:
    """Make complete plain-text search content without treating '<' as HTML."""
    text = re.sub(r"\A# .*?\n+", "", text, count=1)
    text = re.sub(r"\[([^]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+|^>\s?|^-\s+", "", text, flags=re.MULTILINE)
    text = text.replace("**", "").replace("*", "").replace("---", "")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def create_page(source: str, layout: Path) -> str:
    body, _ = render_markdown(source)
    page = layout.read_text(encoding="utf-8")
    article_at = page.index('\n  <article class="post post-type-normal"')
    header_end = page.index("</header>", article_at) + len("</header>")
    footer_at = page.index('<footer class="post-footer">', header_end)
    page = (
        page[:header_end]
        + f'\n<div class="post-body" itemprop="articleBody">\n{body}\n</div>\n'
        + page[footer_at:]
    )
    page = page.replace("http://sheepwxy.github.io", "https://sheepwxy.github.io")
    page = re.sub(r'(?<=site-state-item-count">)166(?=</span>)', "167", page)
    return page


def search_record(text: str) -> str:
    novel = markdown_text(text)
    assert "]]>" not in novel
    return f'''  <entry>
    <title><![CDATA[{TITLE}]]></title>
    <url>{quote(LINK)}</url>
    <content type="text"><![CDATA[{novel}]]></content>
    <tags><tag>自动驾驶</tag></tags>
  </entry>
'''


def refresh_search(blog: Path, text: str):
    path = blog / "search.xml"
    search = path.read_text(encoding="utf-8")
    pattern = r"  <entry>\n    <title><!\[CDATA\[" + re.escape(TITLE) + r"\]\]></title>[\s\S]*?</entry>\n"
    assert len(re.findall(pattern, search)) == 1, "Expected exactly one existing search entry"
    path.write_text(re.sub(pattern, lambda _: search_record(text), search, count=1), encoding="utf-8")


def add_navigation(blog: Path, excerpt: str, text: str):
    home_path = blog / "index.html"
    home = home_path.read_text(encoding="utf-8")
    start = home.index('  <article class="post post-type-normal"')
    end = home.index("</article>", start) + len("</article>")
    entry = home[start:end]
    for old in ("离危险远一点，离安全近一点", "离危险远一点离安全近一点.html"):
        assert old in entry, "The newest post is not the expected safety article"
    entry = entry.replace("离危险远一点离安全近一点.html", NAME)
    entry = entry.replace("离危险远一点，离安全近一点", TITLE)
    entry = entry.replace("http://sheepwxy.github.io", "https://sheepwxy.github.io")
    entry, count = re.subn(
        r'(<time title="创建于" itemprop="dateCreated datePublished" datetime=")'
        r'2026-12-07T23:00:00\+08:00("[^>]*>)\s*2026-12-07',
        rf"\g<1>{DATE.isoformat()}+08:00\g<2>\n                {DATE:%Y-%m-%d}",
        entry,
        count=1,
    )
    assert count == 1, "Could not update the homepage publication date"
    body_start = entry.index('<div class="post-body"')
    body_start = entry.index("\n", body_start) + 1
    noindex_at = entry.index("<!--noindex-->", body_start)
    entry = entry[:body_start] + f"\n{excerpt}\n          " + entry[noindex_at:]
    entry = re.sub(r"[^\S\n]+$", "", entry, flags=re.MULTILINE)
    home = home[:start] + entry + "\n" + home[start:]
    home = re.sub(r'(?<=site-state-item-count">)166(?=</span>)', "167", home)
    home_path.write_text(home, encoding="utf-8")

    for relative, needle in (
        (
            "archives/index.html",
            '<div class="collection-title">\n            <h2 class="archive-year" id="archive-year-2026">2026</h2>\n          </div>',
        ),
        ("tags/自动驾驶/index.html", '  <article class="post post-type-normal"'),
    ):
        path = blog / relative
        content = path.read_text(encoding="utf-8")
        assert needle in content, f"Missing insertion marker: {relative}"
        if relative.startswith("archives"):
            content = content.replace(needle, needle + "\n\n" + archive_entry(), 1)
            old_date = 'datetime="2026-12-07T23:00:00+08:00"\n              content="2026-12-07" >\n          08-13'
            new_date = old_date.replace("08-13", "12-07")
            assert content.count(old_date) == 1, "Could not repair the safety post archive date"
            content = content.replace(old_date, new_date, 1)
        else:
            content = content.replace(needle, archive_entry() + "\n" + needle, 1)
        content = re.sub(r"(?<=共计 )166(?= 篇日志)", "167", content)
        content = re.sub(r'(?<=site-state-item-count">)166(?=</span>)', "167", content)
        path.write_text(content, encoding="utf-8")

    search_path = blog / "search.xml"
    search = search_path.read_text(encoding="utf-8")
    assert search.count("<search>\n") == 1
    search_path.write_text(search.replace("<search>\n", "<search>\n" + search_record(text), 1), encoding="utf-8")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("blog", type=Path)
    parser.add_argument(
        "layout",
        type=Path,
        nargs="?",
        help="A post-shaped HTML layout without an existing article body",
    )
    args = parser.parse_args()
    source_dir = Path(__file__).resolve().parent
    blog = args.blog.resolve(strict=True)
    text = (source_dir / "article.md").read_text(encoding="utf-8")
    assert text.startswith(f"# {TITLE}\n")
    for required in (
        "**动态范围。**",
        "**时间确定性。**",
        "LOFIC（旁向溢出积分电容，lateral overflow integration capacitor）",
        "WCET（最坏情况执行时间）",
    ):
        assert text.count(required) == 1, f"Missing or duplicate content: {required}"
    assert text.count("Curcio") == 2, "The citation and its reference must both remain"
    for removed in (
        "10.1126/sciadv.aaw2594",
        "10.1121/1.1907526",
        "10.1177/1529100615623267",
        "MTF（modulation transfer function）",
        "ISP（image signal processor）",
        "\ufffd",
    ):
        assert removed not in text, f"Unexpected article text: {removed}"

    # A missing body in the layout is intentional; do not nest previous output.
    layout = args.layout or source_dir / "_layout.html"
    page = create_page(text, layout)
    (source_dir / NAME).write_text(page, encoding="utf-8")
    (blog / NAME).write_text(page, encoding="utf-8")

    nav_paths = [
        blog / "index.html",
        blog / "archives/index.html",
        blog / "tags/自动驾驶/index.html",
        blog / "search.xml",
    ]
    existing = [
        (quote(LINK) if path.suffix == ".xml" else LINK) in path.read_text(encoding="utf-8")
        for path in nav_paths
    ]
    assert all(existing) or not any(existing), "Navigation is only partly installed"
    if all(existing):
        refresh_search(blog, text)
        print("Rebuilt the article and refreshed search; navigation entries already exist.")
        return
    _, excerpt = render_markdown(text)
    add_navigation(blog, excerpt, text)
    for path in nav_paths:
        assert path.read_text(encoding="utf-8").count(TITLE) == 1, f"Duplicate title: {path}"
    print(f"Rendered {len(text)} source characters and installed navigation in {blog}")


if __name__ == "__main__":
    main()

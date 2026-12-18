"""Build the Baccarat article and update its links in the static site."""
from pathlib import Path
from html import escape
import re, json
ROOT = Path(__file__).resolve().parent
source = (ROOT / 'build_from_docx.py').read_text()
scope = {'__file__': str(ROOT / 'build_from_docx.py'), '__name__': 'baccarat_helpers'}
exec(source.split('\nfor (file,label,oldtitle')[0], scope)
exec('def make_faq(content):' + source.split('def make_faq(content):', 1)[1].split('# Add the dedicated article', 1)[0], scope)
title, description, content, specs = scope['parse_doc']('game-bai-baccarat.docx')
if not title or not description or not content:
    raise SystemExit('Baccarat document is missing article metadata or content')
content, faq = scope['make_faq'](content)
content = re.sub(
    r'<p>((?:Mẹo nhớ nhanh:|Góc nhìn khách quan:).*?)</p>',
    r'<blockquote class="doc-quote">\1</blockquote>', content, flags=re.S)
content = re.sub(r'</h1>', "</h1><p class='updated-at'><time datetime=\"2026-12-18\">Cập nhật lần cuối: 18/12/2026</time></p>", content, count=1)
slug = 'game-bai-baccarat'
url = 'https://topgamebai.it.com/' + slug
image = slug + '-ban-choi-punto-banco.jpg'
if not (ROOT/'assets'/image).exists():
    raise SystemExit('Missing featured image')
header, footer = scope['header'], scope['footer']
meta = f'''<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description, quote=True)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{url}">
<link rel="icon" href="assets/favicon-48x48.webp" type="image/webp">
<link rel="stylesheet" href="assets/style.css">
<meta property="og:locale" content="vi_VN"><meta property="og:type" content="article">
<meta property="og:title" content="{escape(title, quote=True)}">
<meta property="og:description" content="{escape(description, quote=True)}">
<meta property="og:url" content="{url}"><meta property="og:site_name" content="TopGameBai">
<meta property="og:image" content="https://topgamebai.it.com/assets/{image}">
<meta property="article:published_time" content="2026-12-18">
</head>'''
crumb = '<div class="crumb"><a href="/">TopGameBai</a><span>›</span><a href="/game-bai-doi-thuong">Game Bài Đổi Thưởng</a><span>›</span><span>Game Bài Baccarat</span></div>'
sidebar_cards = []
blog = (ROOT/'blog.html').read_text()
for card_html in re.findall(r'<div class="blog-card">.*?</div>', blog, flags=re.S):
    href = re.search(r'<a href="([^"]+)"', card_html)
    img_tag = re.search(r'<img\b[^>]*>', card_html)
    heading = re.search(r'<h3>(.*?)</h3>', card_html, flags=re.S)
    if href and img_tag and heading and href.group(1) != url:
        sidebar_cards.append(f'<a class="related-blog-card" href="{href.group(1)}">{img_tag.group(0)}<span>{heading.group(1)}</span></a>')
sidebar = '<aside class="related-blog"><h2>Bài viết Blog</h2>' + ''.join(sidebar_cards[:10]) + '</aside>'
page = f'<!doctype html>\n<html lang="vi">{meta}<body>{header}<main class="blog-article-layout">{crumb}<article>{content}</article>{sidebar}</main>{footer}<a class="telegram-float" href="https://t.me/vn123apps" aria-label="Liên hệ qua Telegram"><img src="assets/telegream.svg" alt="Telegram"></a>{faq}<script src="assets/site.js" defer></script></body></html>'
(ROOT/(slug+'.html')).write_text(page)
route = ROOT/slug
route.mkdir(exist_ok=True)
def relative(s):
    return s.replace('src="assets/', 'src="../assets/').replace('href="assets/', 'href="../assets/')
(route/'index.html').write_text(relative(page))
img = f'<img src="assets/{image}" alt="{escape(title, quote=True)}" title="{escape(title, quote=True)}" width="800" height="400" loading="lazy" decoding="async">'
card = f'<div class="blog-card"><a href="{url}">{img}<h3>{escape(title)}</h3></a><p>{escape(description)}</p><a class="blog-card-link" href="{url}">Đọc bài viết</a></div>'
for filename in ('blog.html', 'blog/index.html'):
    path = ROOT/filename
    s = path.read_text()
    c = relative(card) if filename.startswith('blog/') else card
    s = re.sub(r'<div class="blog-card">(?:(?!<div class="blog-card">).*?)</div>', lambda m: '' if slug in m.group() else m.group(), s, flags=re.S)
    s = re.sub(r'<a class="blog-sidebar-card"[^>]*>.*?</a>', lambda m: '' if slug in m.group() else m.group(), s, flags=re.S)
    s = s.replace('<div class="blog-featured-grid blog-pagination-grid">', '<div class="blog-featured-grid blog-pagination-grid">'+c, 1)
    path.write_text(s)

# Refresh every article sidebar and latest carousel from the Blog archive order.
archive = (ROOT/'blog.html').read_text()
entries = []
for block in re.findall(r'<div class="blog-card">.*?</div>', archive, flags=re.S):
    link = re.search(r'<a href="([^"]+)"', block)
    photo = re.search(r'<img\b[^>]*>', block)
    heading = re.search(r'<h3>(.*?)</h3>', block, flags=re.S)
    if link and photo and heading:
        entries.append((link.group(1), photo.group(0), heading.group(1)))
if entries:
    article_slugs = {'game-bai-baccarat', 'game-bai-truyen-thong', 'xac-suat-tai-xiu',
                     'xoc-dia-chan-le', 'tien-len-mien-bac', 'luat-bau-cua-ca-cop'}
    for path in ROOT.rglob('*.html'):
        s = path.read_text()
        page_slug = path.parent.name if path.name == 'index.html' else path.stem
        if page_slug in article_slugs and '<aside class="related-blog">' not in s and '<article>' in s:
            s = s.replace('<main>', '<main class="blog-article-layout">', 1)
            prefix = '../' * len(path.parent.relative_to(ROOT).parts)
            def adjust_photo(photo):
                return photo.replace('src="assets/', 'src="' + prefix + 'assets/')
            links = ''.join(f'<a class="related-blog-card" href="{href}">{adjust_photo(photo)}<span>{heading}</span></a>'
                            for href, photo, heading in entries[:10])
            s = s.replace('</article></main>', '</article><aside class="related-blog"><h2>Bài viết Blog</h2>'+links+'</aside></main>', 1)
        if 'class="related-blog"' not in s and 'class="page-blog-carousel-track"' not in s:
            continue
        prefix = '../' * len(path.parent.relative_to(ROOT).parts)
        def image_for(tag):
            return tag.replace('src="assets/', 'src="'+prefix+'assets/')
        def sidebar_for(match):
            links = ''.join(f'<a class="related-blog-card" href="{href}">{image_for(photo)}<span>{heading}</span></a>'
                            for href, photo, heading in entries[:10])
            return '<aside class="related-blog"><h2>Bài viết Blog</h2>'+links+'</aside>'
        s = re.sub(r'<aside class="related-blog">.*?</aside>', sidebar_for, s, flags=re.S)
        carousel_links = ''.join(f'<a class="page-blog-card" href="{href}">{image_for(photo)}<span>{heading}</span></a>'
                                 for href, photo, heading in entries[:10])
        s = re.sub(r'(<div class="page-blog-carousel-track">).*?(</div>)',
                   lambda m: m.group(1)+carousel_links+m.group(2), s, flags=re.S)
        path.write_text(s)
carousel = f'<a class="page-blog-card" href="{url}">{img}<span>{escape(title)}</span></a>'
for filename in ('index.html', 'home.html'):
    path = ROOT/filename
    s = path.read_text()
    s = re.sub(r'<a class="page-blog-card"[^>]*>.*?</a>', lambda m: '' if slug in m.group() else m.group(), s, flags=re.S)
    s = s.replace('<div class="page-blog-carousel-track">', '<div class="page-blog-carousel-track">'+carousel, 1)
    path.write_text(s)
for filename, marker, addition in (
    ('_redirects', '/game-bai-baccarat ', '/game-bai-baccarat /game-bai-baccarat/index.html 200!\n'),
    ('sitemap.xml', '<loc>'+url+'</loc>', '  <url>\n    <loc>'+url+'</loc>\n    <lastmod>2026-12-18</lastmod>\n  </url>\n')):
    path = ROOT/filename
    s = path.read_text()
    if marker not in s:
        path.write_text(s.replace('</urlset>', addition+'</urlset>') if filename.endswith('.xml') else s.rstrip()+'\n'+addition)
# Link the child article from its parent page as well.
related = f'<p class="related-article-link"><a href="{url}">{escape(title)}</a></p>'
for filename in ('game-bai-doi-thuong.html', 'game-bai.html', 'game-bai-doi-thuong/index.html'):
    path = ROOT/filename
    if not path.exists():
        continue
    s = path.read_text()
    s = re.sub(r'(?:<h2>Bài viết liên quan</h2>)?<p class="related-article-link">.*?</p>', lambda m: '' if slug in m.group() else m.group(), s, flags=re.S)
    s = s.replace('</article>', '<h2>Bài viết liên quan</h2>'+related+'</article>', 1)
    path.write_text(s)

"""Restore site components after DOCX rendering and create static blog pages."""
from pathlib import Path
import re, json, html
ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT/'templates/site_layout.json').read_text())

def restore():
    archive = (ROOT/'blog.html').read_text()
    cards = re.findall(r'<div class="blog-card">.*?</div>', archive, re.S)
    entries = []
    for card in cards[:10]:
        link = re.search(r'<a href="([^"]+)"', card)
        image = re.search(r'<img\b[^>]*>', card)
        title = re.search(r'<h3>(.*?)</h3>', card, re.S)
        if link and image and title:
            entries.append((link.group(1), image.group(), title.group(1)))
    for name, flags in CONFIG['pages'].items():
        path = ROOT/name
        if not path.exists(): continue
        s = path.read_text()
        prefix = '../' * len(path.parent.relative_to(ROOT).parts)
        def photo(tag): return tag.replace('src="assets/', 'src="'+prefix+'assets/').replace('src="../assets/', 'src="'+prefix+'assets/') if prefix else tag
        if 'sidebar' in flags and 'class="related-blog"' not in s and '<article>' in s:
            links = ''.join(f'<a class="related-blog-card" href="{u}">{photo(i)}<span>{t}</span></a>' for u,i,t in entries)
            s = s.replace('<main>', '<main class="blog-article-layout">', 1)
            s = re.sub(r'</article>\s*</main>', lambda m: '</article><aside class="related-blog"><h2>Bài viết Blog</h2>'+links+'</aside></main>', s, count=1)
        if 'carousel' in flags and 'class="page-blog-carousel"' not in s and '</main>' in s:
            links = ''.join(f'<a class="page-blog-card" href="{u}">{photo(i)}<span>{t}</span></a>' for u,i,t in entries)
            section = '<section class="page-blog-carousel" aria-label="Bài viết Blog mới nhất"><h2>Bài viết Blog mới nhất</h2><div class="page-blog-carousel-track">'+links+'</div><div class="page-blog-controls"><button type="button" data-move="prev" aria-label="Bài viết trước">‹</button><button type="button" data-move="next" aria-label="Bài viết tiếp">›</button></div></section>'
            s = s.replace('</main>', section+'</main>', 1)
        def quote(m):
            plain = html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()
            if any(plain.startswith(p.strip()) for p in CONFIG['quote_prefixes']):
                return '<blockquote class="doc-quote">'+m.group(1)+'</blockquote>'
            return m.group()
        s = re.sub(r'<p>(.*?)</p>', quote, s, flags=re.S)
        path.write_text(s)

def paginate():
    path = ROOT/'blog.html'
    s = path.read_text()
    grid = re.search(r'(<div class="blog-featured-grid blog-pagination-grid">)(.*?)(</div><nav class="blog-pagination"[^>]*>).*?(</nav>)', s, re.S)
    if not grid: return
    cards = re.findall(r'<div class="blog-card">.*?</div>', grid.group(2), re.S)
    total = max(1, (len(cards)+8)//9)

    def nav(page):
        return '<nav class="blog-pagination" aria-label="Phân trang bài viết">'+''.join(f'<a href="{ "/blog" if n == 1 else "/blog/page/"+str(n)+"/" }"'+(' aria-current="page"' if n==page else '')+f'>{n}</a>' for n in range(1,total+1))+'</nav>'
    for page in range(1,total+1):
        allcards = ''.join(cards if page == 1 else cards[(page-1)*9:page*9])
        out = s[:grid.start()]+grid.group(1)+allcards+'</div>'+(nav(page) if total > 1 else '<nav class="blog-pagination" aria-label="Phân trang bài viết"></nav>')+s[grid.end():]
        out = re.sub(r'<script src="(?:\.\./)*assets/blog\.js" defer></script>', '', out)
        out = out.replace('<body class="blog-first-page">', '<body>')
        if page == 1:
            if total > 1: out = out.replace('<body>', '<body class="blog-first-page">', 1)
            path.write_text(out)
            (ROOT/'blog/index.html').write_text(out.replace('src="assets/','src="/assets/').replace('href="assets/','href="/assets/'))
        else:
            out = re.sub(r'<link rel="canonical" href="[^"]+">', f'<link rel="canonical" href="https://topgamebai.it.com/blog/page/{page}/">',out)
            out = re.sub(r'(<meta property="og:url" content=")[^"]+', rf'\g<1>https://topgamebai.it.com/blog/page/{page}/', out)
            out = out.replace('href="index.html"', 'href="/"')
            out = re.sub(r'(<(?:src|href)="|)(?:\.\./)*assets/', lambda m:m.group(1)+'/assets/',out)
            dest=ROOT/'blog/page'/str(page);dest.mkdir(parents=True,exist_ok=True)
            (dest/'index.html').write_text(out)
    if total > 1:
        redirects = ROOT/'_redirects'
        rules = redirects.read_text()
        for page in range(2,total+1):
            rule = f'/blog/page/{page}/ /blog/page/{page}/index.html 200!'
            if rule not in rules: rules += '\n'+rule+'\n'
        redirects.write_text(rules)
        sitemap = ROOT/'sitemap.xml'
        xml = sitemap.read_text()
        for page in range(2, total+1):
            url = f'https://topgamebai.it.com/blog/page/{page}/'
            if '<loc>'+url+'</loc>' not in xml:
                xml = xml.replace('</urlset>', f'  <url><loc>{url}</loc></url>\n</urlset>')
        sitemap.write_text(xml)

if __name__ == '__main__':
    restore()
    paginate()

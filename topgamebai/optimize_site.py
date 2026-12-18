"""Normalize generated HTML for static hosting. Run after article generation."""
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import re
import struct
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent

def image_size(path):
    try:
        data = path.read_bytes()
        if path.suffix.lower() == '.svg':
            root = ET.fromstring(data)
            if 'width' in root.attrib and 'height' in root.attrib:
                return int(root.attrib['width']), int(root.attrib['height'])
            viewbox = root.attrib.get('viewBox', '').split()
            if len(viewbox) == 4:
                return int(float(viewbox[2])), int(float(viewbox[3]))
            return None
        if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
            return None
        pos = 12
        while pos + 8 <= len(data):
            kind = data[pos:pos+4]
            size = int.from_bytes(data[pos+4:pos+8], 'little')
            chunk = data[pos+8:pos+8+size]
            if kind == b'VP8X' and len(chunk) >= 10:
                return 1+int.from_bytes(chunk[4:7], 'little'), 1+int.from_bytes(chunk[7:10], 'little')
            if kind == b'VP8L' and len(chunk) >= 5 and chunk[0] == 0x2f:
                bits = int.from_bytes(chunk[1:5], 'little')
                return (bits & 0x3fff)+1, ((bits >> 14) & 0x3fff)+1
            if kind == b'VP8 ' and len(chunk) >= 10 and chunk[3:6] == b'\x9d\x01\x2a':
                return int.from_bytes(chunk[6:8], 'little') & 0x3fff, int.from_bytes(chunk[8:10], 'little') & 0x3fff
            pos += 8 + size + (size % 2)
    except (OSError, ValueError, KeyError, ET.ParseError):
        return None

def set_attr(tag, name, value):
    pattern = rf'\s{name}="[^"]*"'
    if re.search(pattern, tag, re.I):
        return re.sub(pattern, f' {name}="{value}"', tag, count=1, flags=re.I)
    return tag[:-1] + f' {name}="{value}">'

sizes = {p.name: image_size(p) for p in (ROOT/'assets').iterdir() if p.suffix.lower() in ('.webp', '.svg')}

def local_link(match):
    tag = match.group(0)
    href = re.search(r'\bhref="([^"]+)"', tag)
    if not href:
        return tag
    url = urlsplit(href.group(1))
    if url.scheme in ('http', 'https') and url.netloc.lower() in ('topgamebai.it.com', 'www.topgamebai.it.com'):
        value = urlunsplit(('', '', url.path or '/', url.query, url.fragment))
        return tag[:href.start(1)] + value + tag[href.end(1):]
    return tag

def normalize_page(path, s):
    s = s.replace('game-bai-baccarat-ban-choi-punto-banco.webp', 'game-bai-baccarat-ban-choi-punto-banco.jpg')
    s = re.sub(r'(?<=\w)(?=<a\b)', ' ', s)
    s = re.sub(r'(</a>)(?=\w)', r'\1 ', s)
    # The shared site.js handles carousel controls.
    if 'assets/site.js' in s:
        s = re.sub(r'<script\b[^>]*>(.*?)</script>',
                   lambda m: '' if 'page-blog-carousel' in m.group(1) and 'addEventListener' in m.group(1) else m.group(),
                   s, flags=re.S | re.I)
    s = re.sub(r'<a\b[^>]*>', local_link, s, flags=re.I)
    def remove_missing_link(match):
        href, body = match.group(1), match.group(2)
        url = urlsplit(href)
        if url.scheme or url.netloc or not url.path.startswith('/'):
            return match.group()
        dest = ROOT / url.path.lstrip('/')
        if dest.is_file() or (dest/'index.html').is_file() or dest.with_suffix('.html').is_file():
            return match.group()
        if url.path == '/blog/kham-pha-game-bai/':
            return '<a href="/blog">'+body+'</a>'
        return body
    s = re.sub(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', remove_missing_link, s, flags=re.S | re.I)
    s = re.sub(r'<a\b[^>]*>\s*</a>', '', s, flags=re.I)
    s = re.sub(r'\s*[（(]\s*\d+\s*字符\s*[）)]', '', s)
    s = re.sub(r'\?utm_source=chatgpt\.com(?=["\x27#])', '', s, flags=re.I)
    if path.stem == 'game-bai-baccarat' or path.parent.name == 'game-bai-baccarat':
        s = re.sub(r' Chẳng hạn, bài viết về <a href="https://sunwingame\.co\.com/">.*?</a> đề cập đến một số bước kiểm tra địa chỉ truy cập và thông tin website trước khi cung cấp dữ liệu cá nhân\.', '', s, flags=re.S)
    def image_tag(match):
        tag = match.group(0)
        src = re.search(r'\bsrc="([^"]+)"', tag)
        if not src:
            return tag
        name = Path(src.group(1)).name
        if sizes.get(name):
            width, height = sizes[name]
            tag = set_attr(set_attr(tag, 'width', width), 'height', height)
        if name == 'banner.webp':
            tag = set_attr(set_attr(tag, 'loading', 'eager'), 'fetchpriority', 'high')
        elif name != 'topgamebai-logo.webp':
            tag = set_attr(set_attr(tag, 'loading', 'lazy'), 'decoding', 'async')
        return tag
    return re.sub(r'<img\b[^>]*>', image_tag, s, flags=re.I)

if __name__ == '__main__':
    from restore_layout import restore, paginate
    restore()
    paginate()
    changed = 0
    for path in ROOT.rglob('*.html'):
        old = path.read_text()
        new = normalize_page(path, old)
        if new != old:
            path.write_text(new)
            changed += 1
    print(f'Normalized {changed} HTML files')

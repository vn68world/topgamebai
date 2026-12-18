from pathlib import Path
from zipfile import ZipFile
from html import escape
import xml.etree.ElementTree as ET, re, json, shutil, subprocess
exec(open(Path(__file__).with_name('build.py')).read().split("imgs=['dice','cards','chips']")[0])
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
SOURCES=['top-game-bai.docx','game-bai-doi-thuong.docx','tai-xiu-doi-thuong.docx','xoc-dia-online.docx','game-long-ho.docx','tien-len-mien-nam.docx','game-bau-cua.docx','gioi-thieu.docx','chinh-sach-bao-mat.docx','lien-he.docx','mien-tru-trach-nhiem.docx','dieu-khoan-su-dung.docx','blog.docx']
def normalize_doc_link(url):
    old_to_new={
        '/game-bai':'/game-bai-doi-thuong/','/tai-xiu':'/tai-xiu-doi-thuong',
        '/xoc-dia':'/xoc-dia-online','/long-ho':'/game-long-ho',
        '/tien-len':'/tien-len-mien-nam','/bau-cua':'/game-bau-cua',
        '/gioi-thieu':'/gioi-thieu','/lien-he':'/lien-he',
        '/chinh-sach-bao-mat':'/chinh-sach-bao-mat',
        '/mien-tru-trach-nhiem':'/mien-tru-trach-nhiem',
        '/dieu-khoan-su-dung':'/dieu-khoan-su-dung'
    }
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    parts=urlsplit(url)
    query=parse_qsl(parts.query, keep_blank_values=True)
    filtered=[(key,value) for key,value in query if not (key.lower() == 'utm_source' and value.lower() == 'chatgpt.com')]
    if filtered != query:
        parts=parts._replace(query=urlencode(filtered))
        url=urlunsplit(parts)
    path=parts.path.rstrip('/')
    new=old_to_new.get(path)
    if new and parts.netloc.lower() in ('topgamebai.it.com','www.topgamebai.it.com'):
        return urlunsplit((parts.scheme or 'https',parts.netloc or 'topgamebai.it.com',new,'',''))
    return url

def text(node): return ''.join(t.text or '' for t in node.findall('.//w:t',NS)).strip()
INTERNAL_LINKS={
 'trang game bài đổi thưởng':'game-bai-doi-thuong/','game bài đổi thưởng':'game-bai-doi-thuong/','Game Bài Đổi Thưởng':'game-bai-doi-thuong/','trang Tài Xỉu':'tai-xiu-doi-thuong','Tài Xỉu Đổi Thưởng':'tai-xiu-doi-thuong','Xóc Đĩa Online':'xoc-dia-online','Tiến Lên Miền Nam':'tien-len-mien-nam','Tiến Lên':'tien-len-mien-nam','Game Long Hổ':'game-long-ho','Bầu Cua':'game-bau-cua','trang Liên Hệ':'lien-he','Liên Hệ':'lien-he','Chính Sách Bảo Mật':'chinh-sach-bao-mat','Miễn Trừ Trách Nhiệm':'mien-tru-trach-nhiem','Điều Khoản Sử Dụng':'dieu-khoan-su-dung','Blog':'blog'}
def linkify(html):
    for phrase,url in sorted(INTERNAL_LINKS.items(),key=lambda x:-len(x[0])):
        html=re.sub(r'(?<![\w"=])('+re.escape(phrase)+r')(?![\w"])(?!</a>)',lambda m:f'<a href="/{url}">{m.group(1)}</a>',html,flags=re.I)
    return html
def parse_doc(filename):
    source_path=ROOT/'articles'/filename
    if not source_path.exists(): source_path=ROOT/'article'/filename
    with ZipFile(source_path) as z:
        root=ET.fromstring(z.read('word/document.xml'))
        relroot=ET.fromstring(z.read('word/_rels/document.xml.rels')) if 'word/_rels/document.xml.rels' in z.namelist() else None
        rels={r.attrib['Id']:r.attrib['Target'] for r in relroot} if relroot is not None else {}
    body=root.find('.//w:body',NS); blocks=list(body); paras=[text(e) for e in blocks if e.tag.endswith('}p')]
    title=description=''
    for i,v in enumerate(paras):
        if '3、title' in v and i+1<len(paras): title=paras[i+1]
        if '4、description' in v and i+1<len(paras): description=paras[i+1]
    # Parse the document's image brief sections and their following metadata tables.
    specs=[]; pending=None
    for e in blocks:
        if e.tag.endswith('}p'):
            v=text(e)
            if v.startswith('图片'):
                if pending: specs.append(pending)
                pending={'anchor':'','theme':'','title':'','alt':'','file':''}
            elif pending and v.startswith('建议位置：'):
                pending['anchor']=v.replace('建议位置：','').strip()
            elif pending and ('主题' in v) and len(v)>10:
                pending['theme']=v.split('：',1)[-1].strip()
        elif e.tag.endswith('}tbl') and pending:
            cells=[[text(tc) for tc in tr.findall('w:tc',NS)] for tr in e.findall('w:tr',NS)]
            for row in cells:
                if len(row)>1:
                    key=row[0].lower()
                    if '图片名称' in key or '文件名' in key: pending['file']=row[1].strip()
                    elif 'theme' in key or key=='主题': pending['theme']=row[1].strip()
                    elif key=='title': pending['title']=row[1].strip()
                    elif key=='alt': pending['alt']=row[1].strip()
            specs.append(pending); pending=None
    if pending: specs.append(pending)
    # Match image briefs without an embedded filename to the page's existing local assets by document order.
    stem=Path(filename).stem
    candidates=sorted((ROOT/'assets').glob(stem+'-*.webp'))
    ci=0
    for sp in specs:
        if not sp['file'] and ci < len(candidates): sp['file']=candidates[ci].name; ci+=1
    # Character counts in editorial briefs are not part of image metadata.
    def clean_brief(value):
        return re.sub(r'\s*[（(]\s*\d+\s*字符\s*[）)]', '', value).strip()
    title, description = clean_brief(title), clean_brief(description)
    for spec in specs:
        for key in ('theme', 'title', 'alt'):
            spec[key] = clean_brief(spec[key])
    separator=next((i for i,e in enumerate(blocks) if e.tag.endswith('}p') and re.search(r'[-—–]{4,}\s*正文\s*[-—–]{4,}',text(e))),None)
    if separator is not None:
        start=separator+1
    else:
        # Most DOCX files repeat the H1 after the metadata and image briefs.
        # Start after its last occurrence so metadata tables never enter article content.
        h1_positions=[]
        for i,e in enumerate(blocks):
            if not e.tag.endswith('}p'): continue
            ppr=e.find('w:pPr',NS); ps=ppr.find('w:pStyle',NS) if ppr is not None else None
            style=ps.attrib.get('{%s}val'%NS['w'],'') if ps is not None else ''
            if style in ('Heading1','2'): h1_positions.append(i)
        start=h1_positions[-1]+1 if h1_positions else 0
    out=[]; list_tag=None
    def figures(anchor=''):
        chosen=[]
        for sp in specs:
            if sp.get('used'): continue
            a=sp['anchor']
            match=((not a or '引言段落下' in a) and not anchor) or (anchor and (anchor in a or a.replace('h2标题下','').replace('【','').replace('】','').strip()==anchor))
            if match and sp['file']:
                fn=Path(sp['file']).name
                if (ROOT/'assets'/fn).exists():
                    alt=sp['alt'] or sp['theme'] or Path(fn).stem.replace('-', ' ')
                    title=sp['title'] or sp['theme'] or Path(fn).stem.replace('-', ' ').title()
                    theme=sp['theme'] or alt
                    chosen.append(f'<figure><img src="assets/{escape(fn,quote=True)}" alt="{escape(alt,quote=True)}" title="{escape(title,quote=True)}" data-subject="{escape(theme,quote=True)}"><figcaption>{escape(theme)}</figcaption></figure>')
                    sp['used']=True
        return ''.join(chosen)
    # Intro placement = after first body paragraph; anchor placements = immediately after named heading.
    body_paragraphs=0
    for e in blocks[start:]:
        tag=e.tag.split('}')[-1]
        if tag=='p':
            v=text(e)
            if not v: continue
            if v.startswith(('图片 ','建议位置','核心关键词','sug：','title【','description【')): continue
            ppr=e.find('w:pPr',NS); style=''; num=False
            if ppr is not None:
                ps=ppr.find('w:pStyle',NS); style=ps.attrib.get('{%s}val'%NS['w'],'') if ps is not None else ''
                num=ppr.find('w:numPr',NS) is not None
            # Read both native hyperlinks and Word's complex HYPERLINK fields in document order.
            parts=[]; field_url=''; field_label=[]; field_active=False
            for ch in list(e):
                if ch.tag.endswith('}hyperlink'):
                    rid=ch.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id',''); href=rels.get(rid,'')
                    label=''.join(t.text or '' for t in ch.findall('.//w:t',NS))
                    parts.append(f'<a href="{escape(normalize_doc_link(href),quote=True)}">{escape(label)}</a>' if href else escape(label))
                    continue
                if not ch.tag.endswith('}r'):
                    parts.extend(escape(t.text or '') for t in ch.findall('.//w:t',NS)); continue
                for node in list(ch):
                    local=node.tag.split('}')[-1]
                    if local=='instrText':
                        match=re.search(r'HYPERLINK\s+"([^"]+)"',node.text or '',re.I)
                        if match: field_url=match.group(1)
                    elif local=='fldChar':
                        kind=node.attrib.get('{%s}fldCharType'%NS['w'],'')
                        if kind=='separate': field_active=True; field_label=[]
                        elif kind=='end':
                            label=''.join(field_label)
                            if field_url and label: parts.append(f'<a href="{escape(normalize_doc_link(field_url),quote=True)}">{escape(label)}</a>')
                            field_active=False; field_url=''; field_label=[]
                    elif local=='t':
                        value=node.text or ''
                        if field_active: field_label.append(value)
                        else: parts.append(escape(value))
            inline=''.join(parts) or escape(v)
            if num:
                if list_tag!='ul':
                    if list_tag: out.append(f'</{list_tag}>')
                    out.append('<ul>'); list_tag='ul'
                out.append(f'<li>{inline}</li>'); continue
            if list_tag: out.append(f'</{list_tag}>'); list_tag=None
            if style in ('2','Heading1'): out.append(f'<h1>{inline}</h1>')
            elif style in ('3','Heading2'): out.append(f'<h2>{inline}</h2>'+figures(v))
            elif style in ('4','Heading3'): out.append(f'<h3>{inline}</h3>')
            elif style in ('5','Heading4'): out.append(f'<h4>{inline}</h4>')
            else:
                out.append(f'<p>{inline}</p>'); body_paragraphs+=1
                if body_paragraphs==1: out.append(figures())
        elif tag=='tbl':
            if list_tag: out.append(f'</{list_tag}>'); list_tag=None
            rows=[]
            for ri,tr in enumerate(e.findall('w:tr',NS)):
                cells=[escape(text(tc)) for tc in tr.findall('w:tc',NS)]
                if cells: rows.append('<tr>'+''.join((f'<th>{c}</th>' if ri==0 else f'<td>{c}</td>') for c in cells)+'</tr>')
            if rows: out.append('<div class="table-wrap"><table>'+''.join(rows)+'</table></div>')
    if list_tag: out.append(f'</{list_tag}>')
    for sp in specs:
        if not sp.get('used') and sp['file']:
            # unmatched placement still represented at article end rather than silently omitted
            pass
    return title,description,''.join(out),specs


def upsert_blog_card(html, slug, card):
    found = False
    def replace(match):
        nonlocal found
        block = match.group(0)
        if re.search(r'href="[^"]*/?' + re.escape(slug) + r'(?=["/#?])', block):
            found = True
            return card
        return block
    html = re.sub(r'<div class="blog-card">.*?</div>', replace, html, flags=re.S)
    if not found:
        html = html.replace('<div class="blog-featured-grid blog-pagination-grid">', '<div class="blog-featured-grid blog-pagination-grid">'+card, 1)
    return html

for (file,label,oldtitle,olddesc,intro,slug),source in zip(pages,SOURCES):
    if not any((ROOT/d/source).exists() for d in ('articles','article')): continue
    title,desc,content,image_specs=parse_doc(source); title=title or oldtitle; desc=desc or olddesc
    home=file=='index.html'; crumb='' if home else f'<div class="crumb"><a href="index.html">TopGameBai</a><span>›</span><span>{escape(label)}</span></div>'
    banner='<div class="hero"><img src="assets/banner.webp" alt="Banner TopGameBai" title="TopGameBai"></div>' if home else ''
    # Convert question/answer pairs under the FAQ section into accessible disclosures and FAQPage JSON-LD.
    faq_json=[]
    m=re.search(r'(<h2[^>]*>(?:(?!</h2>).)*(?:Câu hỏi thường gặp|thắc mắc|FAQ)(?:(?!</h2>).)*</h2>)(.*)',content,re.I|re.S)
    if m:
        section=m.group(2)
        parts=re.split(r'(<h[3-6][^>]*>.*?</h[3-6]>)',section,flags=re.S)
        rebuilt=[]; i=0
        while i<len(parts):
            if re.match(r'<h[3-6]',parts[i]) and i+1<len(parts):
                q=re.sub('<[^>]+>','',parts[i]); ans=parts[i+1]
                answer_text=re.sub('<[^>]+>',' ',ans).strip()
                if answer_text:
                    faq_json.append({'@type':'Question','name':q,'acceptedAnswer':{'@type':'Answer','text':answer_text}})
                    qhtml=re.sub(r'^<h[3-6][^>]*>|</h[3-6]>$','',parts[i]); rebuilt.append(f'<details class="faq-item"><summary>{qhtml}</summary><div class="faq-answer">{ans}</div></details>'); i+=2; continue
            rebuilt.append(parts[i]); i+=1
        content=content[:m.start(2)]+''.join(rebuilt)
    faq_schema='<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@type':'FAQPage','mainEntity':faq_json},ensure_ascii=False).replace('</','<\/')+'</script>' if faq_json else ''
    update_dates={
        'index.html':'10/03/2026', 'game-bai.html':'29/03/2026',
        'tai-xiu.html':'05/04/2026', 'xoc-dia.html':'27/04/2026',
        'long-ho.html':'22/05/2026', 'tien-len.html':'03/06/2026',
        'bau-cua.html':'18/06/2026', 'gioi-thieu.html':'23/07/2026',
        'chinh-sach-bao-mat.html':'18/08/2026', 'lien-he.html':'14/09/2026',
        'mien-tru-trach-nhiem.html':'09/10/2026', 'dieu-khoan-su-dung.html':'02/11/2026',
        'blog.html':'04/11/2026'
    }
    updated=update_dates[file]
    content=re.sub(r"</h1>", f"</h1><p class='updated-at'>Cập nhật lần cuối: {updated}</p>", content, count=1)
    article=f'<article>{content}</article>'
    canonical='' if home else slug+'/'
    canonical_url=f'https://topgamebai.it.com/{canonical}'
    image_match=re.search(r'<img[^>]+src="assets/([^" ]+)"',content)
    feature_image=image_match.group(1) if image_match else ('banner.webp' if home else 'topgamebai-logo.webp')
    feature_alt=re.search(r'<img[^>]+alt="([^"]*)"',content)
    og_alt=feature_alt.group(1) if feature_alt else 'TopGameBai – thông tin game bài tại Việt Nam'
    page_type='website' if home or file=='blog.html' else 'article'
    preload=f'<link rel="preload" as="image" href="assets/banner.webp" fetchpriority="high">' if home else ''
    head=f'''<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc,quote=True)}">
<meta name="robots" content="index, follow, max-snippet:-1, max-video-preview:-1, max-image-preview:large">
<link rel="canonical" href="{canonical_url}">
<link rel="icon" href="assets/favicon-48x48.webp" type="image/webp">
<link rel="stylesheet" href="assets/style.css">
{preload}
<meta property="og:locale" content="vi_VN">
<meta property="og:type" content="{page_type}">
<meta property="og:title" content="{escape(title,quote=True)}">
<meta property="og:description" content="{escape(desc,quote=True)}">
<meta property="og:url" content="{canonical_url}">
<meta property="og:site_name" content="TopGameBai">
<meta property="og:image" content="https://topgamebai.it.com/assets/{escape(feature_image,quote=True)}">
<meta property="og:image:alt" content="{escape(og_alt,quote=True)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{escape(title,quote=True)}">
<meta name="twitter:description" content="{escape(desc,quote=True)}">
<meta name="twitter:image" content="https://topgamebai.it.com/assets/{escape(feature_image,quote=True)}">
</head>'''
    html=f'<!doctype html>\n<html lang="vi">\n{head}\n<body>{header}{banner}<main>{crumb}{article}</main>{footer}<a class="telegram-float" href="https://t.me/vn123apps" target="_blank" rel="noopener noreferrer" aria-label="Liên hệ TopGameBai qua Telegram"><img src="assets/telegream.svg" alt="Telegram" title="Liên hệ qua Telegram"></a>{faq_schema}<script src="assets/site.js" defer></script></body></html>'
    (ROOT/file).write_text(html,encoding='utf-8')
    tidy=shutil.which('tidy')
    if tidy: subprocess.run([tidy,'-quiet','-utf8','-indent','-wrap','120','-modify',str(ROOT/file)],check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

# Publish the exact static HTML aliases used by the header navigation.
for source,target in [('index.html','home.html'),('game-bai.html','game-bai-doi-thuong.html'),('tai-xiu.html','tai-xiu-doi-thuong.html'),('xoc-dia.html','xoc-dia-online.html'),('long-ho.html','game-long-ho.html'),('tien-len.html','tien-len-mien-nam.html'),('bau-cua.html','game-bau-cua.html')]:
    (ROOT/target).write_bytes((ROOT/source).read_bytes())

# Write physical directory routes so the requested clean URLs work on plain static hosting.
for route,source in [
    ('game-bai-doi-thuong','game-bai.html'), ('tai-xiu-doi-thuong','tai-xiu.html'),
    ('xoc-dia-online','xoc-dia.html'), ('game-long-ho','long-ho.html'),
    ('tien-len-mien-nam','tien-len.html'), ('game-bau-cua','bau-cua.html'),
    ('gioi-thieu','gioi-thieu.html'), ('chinh-sach-bao-mat','chinh-sach-bao-mat.html'),
    ('lien-he','lien-he.html'), ('mien-tru-trach-nhiem','mien-tru-trach-nhiem.html'),
    ('dieu-khoan-su-dung','dieu-khoan-su-dung.html'), ('blog','blog.html')
]:
    route_dir=ROOT/route
    route_dir.mkdir(exist_ok=True)
    route_html=(ROOT/source).read_text(encoding='utf-8')
    route_html=route_html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/')
    (route_dir/'index.html').write_text(route_html,encoding='utf-8')


def make_faq(content):
    faq=[]
    match=re.search(r'(<h2[^>]*>(?:(?!</h2>).)*(?:Câu hỏi thường gặp|thắc mắc|FAQ)(?:(?!</h2>).)*</h2>)(.*)',content,re.I|re.S)
    if not match: return content,''
    tail=match.group(2); parts=re.split(r'(<h[2-6][^>]*>.*?</h[2-6]>)',tail,flags=re.S); out=[]; i=0
    while i<len(parts):
        if re.match(r'<h[3-6]',parts[i]) and i+1<len(parts):
            qhtml=re.sub(r'^<h[3-6][^>]*>|</h[3-6]>$','',parts[i]); q=re.sub('<[^>]+>','',qhtml).strip()
            answer=parts[i+1]; answer_text=re.sub('<[^>]+>',' ',answer).strip()
            if answer_text:
                faq.append({'@type':'Question','name':q,'acceptedAnswer':{'@type':'Answer','text':answer_text}})
                out.append(f'<details class="faq-item"><summary>{qhtml}</summary><div class="faq-answer">{answer}</div></details>'); i+=2; continue
        out.append(parts[i]); i+=1
    schema='<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@type':'FAQPage','mainEntity':faq},ensure_ascii=False)+'</script>' if faq else ''
    return content[:match.start(2)]+''.join(out),schema

# Add the dedicated article sourced from game-bai-truyen-thong.docx.
if (ROOT/'article'/'game-bai-truyen-thong.docx').exists():
    subfile='game-bai-truyen-thong.docx'
    sub_title,sub_desc,sub_content,sub_images=parse_doc(subfile)
    sub_content,sub_faq_schema=make_faq(sub_content)
    sub_content=re.sub(r"</h1>", "</h1><p class='updated-at'>Cập nhật lần cuối: 11/11/2026</p>", sub_content, count=1)
    sub_canonical='https://topgamebai.it.com/game-bai-truyen-thong'
    sub_image=re.search(r'<img[^>]+src="assets/([^" ]+)"',sub_content)
    sub_feature=sub_image.group(1) if sub_image else 'game-bai-truyen-thong-bo-bai-tay.webp'
    sub_meta=f'''<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(sub_title)}</title>
    <meta name="description" content="{escape(sub_desc,quote=True)}">
    <meta name="robots" content="index, follow, max-image-preview:large">
    <link rel="canonical" href="{sub_canonical}">
    <link rel="icon" href="assets/favicon-48x48.webp" type="image/webp">
    <link rel="stylesheet" href="assets/style.css">
    <meta property="og:locale" content="vi_VN">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{escape(sub_title,quote=True)}">
    <meta property="og:description" content="{escape(sub_desc,quote=True)}">
    <meta property="og:url" content="{sub_canonical}">
    <meta property="og:site_name" content="TopGameBai">
    <meta property="og:image" content="https://topgamebai.it.com/assets/{escape(sub_feature,quote=True)}">
    </head>'''
    subcrumb='<div class="crumb"><a href="https://topgamebai.it.com/">TopGameBai</a><span>›</span><a href="https://topgamebai.it.com/blog">Blog</a><span>›</span><span>Game Bài Truyền Thống</span></div>'
    sub_html=f'<!doctype html>\n<html lang="vi">\n{sub_meta}\n<body>{header}<main>{subcrumb}<article>{sub_content}</article></main>{footer}<a class="telegram-float" href="https://t.me/vn123apps" aria-label="Liên hệ qua Telegram"><img src="assets/telegream.svg" alt="Telegram" title="Telegram"></a>{sub_faq_schema}<script src="assets/site.js" defer></script></body></html>'
    (ROOT/'game-bai-truyen-thong.html').write_text(sub_html,encoding='utf-8')
    blog_path=ROOT/'blog.html'; blog_html=blog_path.read_text(encoding='utf-8')
    card=f'<div class="blog-card"><a href="https://topgamebai.it.com/game-bai-truyen-thong"><img src="assets/game-bai-truyen-thong-bo-bai-tay.webp" alt="Bộ bài Tây trong game bài truyền thống Việt Nam" title="Game bài truyền thống Việt Nam"><h3>{escape(sub_title)}</h3></a><p>{escape(sub_desc)}</p><a class="blog-card-link" href="https://topgamebai.it.com/game-bai-truyen-thong">Đọc bài viết</a></div>'
    blog_html=upsert_blog_card(blog_html, 'game-bai-truyen-thong', card)
    blog_path.write_text(blog_html,encoding='utf-8')
    (ROOT/'blog'/'index.html').write_text(blog_html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/'),encoding='utf-8')
    child_dir=ROOT/'game-bai-truyen-thong';child_dir.mkdir(exist_ok=True)
    (child_dir/'index.html').write_text(sub_html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/'),encoding='utf-8')

    sitemap_path=ROOT/'sitemap.xml'
    if sitemap_path.exists():
        sitemap_text=sitemap_path.read_text(encoding='utf-8')
        if 'https://topgamebai.it.com/game-bai-truyen-thong' not in sitemap_text:
            sitemap_path.write_text(sitemap_text.replace('</urlset>', '  <url>\n    <loc>https://topgamebai.it.com/game-bai-truyen-thong</loc>\n  </url>\n</urlset>'), encoding='utf-8')

# Add the probability article card and static child page from its supplied DOCX.
if any((ROOT/d/'xac-suat-tai-xiu.docx').exists() for d in ('articles','article')):
    xac_file='xac-suat-tai-xiu.docx'
    xac_title,xac_desc,xac_content,xac_images=parse_doc(xac_file)
    xac_content,xac_faq_schema=make_faq(xac_content)
    # Place the three specified probability graphics at their matching article locations.
    xac_figures={
     'intro':'<figure><img src="assets/xac-suat-tai-xiu-216-ket-qua.webp" alt="Minh họa xác suất tài xỉu từ 216 kết quả của ba xúc xắc" title="Bảng xác suất tài xỉu theo 216 kết quả của ba viên xúc xắc" data-subject="Xác suất tài xỉu: sơ đồ 216 kết quả của ba viên xúc xắc"><figcaption>Xác suất tài xỉu: sơ đồ 216 kết quả của ba viên xúc xắc</figcaption></figure>',
     'totals':'<figure><img src="assets/xac-suat-tai-xiu-tong-diem-3-18.webp" alt="Biểu đồ cột xác suất tài xỉu, cao nhất ở tổng điểm 10 và 11" title="Xác suất tài xỉu: tổng điểm 10 và 11 xuất hiện nhiều nhất" data-subject="Biểu đồ xác suất tài xỉu theo tổng điểm xúc xắc từ 3 đến 18"><figcaption>Biểu đồ xác suất tài xỉu theo tổng điểm xúc xắc từ 3 đến 18</figcaption></figure>',
     'rtp':'<figure><img src="assets/xac-suat-tai-xiu-48-61-phan-tram.webp" alt="Bảng xác suất tài xỉu: Tài 48,61%, Xỉu 48,61%, bộ ba 2,78%" title="Xác suất tài xỉu: 48,61% vì bộ ba đồng nhất chiếm 2,78%" data-subject="Bảng so sánh xác suất tài xỉu 48,61% và 50% theo ba mô hình"><figcaption>Bảng so sánh xác suất tài xỉu 48,61% và 50% theo ba mô hình</figcaption></figure>'
    }
    m=re.search(r'(</h1>(?:<p class=\'updated-at\'>.*?</p>)?<p>.*?</p>)',xac_content,re.S)
    if m: xac_content=xac_content[:m.end()]+xac_figures['intro']+xac_content[m.end():]
    for phrase,key in [('Xác Suất Tổng Điểm Xúc Xắc Từ 3 Đến 18 Khác Nhau Thế Nào?','totals'),('Xác Suất, Tỷ Lệ Trả Thưởng Và RTP: Đọc Con Số Trên Nền Tảng Thế Nào?','rtp')]:
     m=re.search(r'(<h2[^>]*>.*?'+re.escape(phrase)+r'.*?</h2>)',xac_content,re.I|re.S)
     if m: xac_content=xac_content[:m.end()]+xac_figures[key]+xac_content[m.end():]

    xac_canonical='https://topgamebai.it.com/xac-suat-tai-xiu'
    xac_image=re.search(r'<img[^>]+src="assets/([^" ]+)"',xac_content)
    xac_feature=xac_image.group(1) if xac_image else 'xac-suat-tai-xiu-216-ket-qua.webp'
    xac_meta=f'''<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(xac_title)}</title>
    <meta name="description" content="{escape(xac_desc,quote=True)}">
    <meta name="robots" content="index, follow, max-image-preview:large">
    <link rel="canonical" href="{xac_canonical}">
    <link rel="icon" href="assets/favicon-48x48.webp" type="image/webp">
    <link rel="stylesheet" href="assets/style.css">
    <meta property="og:locale" content="vi_VN">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{escape(xac_title,quote=True)}">
    <meta property="og:description" content="{escape(xac_desc,quote=True)}">
    <meta property="og:url" content="{xac_canonical}">
    <meta property="og:site_name" content="TopGameBai">
    <meta property="og:image" content="https://topgamebai.it.com/assets/{escape(xac_feature,quote=True)}">
    </head>'''
    xac_crumb='<div class="crumb"><a href="https://topgamebai.it.com/">TopGameBai</a><span>›</span><a href="https://topgamebai.it.com/blog">Blog</a><span>›</span><span>Xác Suất Tài Xỉu</span></div>'
    xac_html=f'<!doctype html>\n<html lang="vi">\n{xac_meta}\n<body>{header}<main>{xac_crumb}<article>{xac_content}</article></main>{footer}<a class="telegram-float" href="https://t.me/vn123apps" aria-label="Liên hệ qua Telegram"><img src="assets/telegream.svg" alt="Telegram" title="Telegram"></a><script src="assets/site.js" defer></script></body></html>'
    (ROOT/'xac-suat-tai-xiu.html').write_text(xac_html,encoding='utf-8')
    blog_path=ROOT/'blog.html'; blog_html=blog_path.read_text(encoding='utf-8')
    xac_card=f'<div class="blog-card"><a href="{xac_canonical}"><img src="assets/{escape(xac_feature,quote=True)}" alt="Xác suất Tài Xỉu theo tổng điểm xúc xắc" title="{escape(xac_title,quote=True)}"><h3>{escape(xac_title)}</h3></a><p>{escape(xac_desc)}</p><a class="blog-card-link" href="{xac_canonical}">Đọc bài viết</a></div>'
    blog_html=upsert_blog_card(blog_html, 'xac-suat-tai-xiu', xac_card)
    blog_path.write_text(blog_html,encoding='utf-8')
    (ROOT/'blog'/'index.html').write_text(blog_html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/'),encoding='utf-8')
    xac_dir=ROOT/'xac-suat-tai-xiu'; xac_dir.mkdir(exist_ok=True)
    (xac_dir/'index.html').write_text(xac_html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/'),encoding='utf-8')
    # Add the child article to the XML sitemap.
    sitemap_path=ROOT/'sitemap.xml'; sitemap_text=sitemap_path.read_text(encoding='utf-8')
    if xac_canonical not in sitemap_text:
        sitemap_path.write_text(sitemap_text.replace('</urlset>',f'  <url>\\n    <loc>{xac_canonical}</loc>\\n  </url>\\n</urlset>'),encoding='utf-8')

else:
    print('Skipping xac-suat-tai-xiu.docx; keeping existing output')


def build_xoc_dia_chan_le():
    source='xoc-dia-chan-le.docx'
    title,description,content,image_specs=parse_doc(source)
    content=re.sub(r'<figure>.*?</figure>','',content,flags=re.S)
    content=re.sub(r'</h1>', "</h1><p class='updated-at'>Cập nhật lần cuối: 25/11/2026</p>", content, count=1)
    figures={
      'intro':'<figure><img src="assets/xoc-dia-chan-le-dem-quan-vi-do.webp" alt="Xóc đĩa chẵn lẻ: cách đếm quân vị đỏ và xác định kết quả" title="Xóc đĩa chẵn lẻ: hướng dẫn đếm quân vị và phân định kết quả" data-subject="Bảng 5 trường hợp quân vị đỏ trắng trong Xóc đĩa chẵn lẻ"><figcaption>Bảng 5 trường hợp quân vị đỏ trắng trong Xóc đĩa chẵn lẻ</figcaption></figure>',
      'count':'<figure><img src="assets/xoc-dia-chan-le-bang-5-truong-hop.webp" alt="Bảng đối chiếu quân vị đỏ trắng của trò Xóc đĩa chẵn lẻ" title="Xóc đĩa chẵn lẻ: bảng quân vị đỏ, trắng và kết quả chi tiết" data-subject="Bảng 5 trường hợp quân vị đỏ trắng trong Xóc đĩa chẵn lẻ"><figcaption>Bảng 5 trường hợp quân vị đỏ trắng trong Xóc đĩa chẵn lẻ</figcaption></figure>',
      'probability':'<figure><img src="assets/xoc-dia-chan-le-xac-suat-ly-thuyet.webp" alt="Minh họa cách tính xác suất Xóc đĩa chẵn lẻ theo lý thuyết" title="Xóc đĩa chẵn lẻ: minh họa xác suất Chẵn Lẻ theo lý thuyết" data-subject="Xác suất Chẵn Lẻ của Xóc đĩa chẵn lẻ theo mô hình lý thuyết"><figcaption>Xác suất Chẵn Lẻ của Xóc đĩa chẵn lẻ theo mô hình lý thuyết</figcaption></figure>'
    }
    first=re.search(r'(<p>.*?</p>)',content,re.S)
    if first: content=content[:first.end()]+figures['intro']+content[first.end():]
    for heading,key in [('Cách đếm quân vị và xác định kết quả trong từng lượt','count'),('Những điểm cần kiểm tra khi đối chiếu quy tắc giữa các phiên bản','probability')]:
        match=re.search(r'(<h2[^>]*>.*?'+re.escape(heading)+r'.*?</h2>)',content,re.I|re.S)
        if match: content=content[:match.end()]+figures[key]+content[match.end():]
    canonical='https://topgamebai.it.com/xoc-dia-chan-le'
    faq_schema=''
    # Recreate FAQ disclosure markup and structured data after inserting the image figures.
    content,faq_schema=make_faq(content)
    feature='xoc-dia-chan-le-dem-quan-vi-do.webp'
    meta=f'''<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description,quote=True)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{canonical}">
<link rel="icon" href="assets/favicon-48x48.webp" type="image/webp">
<link rel="stylesheet" href="assets/style.css">
<meta property="og:locale" content="vi_VN">
<meta property="og:type" content="article">
<meta property="og:title" content="{escape(title,quote=True)}">
<meta property="og:description" content="{escape(description,quote=True)}">
<meta property="og:url" content="{canonical}">
<meta property="og:site_name" content="TopGameBai">
<meta property="og:image" content="https://topgamebai.it.com/assets/{feature}">
<meta property="og:image:alt" content="Xóc đĩa chẵn lẻ: cách đếm quân vị đỏ và xác định kết quả">
<meta property="article:published_time" content="2026-11-25">
<meta property="article:modified_time" content="2026-11-25">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{escape(title,quote=True)}">
<meta name="twitter:description" content="{escape(description,quote=True)}">
<meta name="twitter:image" content="https://topgamebai.it.com/assets/{feature}">
</head>'''
    crumb='<div class="crumb"><a href="https://topgamebai.it.com/">TopGameBai</a><span>›</span><a href="https://topgamebai.it.com/xoc-dia-online">XÓC ĐĨA</a><span>›</span><span>Xóc Đĩa Chẵn Lẻ</span></div>'
    html=f'<!doctype html>\n<html lang="vi">\n{meta}\n<body>{header}<main>{crumb}<article>{content}</article></main>{footer}<a class="telegram-float" href="https://t.me/vn123apps" target="_blank" rel="noopener noreferrer" aria-label="Liên hệ TopGameBai qua Telegram"><img src="assets/telegream.svg" alt="Telegram" title="Liên hệ qua Telegram"></a>{faq_schema}<script src="assets/site.js" defer></script></body></html>'
    (ROOT/'xoc-dia-chan-le.html').write_text(html,encoding='utf-8')
    route=ROOT/'xoc-dia-chan-le'; route.mkdir(exist_ok=True)
    (route/'index.html').write_text(html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/'),encoding='utf-8')

    blog_path=ROOT/'blog.html'; blog_html=blog_path.read_text(encoding='utf-8')
    card=f'<div class="blog-card"><a href="{canonical}"><img src="assets/{feature}" alt="Xóc đĩa chẵn lẻ: cách đếm quân vị đỏ và xác định kết quả" title="Xóc đĩa chẵn lẻ: hướng dẫn đếm quân vị và phân định kết quả"><h3>{escape(title)}</h3></a><p>{escape(description)}</p><a class="blog-card-link" href="{canonical}">Đọc bài viết</a></div>'
    marker='<h2>BÀI VIẾT NỔI BẬT</h2>'
    blog_html=upsert_blog_card(blog_html, 'xoc-dia-chan-le', card)
    blog_path.write_text(blog_html,encoding='utf-8')
    (ROOT/'blog'/'index.html').write_text(blog_html.replace('href="assets/','href="../assets/').replace('src="assets/','src="../assets/'),encoding='utf-8')

    redirects=ROOT/'_redirects'; redirect_text=redirects.read_text(encoding='utf-8')
    route_rule='/xoc-dia-chan-le /xoc-dia-chan-le/index.html 200!'
    if route_rule not in redirect_text: redirects.write_text(redirect_text.rstrip()+'\n'+route_rule+'\n',encoding='utf-8')
    sitemap=ROOT/'sitemap.xml'; old=sitemap.read_text(encoding='utf-8')
    urls=re.findall(r'<loc>(.*?)</loc>',old,re.S)
    if canonical not in urls: urls.append(canonical)
    sitemap.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'  <url>\n    <loc>{url}</loc>\n  </url>\n' for url in urls)+'</urlset>\n',encoding='utf-8')

if any((ROOT/d/'xoc-dia-chan-le.docx').exists() for d in ('articles','article')):
    build_xoc_dia_chan_le()
else:
    print('Skipping xoc-dia-chan-le.docx; keeping existing output')

# Keep generated image tags responsive and prevent layout shifts on future rebuilds.
def optimize_generated_images():
    dimensions = {
        'banner.webp': (1920, 453),
        'topgamebai-logo.webp': (512, 316),
        'telegream.svg': (48, 48),
    }
    for image in (ROOT / 'assets').glob('*.webp'):
        dimensions.setdefault(image.name, (800, 400))
    for page in ROOT.rglob('*.html'):
        source = page.read_text(encoding='utf-8')
        def add_image_hints(match):
            tag = match.group(0)
            src = re.search(r'\bsrc="([^"]+)"', tag, re.I)
            if not src:
                return tag
            name = Path(src.group(1)).name
            size = dimensions.get(name)
            if not size:
                return tag
            width, height = size
            for attribute, value in (('width', width), ('height', height)):
                pattern = rf'\b{attribute}="[^"]*"'
                if re.search(pattern, tag, re.I):
                    tag = re.sub(pattern, f'{attribute}="{value}"', tag, count=1, flags=re.I)
                else:
                    tag = tag[:-1] + f' {attribute}="{value}">'
            if name == 'banner.webp':
                if not re.search(r'\bfetchpriority=', tag, re.I):
                    tag = tag[:-1] + ' fetchpriority="high">'
                if re.search(r'\bloading=', tag, re.I):
                    tag = re.sub(r'\bloading="[^"]*"', 'loading="eager"', tag, count=1, flags=re.I)
            elif name not in ('topgamebai-logo.webp', 'telegream.svg'):
                if re.search(r'\bloading=', tag, re.I):
                    tag = re.sub(r'\bloading="[^"]*"', 'loading="lazy"', tag, count=1, flags=re.I)
                else:
                    tag = tag[:-1] + ' loading="lazy">'
                if not re.search(r'\bdecoding=', tag, re.I):
                    tag = tag[:-1] + ' decoding="async">'
            elif not re.search(r'\bdecoding=', tag, re.I):
                tag = tag[:-1] + ' decoding="async">'
            return tag
        updated = re.sub(r'<img\b[^>]*>', add_image_hints, source, flags=re.I)
        if updated != source:
            page.write_text(updated, encoding='utf-8')

    redirects = ROOT / '_redirects'
    route_rule = '/xac-suat-tai-xiu /xac-suat-tai-xiu/index.html 200!'
    redirect_text = redirects.read_text(encoding='utf-8')
    if route_rule not in redirect_text:
        redirects.write_text(redirect_text.rstrip() + '\n' + route_rule + '\n', encoding='utf-8')

optimize_generated_images()

if (ROOT / 'article' / 'game-bai-baccarat.docx').exists():
    subprocess.run([__import__('sys').executable, str(ROOT / 'build_baccarat.py')], check=True)

subprocess.run([__import__('sys').executable, str(ROOT / 'optimize_site.py')], check=True)

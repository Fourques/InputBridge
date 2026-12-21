"""Render an offline, dependency-free bilingual site into a static directory."""
from html import escape
import json
from pathlib import Path
import re
import runpy
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
REPO = 'https://github.com/Fourques/InputBridge'
URL = 'https://fourques.github.io/InputBridge/'
# Pin public links to a published source archive, independently of development builds.
RELEASE = '0.2.2'
# Public ownership proof for IndexNow, scoped to the project's Pages directory.
INDEXNOW_KEY = 'fd0255047ba54b2fb679b8d02b5691ee'
SOURCE = f'{REPO}/releases/download/v{RELEASE}/InputBridge-{RELEASE}-source.tar.gz'
WINDOWS = f'{REPO}/releases/download/v{RELEASE}/InputBridge-{RELEASE}-windows-x64.exe'
LINUX = f'{REPO}/releases/download/v{RELEASE}/InputBridge-{RELEASE}-linux-amd64.deb'
APPIMAGE = f'{REPO}/releases/download/v{RELEASE}/InputBridge-{RELEASE}-x86_64.AppImage'
GUIDES = runpy.run_path(str(SITE/'guides.py'))['GUIDES']


def page(slug, zh=False):
    return slug + ('-zh' if zh else '') + '.html'


def render(slug, zh):
    pick = lambda a,b: b if zh else a
    lang = pick('en','zh-Hans')
    home = page('index',zh)
    url = lambda key,cn: URL + (page(key,cn) if cn or key!='index' else '')
    canonical = url(slug,zh)
    switch = page(slug,not zh)
    title = pick('Open-source software KVM for Windows, macOS and Linux X11', '开源跨平台键鼠共享与文件拖放')
    intro = pick('Share one keyboard, mouse and clipboard across Windows, macOS and Linux X11 over your LAN. Copy files between computers or drag them between Finder and Nautilus.',
                 '在 Windows、macOS 和 Linux X11 之间共享键鼠与剪贴板。文字、图片和文件可跨机粘贴，Finder 与 Nautilus 支持双向拖放。局域网直传，无需账号。')
    labels = {
        'keyboard-mouse': ('Keyboard & mouse', '共享键鼠', 'Type where the pointer lands', '鼠标移到哪，就在哪打字'),
        'scrolling': ('Mac scrolling', 'Mac 滚轮', 'Smoothing and wheel direction', '平滑滚动，跨屏方向单独调'),
        'screenshots': ('Clipboard', '复制粘贴', 'Text, images, files and folders', '文字、图片、文件和文件夹'),
        'finder-nautilus': ('Drag & drop', '双向拖放', 'Finder ↔ Nautilus', 'Finder ↔ Nautilus'),
        'large-files': ('Transfers', '传输进度', 'Progress and saved files', '逐项核对文件和原件去向'),
        'universal-control-linux': ('Layout', '多机布局', '2–8 computers · 3+ experimental', '双机共享，3–8 台为实验功能'),
    }
    guide_links = []
    for key, label in labels.items():
        if key == slug:
            continue
        detail = f'<span>{escape(label[2+zh])}</span>' if slug == 'index' else ''
        guide_links.append(f'<a href="{page(key,zh)}">{escape(label[zh])}{detail}</a>')
    links = ''.join(guide_links)
    if slug == 'index':
        main = (SITE/'index.html').read_text(encoding='utf-8').replace('@@guides', links)
        main = main.replace('@@source', SOURCE).replace('@@version', RELEASE).replace('@@windows', WINDOWS).replace('@@linux', LINUX).replace('@@appimage', APPIMAGE)
        structured = {'@type':'SoftwareApplication','name':'InputBridge','applicationCategory':'UtilitiesApplication',
                      'operatingSystem':['Windows','macOS','Linux X11'],'softwareVersion':RELEASE,'url':canonical,
                      'downloadUrl':SOURCE,
                      'inLanguage':['en','zh-Hans'],'license':REPO+'/blob/main/LICENSE','description':intro,'offers':{'@type':'Offer','price':0,'priceCurrency':'USD'}}
    else:
        header,des,*rows = GUIDES[slug]
        title,intro = header[zh],des[zh]
        content = ''.join(f'<h2>{escape(r[zh])}</h2><p>{escape(r[2+zh])}</p>' for r in rows)
        example = {'keyboard-mouse':'try-keys', 'scrolling':'try-wheel',
                   'finder-nautilus':'try'}.get(slug)
        preview = (f'<p class="preview"><a href="{home}#{example}">[[Try the demo|在线体验]] →</a></p>'
                   if example else '')
        main = f'''<main><article><a href="{home}#guides">[[Guides|使用指南]]</a>
        <h1>{escape(title)}</h1><p>{escape(intro)}</p>{preview}{content}
        <a class="solid" href="{home}#start">[[Set up InputBridge|开始使用 InputBridge]]</a></article>
        <section id="guides"><h2>[[More guides|更多指南]]</h2><div class="links">{links}</div></section></main>'''
        structured = {'@type':'TechArticle','headline':title,'description':intro,'url':canonical,'inLanguage':lang,
                      'author':{'@type':'Organization','name':'InputBridge','url':REPO}}
    if slug == 'index':
        structured.update(sameAs=REPO, image=URL + pick('card-en.jpg', 'card-zh.jpg'),
                          installUrl=canonical + '#start', softwareHelp={'@type':'WebPage', 'url':url('keyboard-mouse', zh)})
    structured['@context']='https://schema.org'
    name = 'InputBridge · ' + escape(title) if slug == 'index' else escape(title) + ' · InputBridge'
    html = f'''<!doctype html>
<html lang="{lang}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}</title><meta name="description" content="{escape(intro)}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" hreflang="en" href="{url(slug,False)}">
<link rel="alternate" hreflang="zh-Hans" href="{url(slug,True)}">
<link rel="alternate" hreflang="x-default" href="{url(slug,False)}">
<meta property="og:url" content="{canonical}"><meta property="og:title" content="{name}">
<meta property="og:site_name" content="InputBridge">
<meta property="og:locale" content="{pick('en_US','zh_CN')}">
<meta property="og:image:alt" content="[[One pointer crossing Windows, macOS and Linux X11 screens|一个鼠标指针穿过 Windows、macOS 和 Linux X11 三块屏幕]]">
<meta property="og:type" content="{('website' if slug == 'index' else 'article')}"><meta property="og:description" content="{escape(intro)}">
<meta property="og:image" content="{URL}{pick('card-en.jpg','card-zh.jpg')}" ><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="mark.png"><link rel="stylesheet" href="main.css">
<script type="application/ld+json">{json.dumps(structured,ensure_ascii=False)}</script></head>
<body>
<nav aria-label="[[Main|主导航]]">
<a class="logo" href="{home}"><img alt="" src="mark.png">InputBridge</a>
<div><a href="{home}#features">[[Features|功能]]</a><a href="{home}#start">[[Download|下载]]</a><a href="{REPO}">GitHub</a><a class="lang" href="{switch}" lang="{pick('zh-Hans','en')}">[[中文|EN]]</a></div></nav>
{main}
<footer><span>InputBridge · GPL-3.0-or-later</span><a href="{REPO}/releases/tag/v{RELEASE}">[[Release notes|发行说明]]</a>
<a href="{REPO}/issues">[[Help and feedback|问题反馈]]</a><a href="{REPO}">GitHub ↗</a></footer>
</body></html>'''
    return re.sub(r'\[\[([^|]+)\|([^\]]+)\]\]',lambda m:m[1+zh],html.replace('@@repo',REPO))


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    for retired in ('deskflow.html', 'deskflow-zh.html'):
        path = out/retired
        if path.is_file() and f'href="{URL}{retired}"' in path.read_text(encoding="utf-8"):
            path.unlink()
    for file in ['demo.js','main.css','mark.png','ridge.jpg','card-en.jpg','card-zh.jpg']:
        shutil.copyfile(SITE/file,out/file)
    for file in ['workspace.png','workspace-en.png']:
        shutil.copyfile(ROOT/'docs/images'/file,out/file)
    urls = []
    for slug in ['index',*GUIDES]:
        for zh in (False,True):
            name = page(slug,zh)
            (out/name).write_text(render(slug,zh),encoding='utf-8')
            urls.append('<url><loc>'+URL+('' if name=='index.html' else name)+'</loc></url>')
    (out/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+'\n'.join(urls)+'\n</urlset>\n')
    (out/f'{INDEXNOW_KEY}.txt').write_text(INDEXNOW_KEY, encoding='utf-8')
    (out/'.nojekyll').touch()


if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else SITE/'dist')

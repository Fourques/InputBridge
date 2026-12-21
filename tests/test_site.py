import json
import re
from html.parser import HTMLParser
from pathlib import Path
import runpy
import tempfile
import unittest
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links, self.ids, self.languages = [], set(), set()
        self.schema = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        if 'hreflang' in a:
            self.languages.add(a['hreflang'])
        for key in ('href', 'src'):
            if key in a:
                self.links.append(urlsplit(a[key]))

    def handle_data(self, data):
        if self.lasttag == 'script' and data.startswith('{'):
            self.schema = json.loads(data)


class SiteTests(unittest.TestCase):
    def test_bilingual_routes_and_privacy(self):
        generator = runpy.run_path(str(ROOT/'scripts/build_site.py'))
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for retired in ('deskflow.html', 'deskflow-zh.html'):
                (dest/retired).write_text(f'<link rel="canonical" href="{generator["URL"]}{retired}">')
            generator['build'](dest)
            key = generator['INDEXNOW_KEY']
            self.assertRegex(key, r'^[a-zA-Z0-9-]{8,128}$')
            self.assertEqual((dest/f'{key}.txt').read_text(encoding='utf-8'), key)
            pages = {}
            for p in dest.glob('*.html'):
                text = p.read_text(encoding='utf-8')
                self.assertNotIn('[[', text)
                self.assertNotIn('@@', text)
                self.assertNotIn('deskflow', text.lower())
                page = pages[p.name] = Page(text)
                self.assertEqual(page.languages, {'en','zh-Hans','x-default'})
                self.assertIn(page.schema['@type'], ('SoftwareApplication','TechArticle'))
            routes = {'index', 'keyboard-mouse', 'scrolling', 'finder-nautilus',
                      'screenshots', 'large-files', 'universal-control-linux'}
            self.assertEqual(set(pages), {slug + suffix for slug in routes
                                          for suffix in ('.html', '-zh.html')})
            for suffix in ('.html', '-zh.html'):
                home_links = {link.path for link in pages['index' + suffix].links}
                self.assertTrue({k + suffix for k in routes - {'index'}} <= home_links)
            version = pages['index.html'].schema['softwareVersion']
            for home in ('index.html', 'index-zh.html'):
                data = pages[home].schema
                self.assertEqual(data['softwareVersion'], version)
                self.assertEqual(version, runpy.run_path(str(ROOT/'inputbridge/__init__.py'))['__version__'])
                self.assertIn(generator['WINDOWS'], [link.geturl() for link in pages[home].links])
                self.assertTrue(generator['WINDOWS'].endswith(f'/v{version}/InputBridge-{version}-windows-x64.exe'))
                self.assertIn(generator['LINUX'], [link.geturl() for link in pages[home].links])
                self.assertTrue(generator['LINUX'].endswith(f'/v{version}/InputBridge-{version}-linux-amd64.deb'))
                self.assertIn(generator['APPIMAGE'], [link.geturl() for link in pages[home].links])
                self.assertTrue(generator['APPIMAGE'].endswith(f'/v{version}/InputBridge-{version}-x86_64.AppImage'))
                platforms = {'Windows', 'macOS', 'Linux X11'}
                self.assertEqual(set(data['operatingSystem']), platforms)
                for platform in platforms:
                    self.assertIn(platform, data['description'])
                self.assertTrue(any(link.path.endswith('/docs/Windows.md') for link in pages[home].links))
                self.assertTrue(data['downloadUrl'].endswith(f'/v{version}/InputBridge-{version}-source.tar.gz'))
                self.assertIn(data['downloadUrl'], [link.geturl() for link in pages[home].links])
            for name, page in pages.items():
                for link in page.links:
                    if link.scheme:
                        prefix = generator['REPO'] + '/blob/main/'
                        if link.geturl().startswith(prefix):
                            path = ROOT / unquote(link.geturl()[len(prefix):].split('#', 1)[0])
                            self.assertTrue(path.is_file(), path)
                            if link.fragment:
                                headings = re.findall(r'^#{1,6} (.+)$', path.read_text(encoding='utf-8'), re.M)
                                anchors = [re.sub(r'[^\w -]', '', h.lower()).replace(' ', '-') for h in headings]
                                self.assertIn(unquote(link.fragment), anchors, path)
                        self.assertEqual(link.scheme, 'https')
                        continue
                    target = link.path or name
                    self.assertTrue((dest/target).is_file(),target)
                    if link.fragment:
                        self.assertIn(link.fragment, pages[target].ids)
            urls = {element[0].text for element in ET.parse(dest/'sitemap.xml').getroot()}
            self.assertEqual(urls, {p.schema['url'] for p in pages.values()})
            js = (dest/'demo.js').read_text(encoding='utf-8')
            for token in ['navigator.clipboard', 'fetch(', 'XMLHttpRequest', 'localStorage', 'sendBeacon', 'FileReader']:
                self.assertNotIn(token, js)

    def test_windows_desktop_package_and_docs_agree(self):
        workflow = (ROOT/'.github/workflows/windows-native.yml').read_text(encoding='utf-8')
        installer = (ROOT/'packaging/windows.iss').read_text(encoding='utf-8')
        guide = (ROOT/'docs/Windows.md').read_text(encoding='utf-8')
        artifact = 'InputBridge-windows-x64'
        self.assertIn('name: ' + artifact, [line.strip() for line in workflow.splitlines()])
        self.assertIn('OutputBaseFilename=InputBridge-{#AppVersion}-windows-x64', installer.splitlines())
        self.assertIn(f'`{artifact}`', guide)
        self.assertIn('unsigned', guide.lower())

    def test_snapshot_excludes_source_and_escapes_referrers(self):
        metrics = runpy.run_path(str(ROOT/'scripts/traffic.py'))
        fixture = {'': {'stargazers_count':1, 'forks_count':0},
                   '/traffic/views':{'views':[], 'uniques':0},
                   '/traffic/clones':{'clones':[], 'uniques':0},
                   '/traffic/popular/referrers':[{'referrer':'<unknown>', 'count':2}],
                   '/releases/latest':{'tag_name':'test','assets':[
                       {'name':'source.tar.gz','download_count':42},
                       {'name':'sample.dmg','download_count':3},
                       {'name':'InputBridge-0.2.2-windows-x64.exe','download_count':2},
                       {'name':'InputBridge-x86_64.AppImage','download_count':3},
                       {'name':'inputbridge.deb','download_count':4},
                       {'name':'windows-sources.zip','download_count':11}]}}
        data = metrics['collect'](fixture.get)
        self.assertEqual(data['installers'],12)
        self.assertIn('&lt;unknown&gt;',metrics['report'](data))

    def test_cask_rejects_local_versions_and_invalid_hashes(self):
        cask = runpy.run_path(str(ROOT/'packaging/cask.py'))['cask']
        for version, sha in [('0.2.1.dev1','a'*64), ('0.2.1','local')]:
            with self.assertRaises(ValueError):
                cask(version,sha)
        self.assertIn('#{version}-macos-arm64.dmg',cask('1.0.0','a'*64))

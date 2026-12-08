#!/usr/bin/env python3
"""Check the prepared local release without contacting external services."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import xml.etree.ElementTree as ET
from release_paths import EXCLUDED_ROUTES, excluded_assets

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'dist'
class Page(HTMLParser):
    def __init__(self, source):
        super().__init__(); self.links=[]; self.ids=set(); self.meta={}; self.canonical=None; self.images=[]
        self.feed(source)
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if a.get('id'): self.ids.add(a['id'])
        if tag=='meta': self.meta[a.get('name',a.get('property',''))]=a.get('content','')
        if tag=='link' and a.get('rel')=='canonical': self.canonical=a.get('href')
        if tag=='img': self.images.append(a)
        for key in ('src','href','poster','data-manifest'):
            if a.get(key): self.links.append(a[key])
        if a.get('srcset'):
            self.links.extend(v.strip().split()[0] for v in a['srcset'].split(','))

def main():
    errors=[]; files=list(SITE.rglob('*.html')); pages={p:Page(p.read_text()) for p in files}
    if len(files)!=20: errors.append(f'Expected 19 public pages and one redirect; got {len(files)} HTML files')
    for path,page in pages.items():
        for key in ('description','og:title','og:description','og:image','og:url'):
            if not page.meta.get(key): errors.append(f'{path}: missing {key}')
        if not page.canonical: errors.append(f'{path}: missing canonical')
        for link in ('/company/', '/terms/', '/privacy/', '/privacy/#cookies', 'https://find-and-update.company-information.service.gov.uk/company/16852616'):
            if link not in page.links: errors.append(f'{path}: missing company or policy link {link}')
        if '—' in path.read_text(): errors.append(f'{path}: em dash')
        for img in page.images:
            if img.get('src') and ('alt' not in img or not img.get('width') or not img.get('height')):
                errors.append(f'{path}: image missing alt/dimensions: {img.get("src")}')
        for link in page.links:
            u=urlsplit(link)
            if u.scheme or u.netloc: continue
            target=(SITE/u.path.lstrip('/')) if u.path.startswith('/') else path.parent/u.path
            if not u.path: target=path
            if target.is_dir(): target=target/'index.html'
            target=target.resolve()
            if not target.exists(): errors.append(f'{path}: missing {link}')
            elif u.fragment and target.suffix=='.html':
                other=pages.get(target) or Page(target.read_text())
                if unquote(u.fragment) not in other.ids: errors.append(f'{path}: missing anchor {link}')
    for excluded in (*EXCLUDED_ROUTES,'GIZMET-INBOX'):
        if (SITE/excluded).exists(): errors.append(f'Excluded path present: {excluded}')
    for path in excluded_assets(SITE):
        errors.append(f'Excluded preview asset present: {path.relative_to(SITE)}')
    urls=[n.text for n in ET.parse(SITE/'sitemap.xml').findall('.//{*}loc')]
    if len(urls)!=19: errors.append('Sitemap must have 19 routes')
    service='https://gizmet.dev/proofhouse/'
    legacy=pages[SITE/'research/docuforge/index.html']
    if service not in urls or legacy.canonical!=service or legacy.meta.get('robots')!='noindex,follow':
        errors.append('Check the Proofhouse URL, sitemap and legacy redirect')
    if 'url=/proofhouse/' not in (SITE/'research/docuforge/index.html').read_text():
        errors.append('Legacy service link must redirect to /proofhouse/')
    if errors: raise SystemExit('\n'.join(errors))
    print(f'PASS: {len(files)} HTML files, metadata, local targets, image attributes, confidentiality guards and release exclusions.')
if __name__=='__main__': main()

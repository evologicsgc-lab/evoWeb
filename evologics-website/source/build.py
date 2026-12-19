"""Rebuild ../index.html from page.html: embeds the font, logo, renders and scripts.
Run from this folder:  python build.py   (needs Pillow: pip install pillow)"""
import base64, re, pathlib
HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
src = (HERE / 'page.html').read_text(encoding='utf-8')
src = src.replace('{{FONT}}', base64.b64encode((ROOT / 'assets/fonts/inter-latin-wght-normal.woff2').read_bytes()).decode())
WA = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2.2a9.7 9.7 0 0 0-8.4 14.6L2.3 21.7l5-1.3A9.7 9.7 0 1 0 12 2.2Zm0 17.7a8 8 0 0 1-4.1-1.1l-.3-.2-3 .8.8-2.9-.2-.3A8 8 0 1 1 12 19.9Zm4.4-6c-.2-.1-1.4-.7-1.7-.8-.2-.1-.4-.1-.5.1l-.8.9c-.1.2-.3.2-.5.1a6.6 6.6 0 0 1-3.3-2.9c-.2-.4.3-.4.7-1.3.1-.2 0-.3 0-.4l-.8-1.8c-.2-.5-.4-.4-.5-.4h-.5a.9.9 0 0 0-.7.3 2.8 2.8 0 0 0-.9 2.1 4.9 4.9 0 0 0 1 2.6 11.2 11.2 0 0 0 4.3 3.8c1.6.7 2.2.7 3 .6a2.6 2.6 0 0 0 1.7-1.2 2.1 2.1 0 0 0 .1-1.2c0-.1-.2-.2-.4-.3Z"/></svg>'
src = src.replace('{{WA_ICON}}', WA)
src = src.replace('{{FORGE}}', (HERE / 'forge.js').read_text(encoding='utf-8'))
src = src.replace('{{ENGINE}}', (HERE / 'laminar.js').read_text(encoding='utf-8'))
src = re.sub(r'\{\{SVG:([\w-]+)\}\}', lambda m: (ROOT / f'assets/logo/{m.group(1)}.svg').read_text().replace('<svg xmlns="http://www.w3.org/2000/svg"', '<svg aria-hidden="true" focusable="false"'), src)
src = re.sub(r'\{\{IMG:([\w-]+)\}\}', lambda m: 'data:image/webp;base64,' + base64.b64encode((ROOT / f'assets/renders/{m.group(1)}.webp').read_bytes()).decode(), src)
assert '{{' not in src, re.findall(r'\{\{[^}]+\}\}', src)
(ROOT / 'index.html').write_text(src, encoding='utf-8')
print('Built index.html', len(src) // 1024, 'KB')

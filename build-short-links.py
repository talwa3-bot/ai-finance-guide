"""Rebuild the short webinar pages from webinar/index.html. Run after every edit to that file."""
import re
from pathlib import Path
R = Path(__file__).parent
SRC = {'ai-privacy': '', 'w': '', 'tal': 'ai-finance', 'aifinance': 'ai-finance', 'asaf': 'legal-mind',
       'legalmind': 'legal-mind', 'ayala': 'up-security', 'upsecurity': 'up-security'}
page = (R / 'webinar/index.html').read_text(encoding='utf8')
page = re.sub(r'\b(src|href|poster)="(?=assets/|hall\.|page\.js)', r'\1="webinar/', page)
canon = '<link rel="canonical" href="https://talwa3-bot.github.io/ai-finance-guide/ai-privacy">\n'
for name, src in SRC.items():
    out = page.replace('</head>', canon + '</head>', 1)
    if src:
        out = out.replace('<html ', f'<html data-src="{src}" ', 1)
    (R / f'{name}.html').write_text(out, encoding='utf8')

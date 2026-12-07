"""Trim the blank margins the graph generators leave around their SVGs (keeps vertical spacing even in the README).
Safe to re-run; silently skips files whose header doesn't match."""
import re, sys, pathlib

def crop(path, new_viewbox, new_height):
    p = pathlib.Path(path)
    if not p.exists():
        return
    s = p.read_text()
    m = re.search(r'<svg\b[^>]*>', s)
    if not m:
        return
    tag = m.group(0)
    t = re.sub(r'viewBox="[^"]*"', f'viewBox="{new_viewbox}"', tag, count=1)
    t = re.sub(r'(?<![-\w])height="[^"]*"', f'height="{new_height}"', t, count=1)
    p.write_text(s.replace(tag, t, 1))

for name in sys.argv[1:]:
    if 'activity' in name:
        crop(name, '0 45 1200 155', 155)
    elif 'snake' in name:
        # snk's own viewBox already leaves room for the snake entering from
        # above and the eaten-cell stack under the grid. Cropping it here
        # clips both. calendar_labels.py sets the final frame.
        continue

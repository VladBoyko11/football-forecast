"""Find one section of a Markdown page by its anchor."""
import re

HEADING = re.compile(r'^(#{1,6}) +(.+?) *$', re.M)


def anchor(title):
    """Return the anchor of a heading the way GitHub builds it."""
    title = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', title)
    return re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')


def headings(text):
    """Return [(level, title, start)] of every heading."""
    return [(len(found[1]), found[2], found.start()) for found in HEADING.finditer(text)]


def section_of(text, wanted):
    """Return the section with its heading and everything below it. An unknown name lists what the page has."""
    found = headings(text)
    for index, (level, title, start) in enumerate(found):
        if anchor(title) == wanted:
            end = next((later for depth, _, later in found[index + 1:] if depth <= level), len(text))
            return text[start:end].strip()
    raise SystemExit(f'No section {wanted}. Sections: {", ".join(anchor(title) for _, title, _ in found)}')

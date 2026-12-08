import re

def tokenize(text):
    return [dict(text=m.group(), start=m.start(), end=m.end()) for m in re.finditer(r'\d+(?:[.,]\d+)?|[^\W\d_]+|[^\s]', text)]

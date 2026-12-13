"""Parse phpMyAdmin INSERT statements for selected WordPress tables into JSON."""
import json, re, sys

src, out = sys.argv[1], sys.argv[2]
TABLES = {"mf_posts", "mf_postmeta", "mf_terms", "mf_term_taxonomy",
          "mf_term_relationships", "mf_options", "mf_users"}

ESC = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", "Z": "\x1a", "b": "\b"}


def parse_values(s, i):
    """Parse '(..),(..);' starting at i. Yield tuples."""
    rows = []
    n = len(s)
    while i < n:
        while s[i] in " \n\r\t,":
            i += 1
        if s[i] == ";":
            return rows, i + 1
        assert s[i] == "(", s[i:i + 50]
        i += 1
        row = []
        while True:
            while s[i] in " \n\r\t":
                i += 1
            c = s[i]
            if c == "'":
                i += 1
                buf = []
                while True:
                    j = s.find("'", i)
                    k = s.find("\\", i)
                    if k != -1 and k < j:
                        buf.append(s[i:k])
                        e = s[k + 1]
                        buf.append(ESC.get(e, e))
                        i = k + 2
                        continue
                    if s[j + 1:j + 2] == "'":
                        buf.append(s[i:j] + "'")
                        i = j + 2
                        continue
                    buf.append(s[i:j])
                    i = j + 1
                    break
                row.append("".join(buf))
            else:
                m = re.compile(r"[^,)]*").match(s, i)
                tok = m.group(0).strip()
                i = m.end()
                row.append(None if tok == "NULL" else tok)
            while s[i] in " \n\r\t":
                i += 1
            if s[i] == ",":
                i += 1
                continue
            assert s[i] == ")"
            i += 1
            break
        rows.append(row)
    return rows, i


s = open(src, encoding="utf-8").read()
data = {}
pat = re.compile(r"INSERT INTO `(\w+)` \(([^)]*)\) VALUES")
pos = 0
while True:
    m = pat.search(s, pos)
    if not m:
        break
    t = m.group(1)
    cols = [c.strip(" `") for c in m.group(2).split(",")]
    rows, pos = parse_values(s, m.end())
    if t in TABLES:
        data.setdefault(t, []).extend(dict(zip(cols, r)) for r in rows)
for t, v in data.items():
    print(t, len(v))
json.dump(data, open(out, "w"))

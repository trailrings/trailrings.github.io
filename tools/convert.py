"""Convert WordPress posts/pages (parsed db.json) to Jekyll markdown + compressed images."""
import json, os, re, sys, html, shutil, collections
from concurrent.futures import ProcessPoolExecutor
from bs4 import BeautifulSoup, NavigableString, Comment
from markdownify import MarkdownConverter

DB, UPLOADS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
MAX_EDGE = int(os.environ.get("MAX_EDGE", 1600))
QUALITY = int(os.environ.get("QUALITY", 80))
NL = ""  # sentinel for source newlines (wpautop emulation)

d = json.load(open(DB))
posts = {p["ID"]: p for p in d["mf_posts"]}
meta = collections.defaultdict(dict)
for m in d["mf_postmeta"]:
    meta[m["post_id"]][m["meta_key"]] = m["meta_value"]
terms = {t["term_id"]: t for t in d["mf_terms"]}
tt = {t["term_taxonomy_id"]: t for t in d["mf_term_taxonomy"]}
post_terms = collections.defaultdict(lambda: collections.defaultdict(list))
for r in d["mf_term_relationships"]:
    t = tt.get(r["term_taxonomy_id"])
    if t:
        post_terms[r["object_id"]][t["taxonomy"]].append(terms[t["term_id"]]["name"])

SKIP_PAGES = {"contact", "modulo-contatti"}
PAGE_CATEGORY = {"lario": "Lario", "valsassina": "Valsassina", "orobie-bergamasche": "Orobie",
                 "valtellina": "Valtellina", "altro": "Altro", "in-viaggio": "E non solo"}
NAV_ORDER = ["lario", "valsassina", "orobie-bergamasche", "valtellina", "altro", "in-viaggio"]
items = [p for p in posts.values() if p["post_status"] == "publish"
         and (p["post_type"] == "post" or (p["post_type"] == "page" and p["post_name"] not in SKIP_PAGES))]
slugs = {p["post_name"] for p in items}

images = {}   # source rel path -> output rel path
files = {}    # non-image source rel path -> output rel path
missing = set()
IMG_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp")
UP_RE = re.compile(r"^(?:https?:)?//(?:www\.)?trailrings\.it/wp-content/uploads/|^/?wp-content/uploads/")


def clean_url(u):
    return html.unescape(u).replace("\\&quot;", "").replace('\\"', "").replace("&quot;", "").strip().strip('"').replace("http://http://", "http://")


def upload_rel(u):
    u = clean_url(u)
    if UP_RE.search(u):
        return UP_RE.sub("", u).split("?")[0].split("#")[0]
    return None


def best_source(rel):
    """Prefer the original upload over WP-generated -WxH thumbnails."""
    stem, ext = os.path.splitext(rel)
    cands = [re.sub(r"-\d+x\d+$", "", stem) + ext, rel, stem + ".jpg"]
    if not ext:  # broken links like IMG_5555jpg
        cands.append(re.sub(r"(jpe?g|png)$", r".\1", rel))
    for c in cands:
        if os.path.isfile(os.path.join(UPLOADS, c)):
            return c
    return None


def image_url(u):
    rel = upload_rel(u)
    if rel is None:
        return clean_url(u)
    src = best_source(rel)
    if src is None:
        missing.add(rel)
        return "/assets/uploads/" + rel
    if src.lower().endswith(IMG_EXT):
        outp = os.path.splitext(src)[0] + (".png" if src.lower().endswith(".png") else ".jpg")
        images[src] = outp
        return "/assets/uploads/" + outp
    files[src] = src
    return "/assets/uploads/" + src


def link_url(u):
    u = clean_url(u)
    rel = upload_rel(u)
    if rel is not None:
        return image_url(u)
    m = re.match(r"^(?:https?:)?//(?:www\.)?trailrings\.it(/.*)?$", u)
    if m:
        path = m.group(1) or "/"
        s = path.strip("/").split("/")[-1] if path.strip("/") else ""
        return "/" + (s + "/" if s else "")
    return u


def youtube(url):
    m = re.search(r"(?:v=|youtu\.be/|embed/)([\w-]{11})", url)
    if not m:
        return f"<p><a href=\"{url}\">{url}</a></p>"
    return (f'<p>@@YT:{m.group(1)}@@</p>')


def preprocess(raw):
    s = raw.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"<!--/?themify_builder_static-->", "", s)
    s = re.sub(r"<!-- /?wp:[^>]*-->", "", s)
    s = re.sub(r"\[embed[^\]]*\](.*?)\[/embed\]", lambda m: youtube(m.group(1)), s, flags=re.S)
    s = re.sub(r"^\s*(https?://(?:www\.)?(?:youtube\.com|youtu\.be)/\S+)\s*$", lambda m: youtube(m.group(1)), s, flags=re.M)

    def cap(m):
        inner = m.group(2)
        mm = re.match(r"(.*>)([^<>]*)$", inner, re.S)
        body, text = (mm.group(1), mm.group(2)) if mm else (inner, "")
        return f'<figure>{body}<figcaption>{text.strip()}</figcaption></figure>'
    s = re.sub(r"\[caption([^\]]*)\](.*?)\[/caption\]", cap, s, flags=re.S)
    s = re.sub(r"\[/?[a-z_-]+(?: [^\]]*)?\]", "", s)  # drop remaining shortcodes
    # wpautop emulation: keep newlines that sit in text (not between block tags)
    s = re.sub(r"(</?(?:div|dl|dt|dd|figure|figcaption|ul|ol|li|h\d|p|iframe|noscript)[^>]*>)\s*\n\s*", r"\1", s)
    s = re.sub(r"\s*\n\s*(</?(?:div|dl|dt|dd|figure|figcaption|ul|ol|li|h\d|p|iframe|noscript)[^>]*>)", r"\1", s)
    return s.replace("\n", NL)


def figure_md(img, link, caption):
    src = img.get("src") or img.get("data-src") or ""
    lr = upload_rel(link) if link else None
    target = link if lr and lr.lower().endswith(IMG_EXT) and best_source(lr) else src
    url = image_url(target)
    alt = (caption or img.get("alt") or "").replace("[", "(").replace("]", ")").replace(NL, " ").strip()
    md = f"![{alt}]({url})"
    if caption:
        md += f"\n*{caption.replace(NL, ' ').strip()}*"
    return md


def transform(soup):
    blocks = []

    def placeholder(md):
        blocks.append(md)
        return f"@@BLOCK{len(blocks) - 1}@@"

    for n in soup.find_all(string=lambda t: isinstance(t, Comment)):
        n.extract()
    for n in soup.find_all(["noscript", "script", "style"]):
        n.decompose()
    for ifr in soup.find_all("iframe"):
        src = ifr.get("src") or ifr.get("data-src") or ""
        if "youtube" in src:
            ifr.replace_with(NavigableString(BeautifulSoup(youtube(src), "html.parser").get_text()))
        else:
            ifr.replace_with(NavigableString(placeholder(str(ifr))))
    # captioned images: <dl class=wp-caption> (inside div.mceTemp) and <figure>
    for fig in soup.find_all(["dl", "figure"]):
        img = fig.find("img")
        if not img:
            continue
        a = img.find_parent("a")
        capn = fig.find(["dd", "figcaption"])
        caption = capn.get_text(" ", strip=True) if capn else ""
        fig.replace_with(NavigableString(NL * 2 + placeholder(figure_md(img, a.get('href') if a else None, caption)) + NL * 2))
    for img in soup.find_all("img"):
        a = img.find_parent("a")
        md = figure_md(img, a.get("href") if a else None, "")
        (a if a and len(a.find_all("img")) == 1 and not a.get_text(strip=True) else img).replace_with(
            NavigableString(NL * 2 + placeholder(md) + NL * 2))
    for a in soup.find_all("a"):
        if a.get("href"):
            if re.search(r"trailrings\.it/?\?s=", a["href"]):  # WP search: no equivalent on a static site
                a.unwrap()
                continue
            a["href"] = link_url(a["href"])
    for div in soup.find_all("div", class_="mceTemp"):
        div.unwrap()
    return blocks


class MD(MarkdownConverter):
    pass


def to_markdown(raw):
    soup = BeautifulSoup(preprocess(raw), "html.parser")
    blocks = transform(soup)
    md = MD(heading_style="ATX", bullets="-", escape_underscores=False, escape_asterisks=False).convert_soup(soup)
    md = re.sub(r"[ \t]*(%s[ \t]*){2,}" % NL, "\n\n", md)
    md = re.sub(r"[ \t]*%s[ \t]*" % NL, "  \n", md)
    md = re.sub(r"@@BLOCK(\d+)@@", lambda m: blocks[int(m.group(1))], md)
    md = re.sub(r"@@YT:([\w-]+)@@",
                lambda m: f'\n\n<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{m.group(1)}" '
                          f'title="YouTube video" allowfullscreen loading="lazy"></iframe></div>\n\n', md)
    md = re.sub(r"[ \t]+\n\n", "\n\n", md)
    md = re.sub(r"\n[ \t]+\n", "\n\n", md)
    md = re.sub(r"\n{3,}", "\n\n", md)
    md = re.sub(r"(?m)^(#+ .*?)  $", r"\1", md)
    return md.strip() + "\n"


def yaml_str(s):
    return json.dumps(html.unescape(s or "").strip(), ensure_ascii=False)


def featured(pid):
    tid = meta[pid].get("_thumbnail_id")
    if tid and tid in meta and meta[tid].get("_wp_attached_file"):
        return image_url("/wp-content/uploads/" + meta[tid]["_wp_attached_file"])
    return None


os.makedirs(os.path.join(OUT, "_posts"), exist_ok=True)
os.makedirs(os.path.join(OUT, "_pages"), exist_ok=True)
report = []
for p in sorted(items, key=lambda p: p["post_date"]):
    pid, slug = p["ID"], p["post_name"]
    body = to_markdown(p["post_content"])
    fm = ["---", "layout: " + ("post" if p["post_type"] == "post" else "page"),
          "title: " + yaml_str(p["post_title"]),
          "date: " + p["post_date"], "permalink: /" + slug + "/"]
    if p["post_type"] == "page" and pid == "31":
        fm[-1] = "permalink: /"
        fm[1] = "layout: home"
    if slug in PAGE_CATEGORY and p["post_type"] == "page":
        fm[1] = "layout: category"
        fm.append("category: " + yaml_str(PAGE_CATEGORY[slug]))
        fm.append(f"nav_order: {NAV_ORDER.index(slug) + 1}")
    desc = meta[pid].get("_aioseo_description") or meta[pid].get("_aioseop_description") or p["post_excerpt"]
    if desc and "#" not in desc:
        fm.append("description: " + yaml_str(desc))
    img = featured(pid)
    if img:
        fm.append("image: " + img)
    cats = post_terms[pid].get("category", [])
    tags = post_terms[pid].get("post_tag", [])
    if cats:
        fm.append("categories: " + json.dumps([html.unescape(c) for c in cats], ensure_ascii=False))
    if tags:
        fm.append("tags: " + json.dumps([html.unescape(t) for t in tags], ensure_ascii=False))
    fm.append("---")
    if p["post_type"] == "post":
        path = os.path.join(OUT, "_posts", f"{p['post_date'][:10]}-{slug}.md")
    else:
        path = os.path.join(OUT, "_pages" if pid != "31" else "", f"{slug if pid != '31' else 'index'}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(fm) + "\n\n" + body)
    report.append((p["post_type"], slug))

print("written", collections.Counter(t for t, _ in report))
print("images", len(images), "files", len(files), "missing", sorted(missing))
json.dump({"images": images, "files": files, "missing": sorted(missing)}, open(os.path.join(os.path.dirname(DB), "assets.json"), "w"), indent=1)

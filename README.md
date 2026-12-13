# Trail Rings

Blog di trail running, migrato da WordPress (trailrings.it) a GitHub Pages con Jekyll (tema minima).

## Struttura

- `_posts/` – articoli in Markdown (151), un file per articolo; `permalink` mantiene gli URL originali (`/<slug>/`)
- `_pages/` – pagine delle zone (Lario, Valsassina, Orobie, Valtellina, Altro, In viaggio): elencano gli articoli della categoria corrispondente
- `index.md` – home page
- `assets/uploads/` – immagini compresse e tracce GPX, stessa struttura `AAAA/MM/` di `wp-content/uploads`
- `tools/` – script usati per la conversione

## Rigenerare dal backup WordPress

```sh
python3 -m venv venv && venv/bin/pip install pillow markdownify beautifulsoup4
venv/bin/python tools/parse_sql.py backup/Sql1679590_1.sql db.json
venv/bin/python tools/convert.py db.json backup/wp-content/uploads .
MAX_EDGE=1600 QUALITY=80 venv/bin/python tools/compress.py assets.json backup/wp-content/uploads assets/uploads
```

`compress.py` ridimensiona ogni immagine al lato lungo massimo `MAX_EDGE` px, la ricomprime in JPEG con qualità `QUALITY`,
applica la rotazione EXIF e rimuove i metadati (incluse le coordinate GPS).

## Anteprima locale

```sh
bundle install
bundle exec jekyll serve
```

## TODO

- [ ] **Pagina contatti**: il modulo Contact Form 7 (`/modulo-contatti/`) non funziona su un sito statico ed è stato escluso. Valutare un servizio esterno (es. Formspree) o un semplice link email.
- [ ] **GPX mancante**: `roccadicalascio.gpx` non è presente nel backup; il link GPX in `_posts/2023-01-08-nel-parco-del-gran-sasso.md` è rotto (lo era già sul sito originale).
- [ ] **Link interno rotto**: `/anello-del-resegone/` in `_posts/2021-04-26-periplo-della-valle-imagna.md` non corrisponde a nessun articolo (rotto anche sul sito originale). Probabilmente va puntato a uno degli articoli sul Resegone.
- [ ] **Link di ricerca WordPress**: due link a risultati di ricerca (`?s=kima` in `_posts/2022-06-06-gianetti-omio.md`, `?s=sentiero+delle+orobie+occidentali` in `_posts/2025-08-21-anello-val-gerola.md`) sono stati convertiti in testo semplice. Si potrebbero sostituire con pagine per tag o link agli articoli pertinenti.
- [ ] **Contenuti demo del tema**: gli "event" e "portfolio" demo di Themify (2015) non sono stati migrati perché non erano contenuti reali.
- [ ] **Build locale**: non ancora verificata con Jekyll (la Ruby di sistema 2.6 è troppo vecchia per la gem `github-pages`; serve ad es. `brew install ruby`).

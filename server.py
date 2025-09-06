import os, re, io, csv
from dotenv import load_dotenv
from flask import Flask, request, jsonify, Response
from exa_py import Exa

# --- yardimci fonksiyonlar ---
def clean(s):
    s = s or ""
    s = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", s)               # [link](url) -> link
    s = re.sub(r"`{1,3}.*?`", "", s)                          # `code`
    s = re.sub(r"\*{1,3}|_{1,3}|#{1,6}|>{1,3}", "", s)        # markdown isaretleri
    s = re.sub(r"\s+", " ", s)
    return s.strip()

def getfield(item, key):
    return getattr(item, key) if hasattr(item, key) else (item.get(key) if isinstance(item, dict) else None)

def read_results(res):
    return getattr(res, "results", None) or (res.get("results", []) if isinstance(res, dict) else [])

# --- Exa ---
load_dotenv()
api_key = os.getenv("EXA_API_KEY")
if not api_key:
    raise SystemExit("EXA_API_KEY bulunamadı. .env dosyasını kontrol et.")
exa = Exa(api_key)

app = Flask(__name__)

# ------------ API: /search ------------
@app.get("/search")
def search():
    q   = request.args.get("q", "").strip()
    cat = request.args.get("category", "").strip()           # örn: pdf, github, news, research paper
    inc = [x.strip() for x in request.args.get("include", "").split(",") if x.strip()]
    exc = [x.strip() for x in request.args.get("exclude", "").split(",") if x.strip()]
    sdt = request.args.get("start", "").strip()              # YYYY-MM-DD
    edt = request.args.get("end", "").strip()
    try:
        num = int(request.args.get("num", "5"))
    except:
        num = 5

    if not q:
        return jsonify({"error": "q required"}), 400

    # Önce snake_case param isimleriyle dene (exa-py için)
    kwargs = {"text": True, "num_results": num}
    if cat: kwargs["category"] = cat
    if inc: kwargs["include_domains"] = inc
    if exc: kwargs["exclude_domains"] = exc
    if sdt: kwargs["start_published_date"] = sdt
    if edt: kwargs["end_published_date"] = edt

    try:
        r = exa.search_and_contents(q, **kwargs)
    except TypeError:
        # bazı sürümler camelCase bekleyebilir: ikinci deneme
        kwargs2 = {"text": True, "numResults": num}
        if cat: kwargs2["category"] = cat
        if inc: kwargs2["includeDomains"] = inc
        if exc: kwargs2["excludeDomains"] = exc
        if sdt: kwargs2["startPublishedDate"] = sdt
        if edt: kwargs2["endPublishedDate"] = edt
        r = exa.search_and_contents(q, **kwargs2)

    results = read_results(r)
    out = []
    for it in results:
        title = clean(getfield(it, "title") or getfield(it, "url") or "")
        url   = getfield(it, "url") or ""
        text  = clean(getfield(it, "text") or "")
        out.append({"title": title, "url": url, "snippet": text[:500]})
    return jsonify(out)

# ------------ API: /export (CSV indir) ------------
@app.get("/export")
def export_csv():
    q   = request.args.get("q", "").strip()
    cat = request.args.get("category", "").strip()
    inc = [x.strip() for x in request.args.get("include", "").split(",") if x.strip()]
    exc = [x.strip() for x in request.args.get("exclude", "").split(",") if x.strip()]
    sdt = request.args.get("start", "").strip()
    edt = request.args.get("end", "").strip()
    try:
        num = int(request.args.get("num", "5"))
    except:
        num = 5

    if not q:
        return jsonify({"error": "q required"}), 400

    kwargs = {"text": True, "num_results": num}
    if cat: kwargs["category"] = cat
    if inc: kwargs["include_domains"] = inc
    if exc: kwargs["exclude_domains"] = exc
    if sdt: kwargs["start_published_date"] = sdt
    if edt: kwargs["end_published_date"] = edt
    try:
        r = exa.search_and_contents(q, **kwargs)
    except TypeError:
        kwargs2 = {"text": True, "numResults": num}
        if cat: kwargs2["category"] = cat
        if inc: kwargs2["includeDomains"] = inc
        if exc: kwargs2["excludeDomains"] = exc
        if sdt: kwargs2["startPublishedDate"] = sdt
        if edt: kwargs2["endPublishedDate"] = edt
        r = exa.search_and_contents(q, **kwargs2)

    results = read_results(r)

    # CSV oluştur
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Title", "URL", "Snippet"])
    for it in results:
        title = clean(getfield(it, "title") or getfield(it, "url") or "")
        url   = getfield(it, "url") or ""
        text  = clean(getfield(it, "text") or "")
        w.writerow([title, url, text[:1000]])
    data = buf.getvalue().encode("utf-8-sig")  # Excel dostu BOM
    buf.close()
    return Response(
        data,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=search_export.csv"}
    )

# ------------ Basit arayüz: / ------------
@app.get("/")
def home():
    return """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8"/>
    <title>Exa Mini Arama</title>
    <style>
      body { font-family: Arial, sans-serif; max-width: 900px; margin: 32px auto; }
      input, select, button { font-size: 14px; padding: 8px; margin: 4px; }
      .row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
      .card { border: 1px solid #ddd; padding: 12px; margin: 10px 0; border-radius: 8px; }
      .url { color:#666; font-size: 13px; }
    </style>
  </head>
  <body>
    <h1>Exa Mini Arama</h1>
    <div class="row">
      <input id="q" placeholder="Sorgu" size="40"/>
      <select id="category">
        <option value="">(kategori yok)</option>
        <option value="pdf">pdf</option>
        <option value="github">github</option>
        <option value="news">news</option>
        <option value="research paper">research paper</option>
      </select>
      <input id="include" placeholder="include domains (virgülle)" size="28"/>
      <input id="exclude" placeholder="exclude domains (virgülle)" size="28"/>
      <input id="start" type="date"/>
      <input id="end" type="date"/>
      <input id="num" type="number" min="1" max="20" value="5" style="width:80px"/>
    </div>
    <div class="row">
      <button id="go">Ara</button>
      <button id="csv">CSV indir</button>
    </div>
    <div id="out"></div>

    <script>
      function buildParams() {
        const p = new URLSearchParams();
        const q = document.getElementById('q').value.trim();
        if (!q) return null;
        p.set('q', q);
        const cat = document.getElementById('category').value;
        const inc = document.getElementById('include').value.trim();
        const exc = document.getElementById('exclude').value.trim();
        const sdt = document.getElementById('start').value;
        const edt = document.getElementById('end').value;
        const num = document.getElementById('num').value || '5';
        if (cat) p.set('category', cat);
        if (inc) p.set('include', inc);
        if (exc) p.set('exclude', exc);
        if (sdt) p.set('start', sdt);
        if (edt) p.set('end', edt);
        p.set('num', num);
        return p;
      }

      async function run() {
        const params = buildParams();
        if (!params) return alert('Lütfen bir sorgu yaz');
        const res = await fetch('/search?' + params.toString());
        const data = await res.json();
        const out = document.getElementById('out');
        out.innerHTML = '';
        if (Array.isArray(data)) {
          for (const it of data) {
            const d = document.createElement('div');
            d.className = 'card';
            d.innerHTML = '<div><a target="_blank" href="'+it.url+'"><b>'
                + (it.title || it.url) + '</b></a></div>'
                + '<div class="url">'+it.url+'</div>'
                + '<p>'+ (it.snippet || '').replace(/</g,'&lt;') +'</p>';
            out.appendChild(d);
          }
        } else {
          out.textContent = JSON.stringify(data);
        }
      }

      function downloadCSV() {
        const params = buildParams();
        if (!params) return alert('Lütfen bir sorgu yaz');
        window.location = '/export?' + params.toString();
      }

      document.getElementById('go').onclick = run;
      document.getElementById('csv').onclick = downloadCSV;
      document.getElementById('q').addEventListener('keydown', e => { if (e.key==='Enter') run(); });
    </script>
  </body>
</html>
"""
if __name__ == "__main__":
    app.run(port=3000, debug=True)

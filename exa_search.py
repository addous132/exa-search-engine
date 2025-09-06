import os, re
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from exa_py import Exa

def clean(s):
    s = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", s or "")
    s = re.sub(r"\*{1,3}|_{1,3}|#{1,6}|>{1,3}|`{1,3}.*?`", "", s)
    return re.sub(r"\s+", " ", s).strip()

load_dotenv()
exa = Exa(os.getenv("EXA_API_KEY"))
app = Flask(__name__)

@app.get("/search")
def search():
    q = request.args.get("q", "")
    if not q: return jsonify({"error":"q required"}), 400
    r = exa.search_and_contents(q, text=True, num_results=5)
    results = getattr(r, "results", None) or r.get("results", [])
    out = []
    for it in results:
        title = getattr(it,"title",None) or (it.get("title") if isinstance(it,dict) else "")
        url   = getattr(it,"url",None)   or (it.get("url")   if isinstance(it,dict) else "")
        text  = getattr(it,"text",None)  or (it.get("text")  if isinstance(it,dict) else "")
        out.append({"title": clean(title), "url": url, "snippet": clean(text)[:500]})
    return jsonify(out)

if __name__ == "__main__":
    app.run(port=3000, debug=True)

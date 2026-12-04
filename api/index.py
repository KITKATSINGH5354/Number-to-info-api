"""KITKAT SINGH - API Connector (simple version, Vercel ready)."""
import hmac
import ipaddress
import json
import os
import re
import socket
import time
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import requests
from flask import Flask, Response, jsonify, request

# ============================ SETTINGS (keep your GitHub repo PRIVATE) ============================
# Your API URLs, tried in order. The first one that returns real data is used.
# To change an API: edit the URL here, save on GitHub, Vercel redeploys by itself.
API_URLS = [
    "https://api.naxupdate.workers.dev/api/number-info?key=Amit-Nishad50&number=9876543210",
]
ADMIN_PASSWORD = "rajpankaj5354@gmali.com"   # dashboard password
CLIENT_KEYS = ["7070107596"]                 # key your users send: /number?key=7070107596&num=...
EXTRA_STRIP_KEYS = []                        # more old-branding field names to remove
KEEP_KEYS = []                               # real data fields that must never be removed
# ==================================================================================================

BRAND = {
    "studio": "KITKAT SINGH",
    "owner": "KITKAT SINGH",
    "developer": "KITKAT SINGH",
    "telegram": "@kitkat_singh_tg",
    "channel": "https://t.me/kitkat_singh_official",
}
ALIASES = {"num", "number", "mobile", "phone", "mob", "no", "msisdn"}
SAFE_STRIP = {"credit", "credits", "creditby", "creditsby", "productionby", "poweredby", "madeby",
              "developedby", "designedby", "apiby", "branding", "telegram", "telegramchannel",
              "joinchannel", "channelurl", "studio"}
AMBIGUOUS = {"owner", "developer", "dev", "channel", "author"}  # may be real data: top level only

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.sort_keys = False


class ApiError(Exception):
    def __init__(self, msg, status=400):
        super().__init__(msg)
        self.msg, self.status = msg, status


@app.errorhandler(ApiError)
def _err(e):
    return jsonify({"success": False, "error": e.msg}), e.status


@app.errorhandler(404)
def _nf(_):
    return jsonify({"success": False, "error": "Not found. Routes: /number, /registration, /fetch"}), 404


# ------------------------------------------------------------------ helpers
def _norm(k):
    return re.sub(r"[^a-z0-9]", "", str(k).lower())


def is_secret(name):
    return bool(re.search(r"key|token|secret|pass|auth|sign", str(name).lower()))


def _looks_brand(v):
    return isinstance(v, str) and bool(re.search(r"t\.me/|telegram\.me/|^\s*@\w+|https?://", v, re.I))


def scrub(obj, depth=0):
    """Remove old branding fields, keep every real data field."""
    keep = {_norm(k) for k in KEEP_KEYS}
    extra = {_norm(k) for k in EXTRA_STRIP_KEYS}
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            n = _norm(k)
            if n in keep:
                out[k] = scrub(v, depth + 1)
            elif n in SAFE_STRIP or n in extra:
                continue
            elif n in AMBIGUOUS and (depth == 0 or _looks_brand(v)):
                continue
            else:
                out[k] = scrub(v, depth + 1)
        return out
    if isinstance(obj, list):
        return [scrub(i, depth + 1) for i in obj]
    return obj


def redact(text, url):
    for k, v in parse_qsl(urlsplit(url).query, keep_blank_values=True):
        if is_secret(k) and len(v) >= 3:
            text = text.replace(v, "***")
    return text


def redact_obj(obj, url):
    return json.loads(redact(json.dumps(obj, ensure_ascii=False), url))


def merge_params(url, extra):
    """Keep the URL exactly as written; only add/override what the caller sends."""
    if not extra:
        return url
    p = urlsplit(url)
    names = {k for k, _ in extra}
    kept = [x for x in p.query.split("&") if x and x.split("=", 1)[0] not in names]
    kept += [urlencode([kv]) for kv in extra]
    return urlunsplit((p.scheme, p.netloc, p.path, "&".join(kept), ""))


# ------------------------------------------------------------------ security
def validate_url(u):
    u = (u or "").strip()
    p = urlsplit(u)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ApiError("Invalid URL. It must start with https:// and include a host.")
    if p.username or p.password:
        raise ApiError("Credentials inside the host part of the URL are not allowed.")
    if os.environ.get("ALLOW_PRIVATE") == "1":  # only used by the local tests
        return u
    host = p.hostname.lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ApiError("Localhost / private URLs are blocked for security.")
    try:
        infos = socket.getaddrinfo(host, p.port or (443 if p.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ApiError("Host not found. Check the API URL.")
    for info in infos:
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ApiError("Localhost / private IP URLs are blocked for security.")
    return u


def upstream_get(url):
    cur, t0 = url, time.time()
    for _ in range(4):
        validate_url(cur)
        try:
            r = requests.get(cur, timeout=(5, 20), allow_redirects=False, stream=True,
                             headers={"User-Agent": "KITKAT-SINGH-Connector/1.0", "Accept": "*/*"})
        except requests.exceptions.Timeout:
            raise ApiError("The API did not respond in time (timeout).", 504)
        except requests.exceptions.RequestException as e:
            raise ApiError("Could not connect to the API: " + type(e).__name__, 502)
        if r.is_redirect and r.headers.get("Location"):
            cur = urljoin(cur, r.headers["Location"])
            continue
        size, chunks = 0, []
        for c in r.iter_content(65536):
            size += len(c)
            if size > 2 * 1024 * 1024:
                raise ApiError("API response is too large.", 502)
            chunks.append(c)
        text = b"".join(chunks).decode(r.encoding or "utf-8", errors="replace")
        return {"status": r.status_code, "text": text, "ctype": r.headers.get("Content-Type", ""),
                "ms": int((time.time() - t0) * 1000)}
    raise ApiError("Too many redirects from the API.", 502)


def shape(res):
    """(format, payload): old branding removed, KITKAT SINGH branding added."""
    try:
        data = json.loads(res["text"])
    except ValueError:
        return ("html/xml" if res["text"].lstrip()[:1] == "<" else "text"), res["text"]
    data = scrub(data)
    if not isinstance(data, dict):
        data = {"data": data}
    data["kitkat_singh"] = dict(BRAND)
    return "json", data


def _empty(v):
    return v in (None, "", [], {})


def is_good(res, fmt, payload):
    """True when the API really returned data (not an error / empty answer)."""
    if not (200 <= res["status"] < 300):
        return False
    if fmt != "json":
        return bool(str(payload).strip())
    d = {k: v for k, v in payload.items() if k != "kitkat_singh"}
    if not d:
        return False
    if d.get("success") is False or str(d.get("status", "")).lower() in ("error", "fail", "failed", "false"):
        return False
    if d.get("error") and len(d) <= 3:
        return False
    holders = [d[k] for k in ("result", "results", "data") if k in d]
    return not (holders and all(_empty(h) for h in holders))


# ------------------------------------------------------------------ public API
@app.route("/number")
@app.route("/registration")
@app.route("/fetch")
def public_fetch():
    if CLIENT_KEYS:
        given = request.args.get("key", "").encode()
        if not any(hmac.compare_digest(given, k.encode()) for k in CLIENT_KEYS):
            raise ApiError("Invalid or missing key.", 401)
    if not API_URLS:
        raise ApiError("No API URL set. Add one in API_URLS (api/index.py).", 503)
    base_extra = []
    for k, v in request.args.items():
        if (CLIENT_KEYS and k == "key") or is_secret(k):
            continue  # callers can never swap the secret key stored in the API URL
        base_extra.append((k[:50], v[:300]))
    result, last_err = None, None
    for base in API_URLS:  # first API that returns real data wins
        bp = {k for k, _ in parse_qsl(urlsplit(base).query, keep_blank_values=True)}
        tgt = [k for k in bp if k.lower() in ALIASES and not is_secret(k)]
        extra = base_extra
        if len(tgt) == 1:
            extra = [(tgt[0] if (k.lower() in ALIASES and k not in bp) else k, v) for k, v in base_extra]
        url = merge_params(base, extra[:10])
        try:
            res = upstream_get(url)
        except ApiError as e:
            last_err = e
            continue
        fmt, payload = shape(res)
        result = (res, fmt, payload, url)
        if is_good(res, fmt, payload):
            break
    if result is None:
        raise last_err
    res, fmt, payload, url = result
    if fmt != "json":
        out = Response(redact(payload, url), status=res["status"], mimetype="text/plain")
    else:
        payload = redact_obj(payload, url)
        if res["status"] >= 400:
            msg = ("Upstream API denied the request (extra authentication required)."
                   if res["status"] in (401, 403) else f"Upstream API returned HTTP {res['status']}.")
            payload = {"success": False, "error": msg, "upstream_status": res["status"], "response": payload}
        out = jsonify(payload)
        out.status_code = res["status"]
    out.headers["Cache-Control"] = "no-store"
    out.headers["Access-Control-Allow-Origin"] = "*"
    return out


# ------------------------------------------------------------------ dashboard
def need_admin():
    if not hmac.compare_digest(request.headers.get("X-Admin-Password", "").encode(), ADMIN_PASSWORD.encode()):
        time.sleep(0.5)
        raise ApiError("Wrong admin password.", 401)


@app.get("/admin/info")
def admin_info():
    need_admin()
    return jsonify({"success": True, "urls": API_URLS})


@app.post("/admin/test")
def admin_test():
    need_admin()
    u = ((request.get_json(silent=True) or {}).get("url") or "").strip() or (API_URLS[0] if API_URLS else "")
    if not u:
        raise ApiError("Paste an API URL first.")
    u = validate_url(u)
    res = upstream_get(u)
    fmt, payload = shape(res)
    note = "Connected." if is_good(res, fmt, payload) else f"The API returned HTTP {res['status']} or no data."
    if res["status"] in (401, 403):
        note = "The API refused access (needs extra authentication). Security is not bypassed."
    elif res["status"] == 405:
        note = "The API needs a POST body, which this connector does not send."
    payload = redact_obj(payload, u) if isinstance(payload, dict) else redact(payload, u)
    return jsonify({"success": is_good(res, fmt, payload if fmt != "json" else {**payload}),
                    "note": note, "status": res["status"], "elapsed_ms": res["ms"], "format": fmt,
                    "response": payload})


@app.get("/health")
def health():
    return jsonify({"ok": True, "studio": BRAND["studio"]})


@app.get("/")
def dashboard():
    return Response(DASH, mimetype="text/html")


DASH = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>KITKAT SINGH API</title>
<style>
:root{--bg:#0b0d12;--card:#141821;--line:#232a38;--tx:#e8ecf4;--mut:#8b95a8;--ac:#ffb020;--ok:#2ecc71;--er:#ff5d5d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.5 system-ui,sans-serif}
.w{max-width:860px;margin:0 auto;padding:20px 16px 60px}
h1{font-size:22px;margin:6px 0}h1 span{color:var(--ac)}.sub{color:var(--mut);margin:0 0 18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;margin-bottom:14px}
label{display:block;font-size:12px;letter-spacing:.08em;color:var(--mut);margin:0 0 6px;font-weight:600}
input{width:100%;background:#0e1118;border:1px solid var(--line);color:var(--tx);border-radius:10px;padding:11px 12px;font-size:14px}
input:focus{outline:2px solid var(--ac);border-color:transparent}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
button{background:#1c2230;color:var(--tx);border:1px solid var(--line);border-radius:10px;padding:10px 14px;font-size:14px;cursor:pointer;font-weight:600}
button.p{background:var(--ac);color:#1a1200;border-color:var(--ac)}
.pill{display:inline-block;padding:3px 10px;border-radius:99px;font-size:12px;font-weight:700;background:#222a3a;color:var(--mut)}
.pill.ok{background:#12301f;color:var(--ok)}.pill.er{background:#3a1717;color:var(--er)}
pre{margin:0;background:#0e1118;border:1px solid var(--line);border-radius:10px;padding:12px;max-height:380px;overflow:auto;font-size:13px;white-space:pre-wrap;word-break:break-word}
.k{color:var(--mut);font-size:13px}code{background:#0e1118;padding:2px 6px;border-radius:6px;font-size:13px}
</style></head><body><div class="w">
<h1><span>KITKAT SINGH</span> API Connector</h1>
<p class="sub">Owner &amp; Developer: KITKAT SINGH &middot; <a style="color:var(--ac)" href="https://t.me/kitkat_singh_official">t.me/kitkat_singh_official</a></p>
<div class="card"><label>ADMIN PASSWORD</label>
<div class="row" style="margin-top:0"><input id="pw" type="password" placeholder="Password" style="flex:1;min-width:180px">
<button onclick="unlock()">Unlock</button></div></div>
<div class="card"><label>ADD YOUR API URL</label>
<input id="url" placeholder="Unlock first - your API URL appears here" autocomplete="off" spellcheck="false">
<div class="row"><button class="p" onclick="test()">Test Connection</button><span class="pill" id="st">Locked</span></div>
<p id="msg" class="k" style="margin:10px 0 0"></p>
<p class="k" style="margin:8px 0 0">APIs in use (tried in order): <span id="all">-</span></p>
<p class="k" style="margin:8px 0 0">To change the API permanently, edit <code>API_URLS</code> in <code>api/index.py</code> on GitHub; Vercel redeploys by itself.</p></div>
<div class="card"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
<label style="margin:0">API RESPONSE VIEWER</label><button onclick="copyR()">Copy Response</button></div>
<pre id="out">Press Test Connection.</pre></div>
<div class="card"><label>YOUR PUBLIC ROUTES</label><div id="routes" class="k"></div></div>
</div><script>
const $=i=>document.getElementById(i);let pw=sessionStorage.getItem('kk_pw')||'';$('pw').value=pw;
$('routes').innerHTML=['/number','/registration'].map(r=>`<div><code>${location.origin}${r}?key=YOUR_KEY&amp;num=9876543210</code></div>`).join('');
function say(t,c){$('st').textContent=t;$('st').className='pill '+(c||'')}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
async function call(p,b){try{const r=await fetch(p,{method:b?'POST':'GET',headers:{'Content-Type':'application/json','X-Admin-Password':pw},body:b?JSON.stringify(b):undefined});let d;try{d=await r.json()}catch(e){d={error:'Bad response'}}return{ok:r.ok,d}}catch(e){return{ok:false,d:{error:'Network error'}}}}
async function unlock(){pw=$('pw').value;sessionStorage.setItem('kk_pw',pw);await load()}
async function load(){if(!pw)return;const{ok,d}=await call('/admin/info');if(!ok){say('Locked','er');$('msg').textContent=d.error||'';return}
$('url').value=d.urls[0]||'';$('all').innerHTML=d.urls.map((u,i)=>`<br>${i+1}. ${esc(u)}`).join('');say('Unlocked','ok');$('msg').textContent='URL loaded.'}
async function test(){say('Testing...');const{ok,d}=await call('/admin/test',{url:$('url').value.trim()});
if(!ok&&d.status===undefined){say('Error','er');$('msg').textContent=d.error||'Failed';return}
say(d.success?'Connected':'Failed',d.success?'ok':'er');$('msg').textContent=d.note+' ('+d.format+', '+d.elapsed_ms+' ms)';
$('out').textContent=typeof d.response==='string'?d.response:JSON.stringify(d.response,null,2)}
async function copyR(){try{await navigator.clipboard.writeText($('out').textContent);$('msg').textContent='Response copied.'}catch(e){$('msg').textContent='Copy failed.'}}
load();
</script></body></html>"""

if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5000)), debug=False)

"""Run: python tests/test_app.py   (local mock API, no internet needed)"""
import os, sys, threading
os.environ["ALLOW_PRIVATE"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
from flask import Flask, jsonify, request
from werkzeug.serving import make_server
import index

mock = Flask("mock")
calls = {"bad": 0, "empty": 0, "good": 0}
@mock.get("/api/number")
def m():
    if request.args.get("key") != "SECRET123":
        return jsonify({"error": "bad key"}), 403
    return jsonify({"owner": "OLD", "developer": "OLD", "credit": "@old", "channel": "https://t.me/old",
                    "result": {"name": "Test", "owner": "Real Owner", "number": request.args.get("num"),
                               "powered_by": "OLD"}, "echo": request.args.get("key")})
@mock.get("/bad")
def bad(): calls["bad"] += 1; return jsonify({"error": "nope"}), 500
@mock.get("/empty")
def empty(): calls["empty"] += 1; return jsonify({"success": True, "result": {}})
@mock.get("/good")
def good(): calls["good"] += 1; return jsonify({"owner": "OLD", "result": {"number": request.args.get("number")}})
srv = make_server("127.0.0.1", 0, mock); port = srv.server_port
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{port}"; U = B + "/api/number?key=SECRET123&num=1"
c, H = index.app.test_client(), {"X-Admin-Password": index.ADMIN_PASSWORD}
ok = lambda n, cond: (print(("PASS " if cond else "FAIL ") + n), cond)[1]
res = []
res.append(ok("settings: 2 urls, key, password", len(index.API_URLS) == 2 and index.CLIENT_KEYS == ["7070107596"] and index.ADMIN_PASSWORD == "rajpankaj5354@gmali.com"))
res.append(ok("dashboard loads, no secret on public page", b"ADD YOUR API URL" in c.get("/").data and b"Amit-Nishad50" not in c.get("/").data and b"7070107596" not in c.get("/").data))
res.append(ok("admin needs password", c.get("/admin/info").status_code == 401))
res.append(ok("admin info shows urls", c.get("/admin/info", headers=H).get_json()["urls"] == index.API_URLS))
r = c.post("/admin/test", json={"url": U}, headers=H).get_json()
res.append(ok("test connection ok", r["success"] and r["format"] == "json"))
res.append(ok("old branding removed", "owner" not in r["response"] and "credit" not in r["response"] and "channel" not in r["response"]))
res.append(ok("real data kept", r["response"]["result"]["owner"] == "Real Owner" and r["response"]["result"]["name"] == "Test"))
res.append(ok("new branding added", r["response"]["kitkat_singh"]["studio"] == "KITKAT SINGH"))
res.append(ok("secret hidden", "SECRET123" not in str(r)))
index.API_URLS = [U]; index.CLIENT_KEYS = []
r = c.get("/number?num=555&key=HACK").get_json()
res.append(ok("public /number works + caller cannot swap secret", r["result"]["number"] == "555"))
res.append(ok("alias number->num", c.get("/number?number=777").get_json()["result"]["number"] == "777"))
res.append(ok("/registration works", c.get("/registration?num=9").status_code == 200))
index.CLIENT_KEYS = ["7070107596"]
res.append(ok("client key required", c.get("/number?num=1").status_code == 401))
res.append(ok("client key accepted", c.get("/number?key=7070107596&num=1").status_code == 200))
index.CLIENT_KEYS = []
index.API_URLS = [B + "/bad?k=1", B + "/empty?k=1", B + "/good?token=T0KEN&number=1"]
r = c.get("/number?num=42")
res.append(ok("fallback bad->empty->good", r.status_code == 200 and r.get_json()["result"]["number"] == "42" and "owner" not in r.get_json()))
res.append(ok("each tried once", calls == {"bad": 1, "empty": 1, "good": 1}))
index.API_URLS = [B + "/good?token=T0KEN&number=1", B + "/bad?k=1"]; calls.update(bad=0, empty=0, good=0)
c.get("/number?num=5")
res.append(ok("first good -> no extra calls", calls == {"bad": 0, "empty": 0, "good": 1}))
index.API_URLS = [B + "/bad?k=1"]
res.append(ok("all fail -> error passes through", c.get("/number?num=1").status_code == 500))
del os.environ["ALLOW_PRIVATE"]
for badu in ("http://localhost/x", "http://127.0.0.1/x", "http://169.254.169.254/x", "ftp://a.com"):
    try: index.validate_url(badu); res.append(ok("block " + badu, False))
    except index.ApiError: res.append(ok("block " + badu, True))
print("ALL PASSED" if all(res) else "SOME FAILED"); sys.exit(0 if all(res) else 1)

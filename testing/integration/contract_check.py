"""Frontend <-> backend contract check.

Runs a full student/mentor/admin journey against the REAL API, then compares every response the
frontend reads with the shape of the frontend mock API (frontend/src/api/mockServer.js).
Usage (server running, DB seeded):
    ADMIN_EMAIL=admin@rockstarz.dev ADMIN_PASSWORD='Demo#2026pass' python testing/integration/contract_check.py [-x]
Requires: httpx, Node 18+. Prints only real mismatches; exit code 1 if a field the frontend needs is missing.
"""
import httpx, uuid, json, sys, os, shutil, subprocess, tempfile, re, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000/api/v1")
ADMIN = (os.getenv("ADMIN_EMAIL", "admin@rockstarz.dev"), os.getenv("ADMIN_PASSWORD", "Demo#2026pass"))
def mock_shapes():
    tmp = pathlib.Path(tempfile.mkdtemp()); api = tmp / "api"; shutil.copytree(ROOT / "frontend/src/api", api)
    (api / "package.json").write_text('{"type":"module"}')
    for f in api.glob("*.js"): f.write_text(re.sub(r"from '\./(\w+)'", r"from './\1.js'", f.read_text()))
    out = subprocess.run(["node", str(ROOT / "testing/integration/shapes_mock.mjs"), str(api), "student@rockstarz.dev", "mentor@rockstarz.dev", "admin@rockstarz.dev"], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)

c = httpx.Client(base_url=BASE, timeout=30); u = lambda: uuid.uuid4().hex[:6]
H = lambda t: {"Authorization": "Bearer " + t}
PW = "StrongPass#2026"
def ok(r, *codes):
    assert r.status_code in (codes or (200, 201)), (r.request.method, r.request.url.path, r.status_code, r.text[:300]); return r.json() if r.content else None
s = ok(c.post("/auth/register", json=dict(role="STUDENT", name="Contract Student", email=f"cs{u()}@x.com", password=PW, roll_number="C" + u(), career_objective="PLACEMENT")))["access_token"]
mr = ok(c.post("/auth/register", json=dict(role="MENTOR", name="Contract Mentor", email=f"cm{u()}@x.com", password=PW, mentor_type="Industry Professional")))
m, mid = mr["access_token"], mr["user"]["id"]
a = ok(c.post("/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}))["access_token"]
areas = ok(c.get("/guidance-areas")); aid = areas[0]["id"]
ok(c.put("/profile/me", headers=H(m), json=dict(industry="IT", current_role="Engineer", organisation="Co", experience_years=5, bio="Bio text here", max_mentees=5, is_accepting=True, area_ids=[aid], skills=["Python"], mentor_type="Industry Professional")))
ok(c.post(f"/admin/mentors/{mid}/verify", headers=H(a), json={"approve": True}))
ok(c.put("/profile/me", headers=H(s), json=dict(area_ids=[aid], goals_summary="Get internship", skills=["SQL"])))
rq = ok(c.post("/requests", headers=H(s), json=dict(mentor_id=mid, area_id=aid, type="LONG_TERM", objective="Prepare for interviews", message="Hello, I would like guidance on technical interviews.")))
acc = ok(c.post(f"/requests/{rq['id']}/accept", headers=H(m)))
rid = acc["relationship"]["id"]
ok(c.post(f"/relationships/{rid}/goals", headers=H(m), json={"title": "Resume review"}))
ok(c.post(f"/relationships/{rid}/activities", headers=H(m), json=dict(activity_type="MEETING", notes="Intro call", activity_date="2026-11-20")))
ok(c.post(f"/relationships/{rid}/report", headers=H(s), json={"reason": "Advice was not suitable for me"}))
ok(c.patch("/auth/me", headers=H(s), json={"name": "Contract Student 2", "settings": {"email_notifications": True}}))
ok(c.post("/auth/change-password", headers=H(s), json={"current_password": PW, "new_password": PW + "x"}))
assert c.post("/auth/change-password", headers=H(s), json={"current_password": "wrong", "new_password": PW}).status_code == 400
ok(c.patch(f"/relationships/{rid}/status", headers=H(m), json={"status": "COMPLETED"}))
ok(c.post(f"/relationships/{rid}/feedback", headers=H(s), json={"rating": 5, "comments": "Great"}))
reports = ok(c.get("/admin/reports", headers=H(a))); ok(c.post(f"/admin/reports/{reports[0]['id']}/review", headers=H(a)))
sid = ok(c.get("/auth/me", headers=H(s)))["id"]
ok(c.patch(f"/admin/users/{sid}", headers=H(a), json={"is_active": False})); assert c.get("/auth/me", headers=H(s)).status_code in (401, 403)
ok(c.patch(f"/admin/users/{sid}", headers=H(a), json={"is_active": True}))
s = ok(c.post("/auth/login", json={"email": ok(c.get('/admin/users', headers=H(a), params={'q': 'Contract Student 2'}))[0]['email'], "password": PW + "x"}))["access_token"]
def shape(v):
    if isinstance(v, list): return [shape(v[0])] if v else []
    if isinstance(v, dict): return {k: shape(v[k]) for k in sorted(v)}
    return "null" if v is None else {bool: "boolean", int: "number", float: "number", str: "string"}[type(v)]
plan = [("student", s, ["/auth/me", "/profile/me", "/dashboard", "/mentors", "/requests", "/relationships", "/notifications", "/feedback", "/guidance-areas", "/meta"]),
        ("mentor", m, ["/dashboard", "/requests", "/relationships", "/profile/me", "/feedback"]),
        ("admin", a, ["/admin/stats", "/admin/activity", "/admin/users", "/admin/mentor-verifications", "/admin/requests", "/admin/relationships", "/admin/reports", "/admin/guidance-areas"])]
real = {f"{r} {p}": shape(ok(c.get(p, headers=H(t)))) for r, t, ps in plan for p in ps}
mock = mock_shapes()
def diff(mk, rl, path, out):
    if isinstance(mk, dict) and isinstance(rl, dict):
        for k in mk:
            if k not in rl: out.append(f"  MISSING in backend: {path}.{k}")
            else: diff(mk[k], rl[k], f"{path}.{k}", out)
        for k in rl:
            if k not in mk: out.append(f"  extra in backend:   {path}.{k}") if "-x" in sys.argv else None
    elif isinstance(mk, list) and isinstance(rl, list) and mk and rl: diff(mk[0], rl[0], path + "[]", out)
    elif isinstance(mk, str) and isinstance(rl, str) and mk != rl and "null" not in (mk, rl): out.append(f"  TYPE {path}: frontend expects {mk}, backend gives {rl}")
bad = 0
for k in mock:
    o = []; diff(mock[k], real[k], "", o)
    if o: bad += 1; print(k); print("\n".join(o))
print("ENDPOINTS WITH MISMATCH:", bad, "of", len(mock), "(fields the frontend never reads may be listed)")
sys.exit(1 if bad else 0)

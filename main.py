from __future__ import annotations
import json, secrets
from datetime import datetime
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
PROFILE_DIR = ROOT / "Profile"
STATIC_DIR = ROOT / "static"
TEMPLATES_DIR = ROOT / "templates"

SEED = {
    "books": [],
    "users": [
        {
            "name": "Administrator",
            "school_id": "admin",
            "password": "admin",
            "photo": "default.png",
            "is_staff": True,
            "registry_origin": "seed",
        },
        {
            "name": "Student Demo",
            "school_id": "2023-0001",
            "password": "student",
            "photo": "default.png",
            "is_staff": False,
            "registry_origin": "seed",
        },
    ],
    "transactions": [],
    "registration_requests": [],
    "home_cards": [
        {"title": "Welcome to LBAS", "body": "Browse and reserve books online."},
        {"title": "Need help?", "body": "Visit /lbas for your account panel."},
    ],
    "news_posts": [],
    "sessions": {},
    "approval_records": [],
}


# Initialize data files and seed starter records when missing.
def ensure_bootstrap():
    DATA_DIR.mkdir(exist_ok=True)
    PROFILE_DIR.mkdir(exist_ok=True)
    for n, d in SEED.items():
        fp = DATA_DIR / f"{n}.json"
        if not fp.exists():
            fp.write_text(json.dumps(d, indent=2))
    books = load("books")
    if not books:
        save(
            "books",
            [
                {
                    "book_no": "B-001",
                    "title": "Python Basics",
                    "author": "A. Author",
                    "category": "Programming",
                    "status": "available",
                },
                {
                    "book_no": "B-002",
                    "title": "Data Science 101",
                    "author": "B. Author",
                    "category": "Science",
                    "status": "available",
                },
                {
                    "book_no": "B-003",
                    "title": "World History",
                    "author": "C. Author",
                    "category": "History",
                    "status": "available",
                },
            ],
        )


# Load a JSON dataset from the data directory.
def load(n):
    return json.loads((DATA_DIR / f"{n}.json").read_text())


# Save a JSON dataset to the data directory.
def save(n, v):
    (DATA_DIR / f"{n}.json").write_text(json.dumps(v, indent=2))


# Send a JSON HTTP response with status code and object payload.
def json_resp(h, code, obj):
    b = json.dumps(obj).encode()
    h.send_response(code)
    h.send_header("Content-Type", "application/json")
    h.send_header("Content-Length", str(len(b)))
    h.end_headers()
    h.wfile.write(b)


# Send a static file HTTP response with an optional content type.
def file_resp(h, path, ctype="text/html"):
    if not path.exists():
        h.send_error(404)
        return
    b = path.read_bytes()
    h.send_response(200)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(b)))
    h.end_headers()
    h.wfile.write(b)


# Resolve the currently authenticated user from the Authorization token.
def auth_user(handler):
    tok = handler.headers.get("Authorization", "")
    sid = load("sessions").get(tok)
    if not sid:
        return None
    return next(
        (u for u in load("users") if str(u["school_id"]).lower() == str(sid).lower()),
        None,
    )


class H(BaseHTTPRequestHandler):
    # Handle HTTP GET routes for pages, assets, and read-only API endpoints.
    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/":
            return file_resp(self, TEMPLATES_DIR / "Library_web_landing_page.html")
        if p == "/books":
            return file_resp(self, TEMPLATES_DIR / "Book_page.html")
        if p == "/lbas":
            return file_resp(self, TEMPLATES_DIR / "LBAS.html")
        if p == "/admin":
            return file_resp(self, TEMPLATES_DIR / "admin_dashboard.html")
        if p.startswith("/static/"):
            f = STATIC_DIR / unquote(p[len("/static/") :])
            ct = "text/plain"
            if f.suffix == ".js":
                ct = "application/javascript"
            if f.suffix == ".css":
                ct = "text/css"
            return file_resp(self, f, ct)
        if p.startswith("/Profile/"):
            return file_resp(
                self, PROFILE_DIR / unquote(p[len("/Profile/") :]), "image/png"
            )
        if p == "/api/books":
            return json_resp(self, 200, load("books"))
        if p == "/api/categories":
            return json_resp(
                self,
                200,
                sorted({b.get("category", "Uncategorized") for b in load("books")}),
            )
        if p == "/api/transactions":
            return json_resp(self, 200, load("transactions"))
        if p.startswith("/api/user/"):
            sid = p.split("/api/user/")[1].lower()
            u = next(
                (u for u in load("users") if str(u["school_id"]).lower() == sid), None
            )
            return (
                json_resp(self, 200, u)
                if u
                else json_resp(self, 404, {"message": "Not found"})
            )
        if p.startswith("/api/admin/"):
            u = auth_user(self)
            if not u or not u.get("is_staff"):
                return json_resp(self, 401, {"message": "Unauthorized"})
            dataset = p.split("/api/admin/")[1]
            mapping = {
                "books": "books",
                "users": "users",
                "admins": "users",
                "transactions": "transactions",
                "approval-records": "approval_records",
                "registration-requests": "registration_requests",
            }
            n = mapping.get(dataset)
            d = load(n) if n else []
            if dataset == "admins":
                d = [x for x in d if x.get("is_staff")]
            return json_resp(self, 200, d)
        if p == "/api/home_cards":
            return json_resp(self, 200, load("home_cards"))
        if p == "/api/news_posts":
            return json_resp(self, 200, load("news_posts"))
        if p == "/api/monthly_leaderboard":
            tx = load("transactions")
            br = {}
            bk = {}
            for t in tx:
                if t.get("status") in ["borrowed", "returned"]:
                    br[t.get("borrower_name", "Unknown")] = (
                        br.get(t.get("borrower_name", "Unknown"), 0) + 1
                    )
                    bk[t.get("title", "Untitled")] = (
                        bk.get(t.get("title", "Untitled"), 0) + 1
                    )
            return json_resp(
                self,
                200,
                {
                    "top_borrowers": [
                        {"name": k, "total_borrowed": v}
                        for k, v in sorted(
                            br.items(), key=lambda kv: kv[1], reverse=True
                        )[:5]
                    ],
                    "top_books": [
                        {"title": k, "total_borrowed": v}
                        for k, v in sorted(
                            bk.items(), key=lambda kv: kv[1], reverse=True
                        )[:5]
                    ],
                },
            )
        return self.send_error(404)

    # Handle HTTP POST routes for authentication and data mutations.
    def do_POST(self):
        p = urlparse(self.path).path
        body_bytes = self.rfile.read(
            int(self.headers.get("Content-Length", "0") or "0")
        )
        ctype = self.headers.get("Content-Type", "")
        body = {}
        if "application/json" in ctype and body_bytes:
            body = json.loads(body_bytes.decode())
        if p == "/api/verify_id":
            sid = str(body.get("school_id", "")).strip().lower()
            u = next(
                (u for u in load("users") if str(u["school_id"]).lower() == sid), None
            )
            if not u:
                return json_resp(
                    self, 404, {"success": False, "message": "ID not found"}
                )
            tok = secrets.token_hex(16)
            s = load("sessions")
            s[tok] = u["school_id"]
            save("sessions", s)
            return json_resp(self, 200, {"success": True, "token": tok, "profile": u})
        if p == "/api/login":
            sid = str(body.get("school_id", "")).strip().lower()
            pw = str(body.get("password", ""))
            u = next(
                (
                    u
                    for u in load("users")
                    if str(u["school_id"]).lower() == sid and u.get("password") == pw
                ),
                None,
            )
            if not u:
                return json_resp(
                    self, 401, {"success": False, "message": "Invalid credentials"}
                )
            tok = secrets.token_hex(16)
            s = load("sessions")
            s[tok] = u["school_id"]
            save("sessions", s)
            return json_resp(self, 200, {"success": True, "token": tok, "profile": u})
        if p == "/api/logout":
            tok = self.headers.get("Authorization", "")
            s = load("sessions")
            s.pop(tok, None)
            save("sessions", s)
            return json_resp(self, 200, {"success": True})
        if p == "/api/reserve":
            u = auth_user(self)
            if not u:
                return json_resp(
                    self, 401, {"success": False, "message": "Unauthorized"}
                )
            books = load("books")
            b = next(
                (x for x in books if str(x["book_no"]) == str(body.get("book_no"))),
                None,
            )
            if not b or str(b.get("status", "")).lower() != "available":
                return json_resp(
                    self, 400, {"success": False, "message": "Book not available"}
                )
            b["status"] = "reserved"
            save("books", books)
            tx = load("transactions")
            tx.append(
                {
                    "request_id": body.get("request_id")
                    or f"REQ-{secrets.token_hex(4).upper()}",
                    "book_no": b["book_no"],
                    "title": b.get("title", ""),
                    "borrower_name": body.get("borrower_name", u.get("name", "")),
                    "school_id": u["school_id"],
                    "pickup_schedule": body.get("pickup_schedule", ""),
                    "phone_number": body.get("phone_number", ""),
                    "status": "reserved",
                    "date": datetime.now().strftime("%Y-%m-%d"),
                }
            )
            save("transactions", tx)
            return json_resp(self, 200, {"success": True})
        if p == "/api/cancel_reservation":
            u = auth_user(self)
            if not u:
                return json_resp(self, 401, {"success": False})
            tx = load("transactions")
            rid = body.get("request_id")
            for row in reversed(tx):
                if (
                    row.get("request_id") == rid
                    and row.get("school_id") == u["school_id"]
                    and row.get("status") == "reserved"
                ):
                    row["status"] = "cancelled"
                    books = load("books")
                    for bk in books:
                        if bk["book_no"] == row["book_no"]:
                            bk["status"] = "available"
                    save("books", books)
                    save("transactions", tx)
                    return json_resp(self, 200, {"success": True})
            return json_resp(self, 404, {"success": False})
        if p == "/api/register_request":
            payload = body
            if not payload and body_bytes:
                # naive multipart parse
                txt = body_bytes.decode(errors="ignore")

                # Extract one multipart field value by field name from raw payload text.
                def pick(name):
                    m = f'name="{name}"'
                    if m not in txt:
                        return ""
                    part = txt.split(m, 1)[1]
                    return part.split("\r\n\r\n", 1)[1].split("\r\n", 1)[0].strip()

                payload = {
                    k: pick(k) for k in ["name", "school_id", "password", "email"]
                }
            sid = payload.get("school_id", "").strip()
            if not sid:
                return json_resp(
                    self, 400, {"success": False, "message": "school_id required"}
                )
            reqs = load("registration_requests")
            reqs.append(
                {
                    "request_id": f"RR-{secrets.token_hex(4).upper()}",
                    "name": payload.get("name", ""),
                    "school_id": sid,
                    "password": payload.get("password", ""),
                    "email": payload.get("email", ""),
                    "status": "pending",
                    "date_created": datetime.now().strftime("%Y-%m-%d"),
                }
            )
            save("registration_requests", reqs)
            return json_resp(
                self, 200, {"success": True, "message": "Request submitted"}
            )
        if p.startswith("/api/admin/registration-requests/") and p.endswith(
            "/decision"
        ):
            u = auth_user(self)
            if not u or not u.get("is_staff"):
                return json_resp(self, 401, {"message": "Unauthorized"})
            rid = p.split("/api/admin/registration-requests/")[1].split("/decision")[0]
            reqs = load("registration_requests")
            req = next((r for r in reqs if r.get("request_id") == rid), None)
            if not req:
                return json_resp(self, 404, {"success": False})
            dec = (body or {}).get("decision")
            req["status"] = "approved" if dec == "approve" else "rejected"
            save("registration_requests", reqs)
            if dec == "approve":
                users = load("users")
                users.append(
                    {
                        "name": req.get("name", ""),
                        "school_id": req.get("school_id", ""),
                        "password": req.get("password", ""),
                        "photo": "default.png",
                        "is_staff": False,
                        "registry_origin": "approved_request",
                    }
                )
                save("users", users)
            return json_resp(self, 200, {"success": True})
        if p == "/api/process_transaction":
            u = auth_user(self)
            if not u or not u.get("is_staff"):
                return json_resp(self, 401, {"message": "Unauthorized"})
            book_no = body.get("book_no")
            action = body.get("action")
            tx = load("transactions")
            books = load("books")
            target = next(
                (
                    t
                    for t in reversed(tx)
                    if str(t.get("book_no")) == str(book_no)
                    and t.get("status") in ["reserved", "borrowed"]
                ),
                None,
            )
            if not target:
                return json_resp(
                    self, 400, {"success": False, "message": "Unable to borrow"}
                )
            if action == "borrow":
                target["status"] = "borrowed"
                target["return_due_date"] = body.get("return_due_date")
                for b in books:
                    if str(b["book_no"]) == str(book_no):
                        b["status"] = "borrowed"
            elif action == "return":
                target["status"] = "returned"
                for b in books:
                    if str(b["book_no"]) == str(book_no):
                        b["status"] = "available"
            else:
                return json_resp(self, 400, {"success": False})
            save("transactions", tx)
            save("books", books)
            return json_resp(self, 200, {"success": True})
        if p == "/api/home_cards":
            u = auth_user(self)
            if not u or not u.get("is_staff"):
                return json_resp(self, 401, {"message": "Unauthorized"})
            save("home_cards", body if isinstance(body, list) else [])
            return json_resp(self, 200, {"success": True})
        if p == "/api/news_posts":
            u = auth_user(self)
            if not u or not u.get("is_staff"):
                return json_resp(self, 401, {"message": "Unauthorized"})
            posts = load("news_posts")
            body.setdefault("date", datetime.now().strftime("%Y-%m-%d"))
            posts.append(body)
            save("news_posts", posts)
            return json_resp(self, 200, {"success": True})
        return self.send_error(404)


if __name__ == "__main__":
    ensure_bootstrap()
    srv = ThreadingHTTPServer(("0.0.0.0", 5000), H)
    print("Server running on http://0.0.0.0:5000")
    srv.serve_forever()

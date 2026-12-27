import os
import sqlite3
import secrets
from datetime import datetime, date
from functools import wraps
from urllib.parse import urlparse

from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, jsonify
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
from flask_socketio import SocketIO, emit
from threading import RLock, Timer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
socketio = SocketIO(app, cors_allowed_origins=[], async_mode="threading")

# Keep using the existing TG-shop database when it is in the project folder.
# No old tables are dropped or rewritten.
def choose_database():
    configured = os.environ.get("DATABASE_PATH")
    if configured:
        return configured if os.path.isabs(configured) else os.path.join(BASE_DIR, configured)
    candidates = [
        os.path.join(BASE_DIR, "tgshop.db"),
        os.path.join(BASE_DIR, "database", "tgshop.db"),
        os.path.join(BASE_DIR, "instance", "tgshop.db"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0]

DB_PATH = choose_database()
ARCADE_GAMES = {f"arcade-{i:03d}" for i in range(1, 121)}
BUILTIN_GAMES = {"memory", "snake", "guess-number", "rock-paper-scissors", "reaction", "pong", "star-catcher", "minesweeper", "tetris"} | ARCADE_GAMES

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = db()
    conn.executescript("""
    -- Create a compatible account table when this is a fresh TG GAME database.
    -- Existing users tables are left intact.
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'customer',
        created_at TEXT NOT NULL,
        is_banned INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS tg_games (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        slug TEXT NOT NULL UNIQUE,
        category TEXT NOT NULL DEFAULT 'متفرقه',
        description TEXT NOT NULL DEFAULT '',
        game_type TEXT NOT NULL DEFAULT 'browser',
        external_url TEXT NOT NULL DEFAULT '',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS tg_game_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        game_slug TEXT NOT NULL,
        played_on TEXT NOT NULL,
        xp_awarded INTEGER NOT NULL DEFAULT 0,
        UNIQUE(user_id, game_slug, played_on)
    );
    CREATE TABLE IF NOT EXISTS tg_profiles (
        user_id INTEGER PRIMARY KEY,
        xp INTEGER NOT NULL DEFAULT 0,
        bio TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL
    );
    """)
    # Extend the library safely; keep existing user and shop tables untouched.
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    starter_games = [
        ("حافظه", "memory", "فکری", "کارت‌های مشابه را پیدا کن و حافظه‌ات را بسنج.", "browser", ""),
        ("مار حرفه‌ای", "snake", "آرکید", "مار را هدایت کن، غذا جمع کن و رکورد بزن.", "browser", ""),
        ("حدس عدد", "guess-number", "فکری", "عدد مخفی را با راهنمایی‌های بازی پیدا کن.", "browser", ""),
        ("سنگ کاغذ قیچی", "rock-paper-scissors", "رقابتی", "با کامپیوتر بازی کن و برنده شو.", "browser", ""),
        ("واکنش سریع", "reaction", "مهارتی", "وقتی رنگ عوض شد سریع کلیک کن.", "browser", ""),
        ("پینگ‌پنگ", "pong", "ورزشی", "توپ را با راکت نگه دار و رکورد بزن.", "browser", ""),
        ("شکار ستاره", "star-catcher", "آرکید", "ستاره‌ها را جمع کن و از مانع‌ها دوری کن.", "browser", ""),
        ("مین‌یاب", "minesweeper", "فکری", "خانه‌های امن را پیدا کن و مراقب مین‌ها باش.", "browser", ""),
        ("تتریس", "tetris", "فکری", "قطعه‌ها را بچین و ردیف‌ها را کامل کن.", "browser", ""),
    ]
    arcade_titles = ['کهکشان\u200cنورد', 'فرار از شهاب', 'شکار کریستال', 'جهش نئونی', 'راز اعداد', 'حافظه فضایی', 'مسیر ستاره\u200cای', 'واژه\u200cچین', 'شکارچی سیاره', 'فرمانده مدار', 'جنگل اسرارآمیز', 'فرار از تاکستان', 'جمع\u200cآوری میوه', 'پرش جنگلی', 'حسابگر جنگل', 'حافظه حیوانات', 'هزارتوی سبز', 'واژه\u200cهای جنگل', 'نگهبان جنگل', 'گنج پنهان', 'اقیانوس آبی', 'فرار از کوسه', 'مرواریدشکار', 'موج\u200cسواری', 'ریاضی دریایی', 'حافظه دریا', 'مسیر مرجان', 'کلمه\u200cیاب ساحلی', 'ناخدای دریا', 'نجات لاک\u200cپشت', 'شهر نئونی', 'عبور از ترافیک', 'چراغ\u200cهای شهر', 'پارکور شهری', 'چالش محاسبه', 'حافظه چراغ\u200cها', 'خیابان\u200cهای پیچ\u200cدرپیچ', 'تایپ سریع', 'پیک موتوری', 'ساختمان\u200cساز', 'قلعه جادویی', 'فرار از اژدها', 'جمع\u200cآوری الماس', 'پرش قلعه', 'طلسم اعداد', 'حافظه جادوگر', 'راهروی قلعه', 'کلمات جادویی', 'شوالیه کوچک', 'کلید طلایی', 'سرزمین یخی', 'فرار از بهمن', 'شکار دانه برف', 'اسکی سرعتی', 'محاسبه یخی', 'حافظه پنگوئن', 'مسیر قطبی', 'تایپ برفی', 'نجات پنگوئن', 'یخ\u200cشکن', 'کویر طلایی', 'فرار از طوفان شن', 'شکار سکه', 'پرش شنی', 'معمای واحه', 'حافظه شتر', 'مسیر کاروان', 'واژه\u200cهای کویر', 'گنج صحرا', 'آب\u200cرسان', 'کارگاه ربات\u200cها', 'فرار ربات', 'باتری\u200cیاب', 'ربات پرشی', 'محاسبه\u200cگر ربات', 'حافظه مدار', 'مسیر سیم\u200cها', 'تایپ کدنویسی', 'تعمیرکار', 'ربات نجات', 'آسمان رنگی', 'فرار از ابرها', 'شکار رنگین\u200cکمان', 'پرواز بادبادک', 'جمع اعداد', 'حافظه رنگ\u200cها', 'مسیر باد', 'واژه\u200cهای آسمانی', 'ابرنورد', 'نگهبان ماه', 'معبد باستانی', 'فرار از تله', 'جمع\u200cآوری آثار', 'پرش معبد', 'رمز باستانی', 'حافظه فرعون', 'راه پنهان', 'کتیبه\u200cخوان', 'کاوشگر', 'کلید معبد', 'جشنواره بازی', 'شکار بادکنک', 'توپ\u200cهای رنگی', 'پرش جشن', 'چالش جمع', 'حافظه جشن', 'مسیر جشنواره', 'تایپ جشن', 'قهرمان میدان', 'جام طلایی', 'آزمایشگاه عجیب', 'فرار از لیزر', 'مولکول\u200cیاب', 'پرش آزمایشگاهی', 'معادله سریع', 'حافظه اتمی', 'مسیر لوله\u200cها', 'واژه\u200cهای علمی', 'دانشمند کوچک', 'نجات آزمایشگاه']
    arcade_categories = ["آرکید", "مهارتی", "فکری", "ماجراجویی", "سرعتی", "معمایی"]
    for i, title in enumerate(arcade_titles, 1):
        slug = f"arcade-{i:03d}"
        category = arcade_categories[(i - 1) % len(arcade_categories)]
        description = "یک چالش سرگرم‌کننده با چند مرحله، رکورد و امتیاز؛ آماده‌ای رکورد بزنی؟"
        starter_games.append((title, slug, category, description, "browser", ""))
    # Remove the requested two-player tic-tac-toe from the public library.
    conn.execute("DELETE FROM tg_games WHERE slug='tic-tac-toe'")
    # Remove only the explicitly requested Click Fast game; keep every other game.
    conn.execute("DELETE FROM tg_games WHERE slug='clicker'")
    for g in starter_games:
        conn.execute("""INSERT OR IGNORE INTO tg_games
            (title,slug,category,description,game_type,external_url,created_at)
            VALUES(?,?,?,?,?,?,?)""", (*g, now))
    # Add account suspension support without replacing the existing users table.
    user_cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "is_banned" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN is_banned INTEGER NOT NULL DEFAULT 0")
    conn.commit()
    conn.close()

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    conn = db()
    try:
        user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    except sqlite3.OperationalError:
        user = None
    conn.close()
    return user

@app.context_processor
def inject_globals():
    return {"current_user": current_user(), "csrf_token": csrf_token()}

def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(24)
    return session["csrf_token"]

def check_csrf():
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    if not token or not secrets.compare_digest(token, session.get("csrf_token", "")):
        abort(400, "درخواست معتبر نیست. صفحه را تازه‌سازی کن.")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("برای استفاده از این بخش ابتدا وارد حساب شو.", "warning")
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user["role"] not in ("owner", "admin"):
            abort(403)
        return fn(*args, **kwargs)
    return wrapper

def user_xp(user_id):
    conn = db()
    row = conn.execute("SELECT xp FROM tg_profiles WHERE user_id=?", (user_id,)).fetchone()
    if not row:
        conn.execute(
            "INSERT OR IGNORE INTO tg_profiles(user_id,xp,updated_at) VALUES(?,0,?)",
            (user_id, datetime.now().isoformat(timespec="seconds"))
        )
        conn.commit()
        xp = 0
    else:
        xp = row["xp"]
    conn.close()
    return xp

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    conn = db()
    sql = "SELECT * FROM tg_games WHERE is_active=1"
    params = []
    if q:
        sql += " AND (title LIKE ? OR description LIKE ? OR category LIKE ?)"
        params.extend([f"%{q}%"] * 3)
    if category:
        sql += " AND category=?"
        params.append(category)
    sql += " ORDER BY id DESC"
    games = conn.execute(sql, params).fetchall()
    categories = conn.execute(
        "SELECT DISTINCT category FROM tg_games WHERE is_active=1 ORDER BY category"
    ).fetchall()
    top_users = []
    try:
        top_users = conn.execute("""
            SELECT u.username, COALESCE(p.xp,0) AS xp
            FROM users u LEFT JOIN tg_profiles p ON p.user_id=u.id
            ORDER BY xp DESC, u.id ASC LIMIT 5
        """).fetchall()
    except sqlite3.OperationalError:
        pass
    conn.close()
    return render_template("index.html", games=games, categories=categories,
                           selected_category=category, q=q, top_users=top_users)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        check_csrf()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 24 or not username.replace("_", "").isalnum():
            flash("نام کاربری باید ۳ تا ۲۴ حرف یا عدد باشد (زیرخط هم مجاز است).", "error")
        elif len(password) < 8:
            flash("رمز عبور باید حداقل ۸ کاراکتر باشد.", "error")
        else:
            conn = db()
            try:
                # If the old database has no accounts, first registrant becomes owner.
                user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                role = "owner" if user_count == 0 else "customer"
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur = conn.execute(
                    "INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                    (username, generate_password_hash(password), role, now)
                )
                conn.execute(
                    "INSERT OR IGNORE INTO tg_profiles(user_id,xp,updated_at) VALUES(?,0,?)",
                    (cur.lastrowid, now)
                )
                conn.commit()
                flash("حساب ساخته شد. حالا وارد شو.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("این نام کاربری قبلاً گرفته شده است.", "error")
            except sqlite3.OperationalError:
                flash("ساخت حساب انجام نشد؛ ساختار جدول کاربران دیتابیس بررسی شود.", "error")
            finally:
                conn.close()
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        check_csrf()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = db()
        try:
            user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        except sqlite3.OperationalError:
            user = None
        conn.close()
        if user and ("is_banned" not in user.keys() or not user["is_banned"]) and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["csrf_token"] = secrets.token_urlsafe(24)
            return redirect(request.args.get("next") or url_for("index"))
        flash("نام کاربری یا رمز عبور اشتباه است یا حساب غیرفعال شده است.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    check_csrf()
    session.clear()
    flash("از حساب خارج شدی.", "success")
    return redirect(url_for("index"))

@app.route("/game/<slug>")
def game_detail(slug):
    conn = db()
    game = conn.execute("SELECT * FROM tg_games WHERE slug=? AND is_active=1", (slug,)).fetchone()
    conn.close()
    if not game:
        abort(404)
    return render_template("game_detail.html", game=game)

@app.route("/play/<slug>")
def play(slug):
    conn = db()
    game = conn.execute("SELECT * FROM tg_games WHERE slug=? AND is_active=1", (slug,)).fetchone()
    conn.close()
    if not game:
        abort(404)
    if game["game_type"] == "external":
        target = urlparse(game["external_url"])
        if target.scheme not in ("http", "https") or not target.netloc:
            abort(400)
        return redirect(game["external_url"])
    if slug not in BUILTIN_GAMES:
        abort(404)
    return render_template("play.html", game=game)

@app.route("/api/game/complete", methods=["POST"])
@login_required
def complete_game():
    check_csrf()
    data = request.get_json(silent=True) or {}
    slug = str(data.get("slug", ""))
    if slug not in BUILTIN_GAMES:
        return jsonify({"ok": False, "error": "بازی معتبر نیست."}), 400
    uid = session["user_id"]
    today = date.today().isoformat()
    now = datetime.now().isoformat(timespec="seconds")
    conn = db()
    conn.execute(
        "INSERT OR IGNORE INTO tg_profiles(user_id,xp,updated_at) VALUES(?,0,?)", (uid, now)
    )
    cur = conn.execute(
        "INSERT OR IGNORE INTO tg_game_stats(user_id,game_slug,played_on,xp_awarded) VALUES(?,?,?,10)",
        (uid, slug, today)
    )
    if cur.rowcount:
        conn.execute("UPDATE tg_profiles SET xp=xp+10,updated_at=? WHERE user_id=?", (now, uid))
        awarded = 10
    else:
        awarded = 0
    xp = conn.execute("SELECT xp FROM tg_profiles WHERE user_id=?", (uid,)).fetchone()["xp"]
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "awarded": awarded, "xp": xp})

@app.route("/profile")
@login_required
def profile():
    user = current_user()
    conn = db()
    conn.execute(
        "INSERT OR IGNORE INTO tg_profiles(user_id,xp,updated_at) VALUES(?,0,?)",
        (user["id"], datetime.now().isoformat(timespec="seconds"))
    )
    profile_row = conn.execute("SELECT * FROM tg_profiles WHERE user_id=?", (user["id"],)).fetchone()
    recent = conn.execute("""
        SELECT game_slug, played_on, xp_awarded FROM tg_game_stats
        WHERE user_id=? ORDER BY id DESC LIMIT 12
    """, (user["id"],)).fetchall()
    conn.commit()
    conn.close()
    xp = profile_row["xp"]
    level = xp // 100 + 1
    progress = xp % 100
    return render_template("profile.html", user=user, xp=xp, level=level,
                           progress=progress, recent=recent)

@app.route("/leaderboard")
def leaderboard():
    conn = db()
    rows = conn.execute("""
        SELECT u.username, COALESCE(p.xp,0) AS xp
        FROM users u LEFT JOIN tg_profiles p ON p.user_id=u.id
        ORDER BY xp DESC, u.id ASC LIMIT 50
    """).fetchall()
    conn.close()
    return render_template("leaderboard.html", rows=rows)

@app.route("/admin")
@admin_required
def admin():
    conn = db()
    games_count = conn.execute("SELECT COUNT(*) FROM tg_games").fetchone()[0]
    active_count = conn.execute("SELECT COUNT(*) FROM tg_games WHERE is_active=1").fetchone()[0]
    users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    top = conn.execute("""SELECT u.username, COALESCE(p.xp,0) xp FROM users u
        LEFT JOIN tg_profiles p ON p.user_id=u.id ORDER BY xp DESC LIMIT 8""").fetchall()
    games = conn.execute("SELECT * FROM tg_games ORDER BY id DESC").fetchall()
    users = conn.execute("""SELECT u.id,u.username,u.role,u.is_banned,u.created_at,
        COALESCE(p.xp,0) xp FROM users u LEFT JOIN tg_profiles p ON p.user_id=u.id
        ORDER BY u.id DESC LIMIT 100""").fetchall()
    plays_count = conn.execute("SELECT COUNT(*) FROM tg_game_stats").fetchone()[0]
    conn.close()
    return render_template("admin.html", games_count=games_count, active_count=active_count,
        users_count=users_count, top=top, games=games, users=users, plays_count=plays_count)

@app.route("/admin/games/add", methods=["POST"])
@admin_required
def add_game():
    check_csrf()
    title = request.form.get("title", "").strip()
    slug = request.form.get("slug", "").strip().lower()
    category = request.form.get("category", "متفرقه").strip()[:40]
    description = request.form.get("description", "").strip()[:500]
    game_type = request.form.get("game_type", "external")
    external_url = request.form.get("external_url", "").strip()
    if not title or not slug or not slug.replace("-", "").isalnum():
        flash("عنوان و شناسه انگلیسی معتبر لازم است.", "error")
    elif game_type not in ("browser", "external"):
        flash("نوع بازی معتبر نیست.", "error")
    elif game_type == "browser":
        flash("در نسخه اول فقط بازی‌های داخلی آماده (دوز، حافظه و مار) قابل انتخاب هستند.", "warning")
    elif (urlparse(external_url).scheme not in ("http", "https") or not urlparse(external_url).netloc):
        flash("لینک بازی باید با http یا https شروع شود.", "error")
    else:
        conn = db()
        try:
            conn.execute("""
                INSERT INTO tg_games(title,slug,category,description,game_type,external_url,created_at)
                VALUES(?,?,?,?,?,?,?)
            """, (title, slug, category, description, "external", external_url,
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            conn.commit()
            flash("بازی خارجی اضافه شد.", "success")
        except sqlite3.IntegrityError:
            flash("این شناسه قبلاً ثبت شده است.", "error")
        finally:
            conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/games/<int:game_id>/toggle", methods=["POST"])
@admin_required
def toggle_game(game_id):
    check_csrf()
    conn = db()
    conn.execute("UPDATE tg_games SET is_active=CASE is_active WHEN 1 THEN 0 ELSE 1 END WHERE id=?", (game_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin"))

@app.route("/admin/games/<int:game_id>/delete", methods=["POST"])
@admin_required
def delete_game(game_id):
    check_csrf()
    conn = db()
    conn.execute("DELETE FROM tg_games WHERE id=?", (game_id,))
    conn.commit()
    conn.close()
    flash("بازی حذف شد.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/users/<int:user_id>/toggle-ban", methods=["POST"])
@admin_required
def toggle_user_ban(user_id):
    check_csrf()
    if user_id == session.get("user_id"):
        flash("نمی‌توانی حساب خودت را مسدود کنی.", "error")
        return redirect(url_for("admin"))
    conn = db()
    target = conn.execute("SELECT role FROM users WHERE id=?", (user_id,)).fetchone()
    actor = current_user()
    if target and target["role"] not in ("owner", "admin"):
        conn.execute("UPDATE users SET is_banned=CASE is_banned WHEN 1 THEN 0 ELSE 1 END WHERE id=?", (user_id,))
        conn.commit()
    else:
        flash("حساب مدیر یا مالک از این بخش قابل مسدودسازی نیست.", "error")
    conn.close()
    return redirect(url_for("admin"))


@app.route("/online")
@login_required
def online():
    u=current_user()
    if not u or u["is_banned"]: abort(403)
    return render_template("online.html")

# Matchmaking state is local to this single server process. Use Redis for multi-worker hosting.
_olock=RLock(); _queues={"tic-tac-toe":[],"rock-paper-scissors":[]}; _matches={}; _sid_match={}; _SECONDS=10

def _player():
    uid=session.get("user_id")
    if not uid: return None
    c=db()
    try: u=c.execute("SELECT id,username,is_banned FROM users WHERE id=?",(uid,)).fetchone()
    finally: c.close()
    if not u or u["is_banned"]: return None
    return {"id":u["id"],"username":u["username"],"sid":request.sid}

def _dequeue(sid):
    for g in _queues: _queues[g]=[x for x in _queues[g] if x["sid"]!=sid]

def _stop_timer(m):
    if m.get("timer"): m["timer"].cancel(); m["timer"]=None

def _put_back(p,g,msg):
    _queues[g].append(p)
    socketio.emit("match_cancelled",{"message":msg},to=p["sid"])
    socketio.emit("queue_status",{"game":g,"message":"دوباره در صف انتظار قرار گرفتی."},to=p["sid"])

def _second_window(mid):
    with _olock:
        m=_matches.get(mid)
        if not m or m["phase"]!="first": return
        m["phase"]="second"; m["answers"]={p["sid"]:None for p in m["players"]}
        for p in m["players"]:
            socketio.emit("second_chance",{"seconds":_SECONDS,"message":"فرصت دوباره! هر دو نفر ۱۰ ثانیه فرصت دارید تصمیم بگیرید."},to=p["sid"])
        m["timer"]=Timer(_SECONDS,_expire_second,args=(mid,)); m["timer"].daemon=True; m["timer"].start()

def _expire_second(mid):
    with _olock:
        m=_matches.get(mid)
        if not m or m["phase"]!="second": return
        _stop_timer(m); _matches.pop(mid,None)
        for p in m["players"]:
            _sid_match.pop(p["sid"],None); _put_back(p,m["game"],"مهلت تمام شد؛ دعوت لغو شد و دوباره در صف هستی.")

def _start(m):
    _stop_timer(m); m["phase"]="playing"; m["board"]=[""]*9; m["turn"]="X"; m["rps"]={}
    for i,p in enumerate(m["players"]):
        other=m["players"][1-i]
        socketio.emit("game_started",{"match_id":m["id"],"game":m["game"],"opponent":other["username"],"your_symbol":"X" if i==0 else "O"},to=p["sid"])

def _winner(board,players):
    for a,b,c in ((0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)):
        if board[a] and board[a]==board[b]==board[c]:
            w=next(x["username"] for x in players if ("X" if x["sid"]==players[0]["sid"] else "O")==board[a])
            return {"winner":w,"draw":False}
    return {"winner":None,"draw":True} if all(board) else None

@socketio.on("connect")
def ol_connect(auth=None):
    if not _player(): return False

@socketio.on("online_join")
def ol_join(data):
    pl=_player(); g=data.get("game") if isinstance(data,dict) else None
    if not pl: emit("online_error",{"message":"برای بازی آنلاین وارد حساب شو."}); return
    if g not in _queues: emit("online_error",{"message":"این بازی پشتیبانی نمی‌شود."}); return
    sid=request.sid
    with _olock:
        old_mid=_sid_match.get(sid)
        old_match=_matches.get(old_mid) if old_mid else None
        if old_match and old_match["phase"] in ("first","second","playing"):
            emit("online_error",{"message":"در مسابقه دیگری هستی."}); return
        if old_mid:
            _sid_match.pop(sid,None)
            if old_match and all(x["sid"] not in _sid_match for x in old_match["players"]):
                _matches.pop(old_mid,None)
        # Remove stale queue entries for this account, including another browser tab.
        for queue_game in _queues:
            _queues[queue_game]=[x for x in _queues[queue_game] if x["id"]!=pl["id"]]
        q=_queues[g]; opp=next((x for x in q if x["id"]!=pl["id"]),None)
        if not opp: q.append(pl); emit("queue_status",{"game":g,"message":"در انتظار بازیکن... به محض ورود حریف خبرت می‌کنیم."}); return
        q.remove(opp); mid=secrets.token_urlsafe(12)
        m={"id":mid,"game":g,"players":[opp,pl],"phase":"first","answers":{opp["sid"]:None,sid:None},"timer":None}
        _matches[mid]=m
        for x in m["players"]:
            _sid_match[x["sid"]]=mid; other=next(y for y in m["players"] if y["sid"]!=x["sid"])
            socketio.emit("match_found",{"match_id":mid,"game":g,"opponent":other["username"],"seconds":_SECONDS},to=x["sid"])
        m["timer"]=Timer(_SECONDS,_second_window,args=(mid,)); m["timer"].daemon=True; m["timer"].start()

@socketio.on("match_response")
def ol_response(data):
    sid=request.sid
    with _olock:
        m=_matches.get(_sid_match.get(sid))
        if not m or m["phase"] not in ("first","second"): emit("online_error",{"message":"دعوت معتبر نیست."}); return
        answer=(data or {}).get("accept") if isinstance(data,dict) else None
        if type(answer) is not bool:
            emit("online_error",{"message":"پاسخ دعوت معتبر نیست."}); return
        m["answers"][sid]=answer
        for x in m["players"]: socketio.emit("response_update",{"your_response":m["answers"][x["sid"]]},to=x["sid"])
        if all(v is True for v in m["answers"].values()): _start(m)
        elif m["phase"]=="first" and any(v is False for v in m["answers"].values()):
            _stop_timer(m); Timer(.02,_second_window,args=(m["id"],)).start()

@socketio.on("online_cancel")
def ol_cancel():
    sid=request.sid
    with _olock:
        _dequeue(sid); mid=_sid_match.get(sid); m=_matches.get(mid) if mid else None
        if m and m["phase"] in ("first","second"):
            _stop_timer(m); _matches.pop(mid,None)
            for x in m["players"]:
                _sid_match.pop(x["sid"],None)
                if x["sid"]!=sid: _put_back(x,m["game"],"حریف جستجو را لغو کرد؛ دوباره در صف هستی.")
        elif m and m["phase"]=="playing": emit("online_error",{"message":"مسابقه در حال اجراست."}); return
        elif m and m["phase"]=="finished":
            _sid_match.pop(sid,None)
            if all(x["sid"] not in _sid_match for x in m["players"]): _matches.pop(m["id"],None)
        emit("online_cancelled")

@socketio.on("ttt_move")
def ol_ttt(data):
    sid=request.sid
    with _olock:
        m=_matches.get(_sid_match.get(sid))
        if not m or m["phase"]!="playing" or m["game"]!="tic-tac-toe": return
        sym="X" if m["players"][0]["sid"]==sid else "O"; cell=(data or {}).get("cell")
        if sym!=m["turn"] or type(cell) is not int or not 0<=cell<9 or m["board"][cell]: return
        m["board"][cell]=sym; result=_winner(m["board"],m["players"]); m["turn"]="O" if sym=="X" else "X"
        for x in m["players"]: socketio.emit("ttt_update",{"board":m["board"],"turn":m["turn"],"result":result},to=x["sid"])
        if result: m["phase"]="finished"

@socketio.on("rps_move")
def ol_rps(data):
    sid=request.sid; choice=data.get("choice") if isinstance(data,dict) else None
    if choice not in ("rock","paper","scissors"): return
    with _olock:
        m=_matches.get(_sid_match.get(sid))
        if not m or m["phase"]!="playing" or m["game"]!="rock-paper-scissors" or sid in m["rps"]: return
        m["rps"][sid]=choice
        if len(m["rps"])<2: emit("rps_waiting",{"message":"انتخاب ثبت شد؛ منتظر انتخاب حریف..."}); return
        a,b=m["players"]; ca,cb=m["rps"][a["sid"]],m["rps"][b["sid"]]; beats={"rock":"scissors","scissors":"paper","paper":"rock"}
        win=None if ca==cb else (a["username"] if beats[ca]==cb else b["username"])
        for x,mine,theirs in ((a,ca,cb),(b,cb,ca)): socketio.emit("rps_result",{"your_choice":mine,"opponent_choice":theirs,"winner":win,"draw":win is None},to=x["sid"])
        m["phase"]="finished"

@socketio.on("disconnect")
def ol_disconnect(reason=None):
    sid=request.sid
    with _olock:
        _dequeue(sid); mid=_sid_match.pop(sid,None); m=_matches.get(mid) if mid else None
        if m:
            _stop_timer(m); _matches.pop(mid,None)
            for x in m["players"]:
                _sid_match.pop(x["sid"],None)
                if x["sid"]!=sid: socketio.emit("opponent_left",{"message":"حریف از بازی خارج شد."},to=x["sid"])


@app.errorhandler(403)
def forbidden(_):
    return render_template("message.html", title="دسترسی محدود", message="برای دیدن این صفحه دسترسی مدیر لازم است."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("message.html", title="پیدا نشد", message="صفحه یا بازی موردنظر پیدا نشد."), 404

if __name__ == "__main__":
    init_db()
    socketio.run(app, host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1", allow_unsafe_werkzeug=True)

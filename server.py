"""毛贝 (MaoBei) 轻量服务：基于通用不可篡改公信内核 (trust_core.py) + 行业皮肤 (domains/*.json)."""
import json
import os
import sqlite3
import urllib.parse
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import trust_core

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
HOST = "127.0.0.1"
PORT = 8766

DOMAIN_CONFIG = trust_core.load_domain_config(BASE_DIR)
engine = trust_core.TrustEngine(DATA_DIR, DOMAIN_CONFIG)

# Expose DB/JSONL paths for compatibility with test_server.py
DB_PATH = engine.db_path
JSONL_PATH = engine.jsonl_path


def get_conn():
    engine.data_dir = DATA_DIR
    engine.db_path = DB_PATH
    engine.jsonl_path = JSONL_PATH
    return engine.get_conn()


def init_storage():
    conn = get_conn()
    engine.init_core_tables(conn)
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS safety_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            author_id TEXT NOT NULL,
            author_name TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            place TEXT NOT NULL,
            district TEXT NOT NULL,
            summary TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            net_votes INTEGER NOT NULL DEFAULT 0,
            evidence_hash TEXT NOT NULL DEFAULT '',
            is_live_capture INTEGER NOT NULL DEFAULT 1,
            fraud_flags INTEGER NOT NULL DEFAULT 0
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS product_tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            author_id TEXT NOT NULL,
            author_name TEXT NOT NULL,
            product_title TEXT NOT NULL,
            pet_desc TEXT NOT NULL,
            durability_min INTEGER NOT NULL,
            note TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            net_votes INTEGER NOT NULL DEFAULT 0,
            evidence_hash TEXT NOT NULL DEFAULT '',
            is_live_capture INTEGER NOT NULL DEFAULT 1,
            fraud_flags INTEGER NOT NULL DEFAULT 0
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pet_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            author_name TEXT NOT NULL,
            pet_name TEXT NOT NULL,
            breed TEXT NOT NULL,
            is_vid INTEGER NOT NULL DEFAULT 0,
            photo_url TEXT NOT NULL,
            caption TEXT NOT NULL,
            mood TEXT NOT NULL,
            predict TEXT NOT NULL,
            voice TEXT NOT NULL,
            advices_json TEXT NOT NULL
        )
        """
    )

    now = datetime.now().isoformat(timespec="seconds")
    if cur.execute("SELECT COUNT(*) FROM safety_alerts").fetchone()[0] == 0:
        cur.executemany(
            """
            INSERT INTO safety_alerts
            (created_at, author_id, author_name, alert_type, place, district, summary, status, net_votes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (now, "u_mod", "林溪", "poison", "世纪公园东草坪灌木丛", "浦东新区", "发现疑似散落火腿肠碎块，遛狗请避开东侧灌木带", "pending", 2),
                (now, "u_venue", "徐汇滨江驿站", "park", "徐汇滨江宠物友好草坪", "徐汇区", "今日草坪已修剪且无积水，饮水台正常开放，可放心遛宠", "verified", 4),
                (now, "u_mod", "林溪", "disease", "前滩休闲公园南区", "浦东新区", "近期草丛发现 2 例蜱虫叮咬反馈，遛完务必翻毛检查耳后与爪缝", "verified", 3),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM product_tests").fetchone()[0] == 0:
        cur.executemany(
            """
            INSERT INTO product_tests
            (created_at, author_id, author_name, product_title, pet_desc, durability_min, note, status, net_votes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (now, "u_mod", "林溪", "WOOF Pupsicle 冻干舔食球", "2岁金毛 · 27kg", 22, "实测冰冻酸奶舔食 22 分钟无咬痕、无硅胶异味，洗碗机洗完如新", "verified", 5),
                (now, "u_venue", "苏苏", "Outward Hound 藏食松鼠", "1.5岁柯基 · 12kg", 18, "连续翻找 18 分钟，建议中小型犬监督玩耍", "verified", 4),
                (now, "u_mod", "嘉琪", "Cheerble Wicked Ball 滚球", "2岁萨摩 · 24kg", 15, "木地板滚动声音略明显，草坪或地毯玩体验极佳", "pending", 2),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM pet_posts").fetchone()[0] == 0:
        cur.executemany(
            """
            INSERT INTO pet_posts
            (created_at, author_name, pet_name, breed, is_vid, photo_url, caption, mood, predict, voice, advices_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (now, "豆包麻麻", "豆包", "金毛 · 2岁", 1, "assets/pet_golden.jpg", "想玩藏食布书", "精力过剩", "接下来 2 小时容易拆家", "“快把零食藏进布书里，让我闻 15 分钟！”", json.dumps(["① 先玩 15 分钟嗅闻藏食，把精力放出来", "② 分 3 次把零食藏在不同翻页里", "③ 很适合「可机洗藏食嗅闻布书」"], ensure_ascii=False)),
                (now, "Momo", "年糕", "布偶 · 1岁半", 0, "assets/pet_ragdoll.jpg", "求滚球陪玩", "独处无聊", "午后容易抓沙发或扒拉桌面", "“别以为我躺着就困了，快开那个会自己滚的球！”", json.dumps(["① 打开低噪自动滚动球陪玩 10 分钟", "② 玩完给 3 颗冻干完成狩猎闭环", "③ 很适合「静音感应逗猫球」"], ensure_ascii=False)),
                (now, "小周", "汤圆", "柯基 · 3岁", 1, "assets/pet_corgi.jpg", "出门要冻干球", "黏人求安抚", "出门后 15 分钟可能焦虑吠叫", "“你穿鞋是不是又要丢下我？留个好吃的球！”", json.dumps(["① 出门前 5 分钟给出冰镇硅胶舔食球", "② 平静离开减少分离焦虑", "③ 很适合「WOOF Pupsicle 冻干舔食球」"], ensure_ascii=False)),
                (now, "Luna", "芝麻", "英短 · 2岁", 0, "assets/pet_shorthair.jpg", "吃太快换慢食盘", "干饭太急", "进食过快容易饭后反胃吐粮", "“碗底见光了，快续粮！”", json.dumps(["① 把主粮铺在硅胶慢食舔盘里拉长到 8 分钟", "② 饭后 30 分钟别剧烈逗玩", "③ 很适合「硅胶慢食舔盘」"], ensure_ascii=False)),
            ],
        )

    conn.commit()
    conn.close()


# Thin wrappers delegating to universal trust_core.TrustEngine
def verify_hash_chain() -> dict:
    return engine.verify_hash_chain()


def record_event(event_type: str, actor: dict, payload: dict, trust_weight: float = 0.6) -> int:
    return engine.record_event(event_type, actor, payload, trust_weight=trust_weight)


def _verify_and_register_evidence(conn, author_id: str, target_type: str, evidence_b64: str) -> tuple:
    return engine.verify_and_register_evidence(conn, author_id, target_type, evidence_b64)


def _get_rule(conn, key: str, default: int) -> int:
    return engine.get_rule(conn, key, default)


def vote_rule_proposal(proposal_id: int, voter_id: str, vote_val: int) -> dict:
    return engine.vote_rule_proposal(proposal_id, voter_id, vote_val)


def flag_fraud(target_type: str, target_id: int, reporter_id: str, reason: str) -> dict:
    if target_type not in ("safety", "product_test"):
        raise ValueError("无效举报目标")
    conn = get_conn()
    reporter = conn.execute("SELECT * FROM users WHERE id = ?", (reporter_id,)).fetchone()
    if not reporter or reporter["reputation"] < 50:
        conn.close()
        raise ValueError("信誉不足 50 无法发起造假举报")
    table = "safety_alerts" if target_type == "safety" else "product_tests"
    item = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (target_id,)).fetchone()
    if not item:
        conn.close()
        raise ValueError("记录不存在")
    if item["author_id"] == reporter_id:
        conn.close()
        raise ValueError("不能举报自己")

    mod_line = engine.get_rule(conn, "mod_threshold", 200)
    penalty = engine.get_rule(conn, "fraud_penalty", 30)
    new_flags = item["fraud_flags"] + (2 if reporter["reputation"] >= mod_line else 1)
    new_status = item["status"]
    msg = "已举报造假，进入仲裁官复审"
    if new_flags >= 2:
        new_status = "rejected"
        engine.add_rep(conn, item["author_id"], -penalty, f"经仲裁确认造假/刷评，重罚扣 {penalty} 信誉 (#{target_id})")
        engine.add_rep(conn, reporter_id, 5, f"成功揪出造假内容，奖励 5 信誉 (#{target_id})")
        msg = f"造假成立！已下架并重罚发布者 -{penalty} 信誉，奖励你 +5 信誉"

    conn.execute(f"UPDATE {table} SET fraud_flags = ?, status = ? WHERE id = ?", (new_flags, new_status, target_id))
    conn.commit()
    conn.close()
    record_event(
        "anti_fraud_report",
        {"reporter": reporter["name"]},
        {"target_type": target_type, "target_id": target_id, "reason": reason, "status": new_status},
        trust_weight=0.0 if new_status == "rejected" else 0.8,
    )
    return {"ok": True, "status": new_status, "message": msg}


def cast_vote(target_type: str, target_id: int, voter_id: str, vote_val: int) -> dict:
    if target_type not in ("safety", "product_test"):
        raise ValueError("无效投票目标")
    if vote_val not in (1, -1):
        raise ValueError("无效投票值")

    conn = get_conn()
    voter = conn.execute("SELECT * FROM users WHERE id = ?", (voter_id,)).fetchone()
    if not voter:
        conn.close()
        raise ValueError("用户不存在")
    if voter["reputation"] < 50:
        conn.close()
        raise ValueError("信誉低于 50 暂不可参与核验投票")

    table = "safety_alerts" if target_type == "safety" else "product_tests"
    item = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (target_id,)).fetchone()
    if not item:
        conn.close()
        raise ValueError("记录不存在")
    if item["author_id"] == voter_id:
        conn.close()
        raise ValueError("不能给自己发布的内容投票")

    mod_line = engine.get_rule(conn, "mod_threshold", 200)
    threshold = engine.get_rule(conn, "verify_threshold", 3)
    weight = 2 if voter["reputation"] >= mod_line else 1
    ts = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO votes (target_type, target_id, voter_id, vote_val, weight, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (target_type, target_id, voter_id, vote_val, weight, ts),
        )
    except sqlite3.IntegrityError:
        conn.close()
        raise ValueError("你已经核验过这条记录了")

    new_net = item["net_votes"] + (vote_val * weight)
    new_status = item["status"]
    settled_msg = f"已核验投票（权重 {weight} 票）"

    if item["status"] == "pending" and new_net >= threshold:
        new_status = "verified"
        engine.add_rep(conn, item["author_id"], 10, f"上报内容经社区核验属实 (#{target_id})")
        all_votes = conn.execute(
            "SELECT voter_id, vote_val FROM votes WHERE target_type = ? AND target_id = ?",
            (target_type, target_id),
        ).fetchall()
        for v in all_votes:
            if v["vote_val"] == 1:
                engine.add_rep(conn, v["voter_id"], 1, f"核验投票与最终结论一致 (#{target_id})")
            else:
                engine.add_rep(conn, v["voter_id"], -2, f"核验投票与最终结论相反 (#{target_id})")
        settled_msg = "核验通过生效！发布者 +10 信誉，一致投票者 +1 信誉"
    elif item["status"] == "pending" and new_net <= -threshold:
        new_status = "rejected"
        engine.add_rep(conn, item["author_id"], -20, f"上报内容经社区判定不实 (#{target_id})")
        settled_msg = "已判定不实，发布者扣除 20 信誉"

    conn.execute(f"UPDATE {table} SET net_votes = ?, status = ? WHERE id = ?", (new_net, new_status, target_id))
    conn.commit()
    conn.close()

    record_event(
        "governance_vote",
        {"voter": voter["name"], "weight": weight},
        {"target_type": target_type, "target_id": target_id, "vote_val": vote_val, "new_net": new_net, "status": new_status},
        trust_weight=1.0 if new_status == "verified" else (0.0 if new_status == "rejected" else (0.9 if weight == 2 else 0.7)),
    )
    return {"ok": True, "new_net": new_net, "status": new_status, "message": settled_msg}


def get_full_state(active_user_id: str = "u_me") -> dict:
    conn = get_conn()
    users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY reputation DESC").fetchall()]
    me = next((u for u in users if u["id"] == active_user_id), users[0])
    alerts = [dict(r) for r in conn.execute("SELECT * FROM safety_alerts ORDER BY id DESC LIMIT 15").fetchall()]
    tests = [dict(r) for r in conn.execute("SELECT * FROM product_tests ORDER BY id DESC LIMIT 15").fetchall()]
    ledger = [dict(r) for r in conn.execute("SELECT * FROM rep_ledger ORDER BY id DESC LIMIT 15").fetchall()]
    rules = [dict(r) for r in conn.execute("SELECT * FROM governance_rules ORDER BY key ASC").fetchall()]
    proposals = [dict(r) for r in conn.execute("SELECT * FROM rule_proposals ORDER BY id DESC LIMIT 10").fetchall()]
    posts_rows = conn.execute("SELECT * FROM pet_posts ORDER BY id DESC LIMIT 20").fetchall()
    posts = []
    for p in posts_rows:
        pd = dict(p)
        try:
            pd["advices"] = json.loads(pd.pop("advices_json"))
        except Exception:
            pd["advices"] = []
        posts.append(pd)
    total_events = conn.execute("SELECT COUNT(*) FROM flywheel_events").fetchone()[0]
    conn.close()

    return {
        "domain": DOMAIN_CONFIG,
        "me": me,
        "users": users,
        "alerts": alerts,
        "tests": tests,
        "posts": posts,
        "ledger": ledger,
        "governance_rules": rules,
        "rule_proposals": proposals,
        "chain": verify_hash_chain(),
        "dataset_total": total_events + len(alerts) + len(tests),
    }


class MaoBeiHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        return json.loads(raw) if raw else {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/api/domain":
            self._send_json(DOMAIN_CONFIG)
            return
        if parsed.path == "/api/state":
            self._send_json(get_full_state(qs.get("user_id", ["u_me"])[0]))
            return
        if parsed.path == "/api/chain/verify":
            self._send_json(verify_hash_chain())
            return
        if parsed.path == "/api/dataset/stats":
            self._send_json({"total": get_full_state()["dataset_total"]})
            return
        if parsed.path == "/api/dataset/export":
            content = b""
            if os.path.exists(engine.jsonl_path):
                with open(engine.jsonl_path, "rb") as f:
                    content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/jsonl; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{DOMAIN_CONFIG["id"]}_verified_dataset.jsonl"')
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json()
        except Exception:
            self._send_json({"error": "Invalid JSON"}, status=400)
            return

        if parsed.path == "/api/posts":
            conn = get_conn()
            ts = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                """
                INSERT INTO pet_posts
                (created_at, author_name, pet_name, breed, is_vid, photo_url, caption, mood, predict, voice, advices_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    str(body.get("author_name", "豆包麻麻")),
                    str(body.get("pet_name", "豆包")),
                    str(body.get("breed", "金毛 · 2岁")),
                    1 if body.get("is_vid") else 0,
                    str(body.get("photo_url", "assets/pet_golden.jpg")),
                    str(body.get("caption", "今日瞬间")),
                    str(body.get("mood", "活力满满")),
                    str(body.get("predict", "状态很好")),
                    str(body.get("voice", "“快陪我玩！”")),
                    json.dumps(body.get("advices", []), ensure_ascii=False),
                ),
            )
            conn.commit()
            conn.close()
            record_event("pet_post_published", {"pet_name": body.get("pet_name")}, {"caption": body.get("caption")}, trust_weight=0.8)
            self._send_json({"ok": True, "message": "已发布到晒毛贝 · 守护力 +1"})
            return

        if parsed.path == "/api/me-too":
            total = record_event("breed_behavior_metoo", body.get("pet_profile", {}), {"post_id": body.get("post_id"), "caption": body.get("caption", "")}, trust_weight=0.75)
            self._send_json({"ok": True, "total": total})
            return

        if parsed.path == "/api/survival-checkin":
            total = record_event("day7_physical_survival", body.get("pet_profile", {}), {"product_title": body.get("product_title", ""), "day7_status": body.get("status", "intact")}, trust_weight=0.95)
            self._send_json({"ok": True, "total": total})
            return

        if parsed.path == "/api/event":
            total = record_event(str(body.get("event_type", "interaction")), body.get("pet_profile", {}), body.get("payload", {}), trust_weight=float(body.get("trust_weight", 0.7)))
            self._send_json({"ok": True, "total": total})
            return

        if parsed.path == "/api/rule-vote":
            try:
                self._send_json(vote_rule_proposal(int(body.get("proposal_id", 0)), str(body.get("voter_id", "u_me")), int(body.get("vote_val", 1))))
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if parsed.path == "/api/vote":
            try:
                self._send_json(cast_vote(str(body.get("target_type", "")), int(body.get("target_id", 0)), str(body.get("voter_id", "u_me")), int(body.get("vote_val", 1))))
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if parsed.path == "/api/flag-fraud":
            try:
                self._send_json(flag_fraud(str(body.get("target_type", "")), int(body.get("target_id", 0)), str(body.get("reporter_id", "u_me")), str(body.get("reason", "疑似造假"))))
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if parsed.path == "/api/safety-alert":
            place = str(body.get("place", "")).strip()
            summary = str(body.get("summary", "")).strip()
            if not place or not summary:
                self._send_json({"error": "请填写地点与实况描述"}, status=400)
                return
            conn = get_conn()
            try:
                uname, digest = _verify_and_register_evidence(conn, str(body.get("author_id", "u_me")), "safety", str(body.get("evidence_b64", "")))
            except ValueError as e:
                conn.close()
                self._send_json({"error": str(e)}, status=400)
                return
            ts = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                """
                INSERT INTO safety_alerts
                (created_at, author_id, author_name, alert_type, place, district, summary, status, net_votes, evidence_hash, is_live_capture)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', 0, ?, 1)
                """,
                (ts, str(body.get("author_id", "u_me")), uname, str(body.get("alert_type", "poison")), place, str(body.get("district", "上海")), summary, digest),
            )
            conn.commit()
            conn.close()
            record_event("city_safety_report", {"author": uname}, {"place": place, "summary": summary, "evidence_hash": digest}, trust_weight=0.8)
            self._send_json({"ok": True, "evidence_hash": digest, "message": f"实拍存证 #{digest[:8]} 已上链，质押 5 信誉等待核验"})
            return

        self.send_error(404)


def run():
    init_storage()
    server = ThreadingHTTPServer((HOST, PORT), MaoBeiHandler)
    print(f"[{DOMAIN_CONFIG['name']}] Open Trust Server running at http://{HOST}:{PORT}/preview.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    run()

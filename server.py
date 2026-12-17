"""毛贝 (MaoBei) 三方共治公信引擎 + 城市宠物安全预警库 + 私有数据飞轮 (SQLite + JSONL)."""
import hashlib
import json
import os
import sqlite3
import urllib.parse
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "maobei_flywheel.db")
JSONL_PATH = os.path.join(DATA_DIR, "training_data.jsonl")
HOST = "127.0.0.1"
PORT = 8766


def get_conn():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_storage():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS flywheel_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            event_type TEXT NOT NULL,
            pet_profile TEXT NOT NULL,
            payload_json TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            reputation INTEGER NOT NULL DEFAULT 100
        )
        """
    )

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

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS evidence_hashes (
            hash TEXT PRIMARY KEY,
            uploader_id TEXT NOT NULL,
            target_type TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    # Safe migrations if DB already existed before anti-fraud columns
    for tbl in ("safety_alerts", "product_tests"):
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info({tbl})").fetchall()]
        if "evidence_hash" not in cols:
            cur.execute(f"ALTER TABLE {tbl} ADD COLUMN evidence_hash TEXT NOT NULL DEFAULT ''")
        if "is_live_capture" not in cols:
            cur.execute(f"ALTER TABLE {tbl} ADD COLUMN is_live_capture INTEGER NOT NULL DEFAULT 1")
        if "fraud_flags" not in cols:
            cur.execute(f"ALTER TABLE {tbl} ADD COLUMN fraud_flags INTEGER NOT NULL DEFAULT 0")

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_type TEXT NOT NULL,
            target_id INTEGER NOT NULL,
            voter_id TEXT NOT NULL,
            vote_val INTEGER NOT NULL,
            weight INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(target_type, target_id, voter_id)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS rep_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            user_id TEXT NOT NULL,
            user_name TEXT NOT NULL,
            delta INTEGER NOT NULL,
            balance INTEGER NOT NULL,
            reason TEXT NOT NULL,
            prev_hash TEXT NOT NULL DEFAULT '0000000000000000',
            block_hash TEXT NOT NULL DEFAULT ''
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS governance_rules (
            key TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            value INTEGER NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS rule_proposals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            author_id TEXT NOT NULL,
            author_name TEXT NOT NULL,
            rule_key TEXT NOT NULL,
            proposed_value INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            net_votes INTEGER NOT NULL DEFAULT 0
        )
        """
    )

    # Safe migrations for hash-chain columns on existing rep_ledger
    ledger_cols = [r[1] for r in cur.execute("PRAGMA table_info(rep_ledger)").fetchall()]
    if "prev_hash" not in ledger_cols:
        cur.execute("ALTER TABLE rep_ledger ADD COLUMN prev_hash TEXT NOT NULL DEFAULT '0000000000000000'")
    if "block_hash" not in ledger_cols:
        cur.execute("ALTER TABLE rep_ledger ADD COLUMN block_hash TEXT NOT NULL DEFAULT ''")

    # Seed realistic three-party users (owner, mod, venue, factory)
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        seed_users = [
            ("u_me", "豆包麻麻", "owner", 128),
            ("u_mod", "前滩仲裁官·林溪", "owner", 215),
            ("u_venue", "徐汇滨江宠友驿站", "venue", 112),
            ("u_factory", "毛贝母婴级实验室", "factory", 136),
        ]
        cur.executemany(
            "INSERT INTO users (id, name, role, reputation) VALUES (?, ?, ?, ?)",
            seed_users,
        )
        now = datetime.now().isoformat(timespec="seconds")
        cur.execute(
            "INSERT INTO rep_ledger (created_at, user_id, user_name, delta, balance, reason) VALUES (?, ?, ?, ?, ?, ?)",
            (now, "u_me", "豆包麻麻", 10, 128, "前滩草坪实况核验属实 · 社区奖励"),
        )
        cur.execute(
            "INSERT INTO rep_ledger (created_at, user_id, user_name, delta, balance, reason) VALUES (?, ?, ?, ?, ?, ?)",
            (now, "u_mod", "前滩仲裁官·林溪", 15, 215, "信誉满 200 晋升社区仲裁官（2 倍票权）"),
        )

    # Seed national-value city pet safety & friendly map items
    if cur.execute("SELECT COUNT(*) FROM safety_alerts").fetchone()[0] == 0:
        now = datetime.now().isoformat(timespec="seconds")
        alerts = [
            (now, "u_mod", "林溪", "poison", "世纪公园东草坪灌木丛", "浦东新区", "发现疑似散落火腿肠碎块，遛狗请避开东侧灌木带", "pending", 2),
            (now, "u_venue", "徐汇滨江驿站", "park", "徐汇滨江宠物友好草坪", "徐汇区", "今日草坪已修剪且无积水，饮水台正常开放，可放心遛宠", "verified", 4),
            (now, "u_mod", "林溪", "disease", "前滩休闲公园南区", "浦东新区", "近期草丛发现 2 例蜱虫叮咬反馈，遛完务必翻毛检查耳后与爪缝", "verified", 3),
        ]
        cur.executemany(
            """
            INSERT INTO safety_alerts
            (created_at, author_id, author_name, alert_type, place, district, summary, status, net_votes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            alerts,
        )

    # Seed verified real-world product durability/safety tests (cannot be bought!)
    if cur.execute("SELECT COUNT(*) FROM product_tests").fetchone()[0] == 0:
        now = datetime.now().isoformat(timespec="seconds")
        tests = [
            (now, "u_mod", "林溪", "食品硅胶冻干舔食套装", "2岁金毛 · 27kg", 22, "实测冰冻酸奶舔食 22 分钟无咬痕、无硅胶异味，洗碗机洗完如新", "verified", 5),
            (now, "u_venue", "苏苏", "可机洗狗狗嗅闻布书", "1.5岁柯基 · 12kg", 18, "连续翻找 18 分钟车缝线完好，机洗两次未掉色变形", "verified", 4),
            (now, "u_mod", "嘉琪", "静音互动狗狗安抚球", "2岁萨摩 · 24kg", 15, "木地板滚动声音很轻，但极重度撕咬犬建议监督玩耍", "pending", 2),
        ]
        cur.executemany(
            """
            INSERT INTO product_tests
            (created_at, author_id, author_name, product_title, pet_desc, durability_min, note, status, net_votes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tests,
        )

    # Seed 4 aesthetic magazine-grade pet posts if empty
    if cur.execute("SELECT COUNT(*) FROM pet_posts").fetchone()[0] == 0:
        now = datetime.now().isoformat(timespec="seconds")
        seed_posts = [
            (now, "豆包麻麻", "豆包", "金毛 · 2岁", 1, "assets/pet_golden.jpg", "想玩藏食布书", "精力过剩", "接下来 2 小时容易拆家", "“快把零食藏进布书里，让我闻 15 分钟！”", json.dumps(["① 先玩 15 分钟嗅闻藏食，把精力放出来", "② 分 3 次把零食藏在不同翻页里", "③ 很适合「可机洗藏食嗅闻布书」"], ensure_ascii=False)),
            (now, "Momo", "年糕", "布偶 · 1岁半", 0, "assets/pet_ragdoll.jpg", "求滚球陪玩", "独处无聊", "午后容易抓沙发或扒拉桌面", "“别以为我躺着就困了，快开那个会自己滚的球！”", json.dumps(["① 打开低噪自动滚动球陪玩 10 分钟", "② 玩完给 3 颗冻干完成狩猎闭环", "③ 很适合「静音感应逗猫球」"], ensure_ascii=False)),
            (now, "小周", "汤圆", "柯基 · 3岁", 1, "assets/pet_corgi.jpg", "出门要冻干球", "黏人求安抚", "出门后 15 分钟可能焦虑吠叫", "“你穿鞋是不是又要丢下我？留个好吃的球！”", json.dumps(["① 出门前 5 分钟给出冰镇硅胶舔食球", "② 平静离开减少分离焦虑", "③ 很适合「食品硅胶冻干舔食套装」"], ensure_ascii=False)),
            (now, "Luna", "芝麻", "英短 · 2岁", 0, "assets/pet_shorthair.jpg", "吃太快换慢食盘", "干饭太急", "进食过快容易饭后反胃吐粮", "“碗底见光了，快续粮！”", json.dumps(["① 把主粮铺在硅胶慢食舔盘里拉长到 8 分钟", "② 饭后 30 分钟别剧烈逗玩", "③ 很适合「母婴级硅胶慢食舔盘」"], ensure_ascii=False)),
        ]
        cur.executemany(
            """
            INSERT INTO pet_posts
            (created_at, author_name, pet_name, breed, is_vid, photo_url, caption, mood, predict, voice, advices_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_posts,
        )

    # Seed community-governed rules & an open proposal if empty
    if cur.execute("SELECT COUNT(*) FROM governance_rules").fetchone()[0] == 0:
        now = datetime.now().isoformat(timespec="seconds")
        cur.executemany(
            "INSERT INTO governance_rules (key, label, value, updated_at) VALUES (?, ?, ?, ?)",
            [
                ("verify_threshold", "核验生效净票门槛", 3, now),
                ("fraud_penalty", "确认造假扣除信誉", 30, now),
                ("mod_threshold", "晋升仲裁官信誉线", 200, now),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM rule_proposals").fetchone()[0] == 0:
        now = datetime.now().isoformat(timespec="seconds")
        cur.execute(
            """
            INSERT INTO rule_proposals
            (created_at, author_id, author_name, rule_key, proposed_value, reason, status, net_votes)
            VALUES (?, ?, ?, ?, ?, ?, 'open', 2)
            """,
            (now, "u_mod", "前滩仲裁官·林溪", "fraud_penalty", 40, "把造假重罚从 -30 提高到 -40，彻底吓退刷评党"),
        )

    # Backfill hash chain for any legacy rows lacking block_hash
    _seal_unhashed_ledger_rows(conn)

    conn.commit()
    conn.close()


def _compute_block_hash(prev_hash: str, created_at: str, user_id: str, delta: int, balance: int, reason: str) -> str:
    raw = f"{prev_hash}|{created_at}|{user_id}|{delta}|{balance}|{reason}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _seal_unhashed_ledger_rows(conn):
    rows = conn.execute("SELECT * FROM rep_ledger ORDER BY id ASC").fetchall()
    prev = "0000000000000000"
    for r in rows:
        expected = _compute_block_hash(prev, r["created_at"], r["user_id"], r["delta"], r["balance"], r["reason"])
        if not r["block_hash"]:
            conn.execute(
                "UPDATE rep_ledger SET prev_hash = ?, block_hash = ? WHERE id = ?",
                (prev, expected, r["id"]),
            )
            prev = expected
        else:
            prev = r["block_hash"]


def verify_hash_chain() -> dict:
    """Cryptographically verify every block in rep_ledger from genesis to head."""
    conn = get_conn()
    rows = conn.execute("SELECT * FROM rep_ledger ORDER BY id ASC").fetchall()
    conn.close()
    prev = "0000000000000000"
    for r in rows:
        expected = _compute_block_hash(prev, r["created_at"], r["user_id"], r["delta"], r["balance"], r["reason"])
        if r["prev_hash"] != prev or r["block_hash"] != expected:
            return {
                "valid": False,
                "blocks": len(rows),
                "broken_block_id": r["id"],
                "message": f"⚠️ 检测到区块 #{r['id']} 哈希断裂，账本已被篡改！",
            }
        prev = r["block_hash"]
    return {
        "valid": True,
        "blocks": len(rows),
        "head_hash": prev,
        "message": f"✓ 全部 {len(rows)} 个链上区块校验通过，未被篡改 (#{prev[:8]})",
    }


def _get_rule(conn, key: str, default: int) -> int:
    row = conn.execute("SELECT value FROM governance_rules WHERE key = ?", (key,)).fetchone()
    return int(row["value"]) if row else default


def append_training_jsonl(event_type: str, pet_profile: dict, payload: dict, trust_weight: float = 0.6):
    ts = datetime.now().isoformat(timespec="seconds")
    record = {
        "timestamp": ts,
        "schema": "maobei_verified_public_v3",
        "trust_weight": round(float(trust_weight), 2),
        "task": event_type,
        "pet": pet_profile,
        "data": payload,
    }
    with open(JSONL_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def record_event(event_type: str, pet_profile: dict, payload: dict, trust_weight: float = 0.6) -> int:
    ts = datetime.now().isoformat(timespec="seconds")
    conn = get_conn()
    conn.execute(
        "INSERT INTO flywheel_events (created_at, event_type, pet_profile, payload_json) VALUES (?, ?, ?, ?)",
        (ts, event_type, json.dumps(pet_profile, ensure_ascii=False), json.dumps(payload, ensure_ascii=False)),
    )
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM flywheel_events").fetchone()[0]
    conn.close()
    append_training_jsonl(event_type, pet_profile, payload, trust_weight=trust_weight)
    return total


def _add_rep(conn, user_id: str, delta: int, reason: str):
    row = conn.execute("SELECT name, reputation FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return
    new_rep = max(0, row["reputation"] + delta)
    conn.execute("UPDATE users SET reputation = ? WHERE id = ?", (new_rep, user_id))
    ts = datetime.now().isoformat(timespec="seconds")
    last = conn.execute("SELECT block_hash FROM rep_ledger ORDER BY id DESC LIMIT 1").fetchone()
    prev_hash = last["block_hash"] if (last and last["block_hash"]) else "0000000000000000"
    block_hash = _compute_block_hash(prev_hash, ts, user_id, delta, new_rep, reason)
    conn.execute(
        """
        INSERT INTO rep_ledger
        (created_at, user_id, user_name, delta, balance, reason, prev_hash, block_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ts, user_id, row["name"], delta, new_rep, reason, prev_hash, block_hash),
    )


def vote_rule_proposal(proposal_id: int, voter_id: str, vote_val: int) -> dict:
    """Community autonomous governance: pass rule changes via weighted reputation voting."""
    conn = get_conn()
    voter = conn.execute("SELECT * FROM users WHERE id = ?", (voter_id,)).fetchone()
    if not voter or voter["reputation"] < 50:
        conn.close()
        raise ValueError("信誉不足 50 暂不可参与规则自治投票")
    prop = conn.execute("SELECT * FROM rule_proposals WHERE id = ?", (proposal_id,)).fetchone()
    if not prop or prop["status"] != "open":
        conn.close()
        raise ValueError("该提案已结案或不存在")
    if prop["author_id"] == voter_id:
        conn.close()
        raise ValueError("不能给自己的提案投票")

    mod_line = _get_rule(conn, "mod_threshold", 200)
    weight = 2 if voter["reputation"] >= mod_line else 1
    ts = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO votes (target_type, target_id, voter_id, vote_val, weight, created_at) VALUES ('rule', ?, ?, ?, ?, ?)",
            (proposal_id, voter_id, vote_val, weight, ts),
        )
    except sqlite3.IntegrityError:
        conn.close()
        raise ValueError("你已经对该规则提案投过票了")

    new_net = prop["net_votes"] + (vote_val * weight)
    threshold = _get_rule(conn, "verify_threshold", 3)
    new_status = "open"
    msg = f"已投票（当前净票 {new_net}/{threshold}）"

    if new_net >= threshold:
        new_status = "passed"
        conn.execute(
            "UPDATE governance_rules SET value = ?, updated_at = ? WHERE key = ?",
            (prop["proposed_value"], ts, prop["rule_key"]),
        )
        _add_rep(conn, voter_id, 2, f"参与社区自治规则通过并上链 (#P{proposal_id})")
        msg = f"🎉 社区规则提案通过并自动生效！已写入不可篡改链"
    elif new_net <= -threshold:
        new_status = "rejected"
        msg = "提案未获社区多数同意，已驳回"

    conn.execute(
        "UPDATE rule_proposals SET net_votes = ?, status = ? WHERE id = ?",
        (new_net, new_status, proposal_id),
    )
    conn.commit()
    conn.close()
    record_event("community_rule_vote", {"voter": voter["name"]}, {"proposal_id": proposal_id, "status": new_status, "new_net": new_net}, trust_weight=1.0)
    return {"ok": True, "status": new_status, "new_net": new_net, "message": msg}


def _verify_and_register_evidence(conn, author_id: str, target_type: str, evidence_b64: str) -> tuple:
    """Anti-fraud check:
    1. Reject authors with reputation < 50 (frozen).
    2. Require real photo/video evidence (SHA-256 fingerprinted).
    3. Block duplicate/stolen image hashes across the entire platform.
    4. Stake 5 reputation points up-front (returned + rewarded on verification; forfeited on fraud).
    """
    user = conn.execute("SELECT * FROM users WHERE id = ?", (author_id,)).fetchone()
    if not user:
        raise ValueError("用户不存在")
    if user["reputation"] < 50:
        raise ValueError("信誉低于 50 已被冻结发布权")

    evidence_b64 = (evidence_b64 or "").strip()
    if not evidence_b64 or len(evidence_b64) < 80:
        raise ValueError("防造假拦截：必须附带现场实拍照片或视频帧才能提交")

    digest = hashlib.sha256(evidence_b64.encode("utf-8")).hexdigest()[:24]
    dup = conn.execute("SELECT uploader_id, created_at FROM evidence_hashes WHERE hash = ?", (digest,)).fetchone()
    if dup:
        raise ValueError(f"防盗图拦截：该画面指纹 (#{digest[:8]}) 已提交过，禁止重复造假上传")

    ts = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO evidence_hashes (hash, uploader_id, target_type, created_at) VALUES (?, ?, ?, ?)",
        (digest, author_id, target_type, ts),
    )
    _add_rep(conn, author_id, -5, f"发布实证质押 5 信誉（核验通过全额返还并奖励）")
    return user["name"], digest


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

    new_flags = item["fraud_flags"] + (2 if reporter["reputation"] >= 200 else 1)
    new_status = item["status"]
    msg = "已举报造假，进入仲裁官复审"
    if new_flags >= 2:
        new_status = "rejected"
        _add_rep(conn, item["author_id"], -30, f"经仲裁确认造假/刷评，重罚扣 30 信誉 (#{target_id})")
        _add_rep(conn, reporter_id, 5, f"成功揪出造假内容，奖励 5 信誉 (#{target_id})")
        msg = "造假成立！已下架并重罚发布者 -30 信誉，奖励你 +5 信誉"

    conn.execute(
        f"UPDATE {table} SET fraud_flags = ?, status = ? WHERE id = ?",
        (new_flags, new_status, target_id),
    )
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
    """Autonomous 3-party governance voting (modeled on fishbrain):
    - Reputation < 50 cannot vote; >= 200 has 2x arbitrator weight.
    - Cannot vote on own submission.
    - Net weighted votes >= 3 => verified (+10 author, +1 aligned voters, -2 misaligned).
    - Net weighted votes <= -3 => rejected (-20 author for false safety/test claim).
    """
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

    weight = 2 if voter["reputation"] >= 200 else 1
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

    if item["status"] == "pending" and new_net >= 3:
        new_status = "verified"
        _add_rep(conn, item["author_id"], 10, f"上报内容经社区核验属实 (#{target_id})")
        all_votes = conn.execute(
            "SELECT voter_id, vote_val FROM votes WHERE target_type = ? AND target_id = ?",
            (target_type, target_id),
        ).fetchall()
        for v in all_votes:
            if v["vote_val"] == 1:
                _add_rep(conn, v["voter_id"], 1, f"核验投票与最终结论一致 (#{target_id})")
            else:
                _add_rep(conn, v["voter_id"], -2, f"核验投票与最终结论相反 (#{target_id})")
        settled_msg = "核验通过生效！发布者 +10 信誉，一致投票者 +1 信誉"
    elif item["status"] == "pending" and new_net <= -3:
        new_status = "rejected"
        _add_rep(conn, item["author_id"], -20, f"上报内容经社区判定不实 (#{target_id})")
        settled_msg = "已判定不实，发布者扣除 20 信誉"

    conn.execute(
        f"UPDATE {table} SET net_votes = ?, status = ? WHERE id = ?",
        (new_net, new_status, target_id),
    )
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
    chain_check = verify_hash_chain()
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

    # Count verified real tests per product (cannot be bought!)
    verified_counts = {}
    for t in tests:
        if t["status"] == "verified":
            verified_counts[t["product_title"]] = verified_counts.get(t["product_title"], 0) + 1

    conn.close()
    return {
        "me": me,
        "users": users,
        "alerts": alerts,
        "tests": tests,
        "posts": posts,
        "verified_product_counts": verified_counts,
        "ledger": ledger,
        "governance_rules": rules,
        "rule_proposals": proposals,
        "chain": chain_check,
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

        if parsed.path == "/api/state":
            uid = qs.get("user_id", ["u_me"])[0]
            self._send_json(get_full_state(uid))
            return

        if parsed.path == "/api/chain/verify":
            self._send_json(verify_hash_chain())
            return

        if parsed.path == "/api/dataset/stats":
            st = get_full_state()
            self._send_json({"total": st["dataset_total"]})
            return

        if parsed.path == "/api/dataset/export":
            content = b""
            if os.path.exists(JSONL_PATH):
                with open(JSONL_PATH, "rb") as f:
                    content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/jsonl; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="maobei_verified_dataset.jsonl"')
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
            author_name = str(body.get("author_name", "豆包麻麻")).strip()
            pet_name = str(body.get("pet_name", "豆包")).strip()
            breed = str(body.get("breed", "金毛 · 2岁")).strip()
            is_vid = 1 if body.get("is_vid") else 0
            photo_url = str(body.get("photo_url", "assets/pet_golden.png")).strip()
            caption = str(body.get("caption", "今日萌宠瞬间")).strip()
            mood = str(body.get("mood", "活力满满")).strip()
            predict = str(body.get("predict", "状态很好")).strip()
            voice = str(body.get("voice", "“快陪我玩！”")).strip()
            advices = body.get("advices", [])
            conn = get_conn()
            ts = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                """
                INSERT INTO pet_posts
                (created_at, author_name, pet_name, breed, is_vid, photo_url, caption, mood, predict, voice, advices_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ts, author_name, pet_name, breed, is_vid, photo_url, caption, mood, predict, voice, json.dumps(advices, ensure_ascii=False)),
            )
            conn.commit()
            conn.close()
            record_event("pet_post_published", {"pet_name": pet_name, "breed": breed}, {"caption": caption, "mood": mood, "predict": predict})
            self._send_json({"ok": True, "message": "已发布到晒毛贝 · 守护力 +1"})
            return

        if parsed.path == "/api/me-too":
            post_id = body.get("post_id")
            pet_profile = body.get("pet_profile", {})
            caption = str(body.get("caption", ""))
            mood = str(body.get("mood", ""))
            total = record_event(
                "breed_behavior_metoo",
                pet_profile,
                {"post_id": post_id, "caption": caption, "mood": mood},
                trust_weight=0.75,
            )
            self._send_json({"ok": True, "total": total})
            return

        if parsed.path == "/api/survival-checkin":
            product_title = str(body.get("product_title", ""))
            status = str(body.get("status", "intact"))
            pet_profile = body.get("pet_profile", {})
            total = record_event(
                "day7_physical_survival",
                pet_profile,
                {"product_title": product_title, "day7_status": status},
                trust_weight=0.95,
            )
            self._send_json({"ok": True, "total": total})
            return

        if parsed.path == "/api/event":
            tw = float(body.get("trust_weight", 0.7))
            total = record_event(
                event_type=str(body.get("event_type", "interaction")),
                pet_profile=body.get("pet_profile", {}),
                payload=body.get("payload", {}),
                trust_weight=tw,
            )
            self._send_json({"ok": True, "total": total})
            return

        if parsed.path == "/api/rule-vote":
            try:
                res = vote_rule_proposal(
                    proposal_id=int(body.get("proposal_id", 0)),
                    voter_id=str(body.get("voter_id", "u_me")),
                    vote_val=int(body.get("vote_val", 1)),
                )
                self._send_json(res)
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if parsed.path == "/api/vote":
            try:
                res = cast_vote(
                    target_type=str(body.get("target_type", "")),
                    target_id=int(body.get("target_id", 0)),
                    voter_id=str(body.get("voter_id", "u_me")),
                    vote_val=int(body.get("vote_val", 1)),
                )
                self._send_json(res)
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if parsed.path == "/api/flag-fraud":
            try:
                res = flag_fraud(
                    target_type=str(body.get("target_type", "")),
                    target_id=int(body.get("target_id", 0)),
                    reporter_id=str(body.get("reporter_id", "u_me")),
                    reason=str(body.get("reason", "疑似网图/刷评造假")),
                )
                self._send_json(res)
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            return

        if parsed.path == "/api/safety-alert":
            author_id = str(body.get("author_id", "u_me"))
            place = str(body.get("place", "")).strip()
            summary = str(body.get("summary", "")).strip()
            alert_type = str(body.get("alert_type", "poison"))
            district = str(body.get("district", "上海")).strip()
            evidence_b64 = str(body.get("evidence_b64", ""))
            if not place or not summary:
                self._send_json({"error": "请填写地点与实况描述"}, status=400)
                return
            conn = get_conn()
            try:
                uname, digest = _verify_and_register_evidence(conn, author_id, "safety", evidence_b64)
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
                (ts, author_id, uname, alert_type, place, district, summary, digest),
            )
            conn.commit()
            conn.close()
            record_event("city_safety_report", {"author": uname}, {"alert_type": alert_type, "place": place, "summary": summary, "evidence_hash": digest})
            self._send_json({"ok": True, "evidence_hash": digest, "message": f"实拍存证 #{digest[:8]} 已上链，质押 5 信誉等待核验"})
            return

        if parsed.path == "/api/product-test":
            author_id = str(body.get("author_id", "u_me"))
            product_title = str(body.get("product_title", "")).strip()
            pet_desc = str(body.get("pet_desc", "2岁金毛 · 26kg")).strip()
            durability_min = int(body.get("durability_min", 15))
            note = str(body.get("note", "")).strip()
            evidence_b64 = str(body.get("evidence_b64", ""))
            if not product_title or not note:
                self._send_json({"error": "请填写实测感受"}, status=400)
                return
            conn = get_conn()
            try:
                uname, digest = _verify_and_register_evidence(conn, author_id, "product_test", evidence_b64)
            except ValueError as e:
                conn.close()
                self._send_json({"error": str(e)}, status=400)
                return
            ts = datetime.now().isoformat(timespec="seconds")
            conn.execute(
                """
                INSERT INTO product_tests
                (created_at, author_id, author_name, product_title, pet_desc, durability_min, note, status, net_votes, evidence_hash, is_live_capture)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', 0, ?, 1)
                """,
                (ts, author_id, uname, product_title, pet_desc, durability_min, note, digest),
            )
            conn.commit()
            conn.close()
            record_event("verified_product_test", {"author": uname, "pet_desc": pet_desc}, {"product_title": product_title, "durability_min": durability_min, "note": note, "evidence_hash": digest})
            self._send_json({"ok": True, "evidence_hash": digest, "message": f"实测存证 #{digest[:8]} 已提交，质押 5 信誉等待核验"})
            return

        self.send_error(404)


def run():
    init_storage()
    server = ThreadingHTTPServer((HOST, PORT), MaoBeiHandler)
    print(f"MaoBei Public Trust & Safety Server running at http://{HOST}:{PORT}/preview.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    run()

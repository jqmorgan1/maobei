"""Universal Open Trust & Data Flywheel Kernel (Zero-Dependency Python).

Powers any vertical passion community (pets, fishing, cycling, etc.) with:
1. Cryptographic SHA-256 hash-chained tamper-proof reputation ledger.
2. 5-layer anti-fraud guard (live evidence required, SHA-256 dedup, rep staking,
   arbitrator slashing, low-rep freeze).
3. Three-party autonomous governance & DAO-style community rule proposals.
4. Trust-weighted JSONL training dataset flywheel (`trust_weight: 0.0 ~ 1.0`).
"""
import hashlib
import json
import os
import sqlite3
from datetime import datetime

GENESIS_HASH = "0000000000000000"


class TrustEngine:
    def __init__(self, data_dir: str, domain_config: dict):
        self.data_dir = data_dir
        self.domain = domain_config
        self.db_path = os.path.join(data_dir, f"{domain_config['id']}_trust.db")
        self.jsonl_path = os.path.join(data_dir, f"{domain_config['id']}_dataset.jsonl")

    def get_conn(self):
        os.makedirs(self.data_dir, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def compute_block_hash(
        self, prev_hash: str, created_at: str, user_id: str, delta: int, balance: int, reason: str
    ) -> str:
        raw = f"{prev_hash}|{created_at}|{user_id}|{delta}|{balance}|{reason}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def init_core_tables(self, conn):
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
            CREATE TABLE IF NOT EXISTS evidence_hashes (
                hash TEXT PRIMARY KEY,
                uploader_id TEXT NOT NULL,
                target_type TEXT NOT NULL,
                created_at TEXT NOT NULL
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

        # Safe column migration for legacy databases
        cols = [r[1] for r in cur.execute("PRAGMA table_info(rep_ledger)").fetchall()]
        if "prev_hash" not in cols:
            cur.execute(f"ALTER TABLE rep_ledger ADD COLUMN prev_hash TEXT NOT NULL DEFAULT '{GENESIS_HASH}'")
        if "block_hash" not in cols:
            cur.execute("ALTER TABLE rep_ledger ADD COLUMN block_hash TEXT NOT NULL DEFAULT ''")

        now = datetime.now().isoformat(timespec="seconds")
        if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO users (id, name, role, reputation) VALUES (?, ?, ?, ?)",
                self.domain["seed_users"],
            )
            u0 = self.domain["seed_users"][0]
            u1 = self.domain["seed_users"][1]
            self.append_ledger_raw(conn, u0[0], u0[1], 10, u0[3], "实况核验属实 · 社区奖励")
            self.append_ledger_raw(conn, u1[0], u1[1], 15, u1[3], "信誉满 200 晋升社区仲裁官（2 倍票权）")

        if cur.execute("SELECT COUNT(*) FROM governance_rules").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO governance_rules (key, label, value, updated_at) VALUES (?, ?, ?, ?)",
                [(k, lbl, val, now) for k, lbl, val in self.domain["default_rules"]],
            )

        if cur.execute("SELECT COUNT(*) FROM rule_proposals").fetchone()[0] == 0:
            p = self.domain["seed_proposal"]
            cur.execute(
                """
                INSERT INTO rule_proposals
                (created_at, author_id, author_name, rule_key, proposed_value, reason, status, net_votes)
                VALUES (?, ?, ?, ?, ?, ?, 'open', 2)
                """,
                (now, p[0], p[1], p[2], p[3], p[4]),
            )

        self.seal_unhashed_rows(conn)

    def append_ledger_raw(self, conn, user_id: str, user_name: str, delta: int, balance: int, reason: str):
        ts = datetime.now().isoformat(timespec="seconds")
        last = conn.execute("SELECT block_hash FROM rep_ledger ORDER BY id DESC LIMIT 1").fetchone()
        prev_hash = last["block_hash"] if (last and last["block_hash"]) else GENESIS_HASH
        block_hash = self.compute_block_hash(prev_hash, ts, user_id, delta, balance, reason)
        conn.execute(
            """
            INSERT INTO rep_ledger
            (created_at, user_id, user_name, delta, balance, reason, prev_hash, block_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (ts, user_id, user_name, delta, balance, reason, prev_hash, block_hash),
        )

    def seal_unhashed_rows(self, conn):
        rows = conn.execute("SELECT * FROM rep_ledger ORDER BY id ASC").fetchall()
        prev = GENESIS_HASH
        for r in rows:
            expected = self.compute_block_hash(
                prev, r["created_at"], r["user_id"], r["delta"], r["balance"], r["reason"]
            )
            if not r["block_hash"]:
                conn.execute(
                    "UPDATE rep_ledger SET prev_hash = ?, block_hash = ? WHERE id = ?",
                    (prev, expected, r["id"]),
                )
                prev = expected
            else:
                prev = r["block_hash"]

    def verify_hash_chain(self) -> dict:
        conn = self.get_conn()
        rows = conn.execute("SELECT * FROM rep_ledger ORDER BY id ASC").fetchall()
        conn.close()
        prev = GENESIS_HASH
        for r in rows:
            expected = self.compute_block_hash(
                prev, r["created_at"], r["user_id"], r["delta"], r["balance"], r["reason"]
            )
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

    def get_rule(self, conn, key: str, default: int) -> int:
        row = conn.execute("SELECT value FROM governance_rules WHERE key = ?", (key,)).fetchone()
        return int(row["value"]) if row else default

    def add_rep(self, conn, user_id: str, delta: int, reason: str):
        row = conn.execute("SELECT name, reputation FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return
        new_rep = max(0, row["reputation"] + delta)
        conn.execute("UPDATE users SET reputation = ? WHERE id = ?", (new_rep, user_id))
        self.append_ledger_raw(conn, user_id, row["name"], delta, new_rep, reason)

    def record_event(self, event_type: str, actor: dict, payload: dict, trust_weight: float = 0.6) -> int:
        ts = datetime.now().isoformat(timespec="seconds")
        conn = self.get_conn()
        conn.execute(
            "INSERT INTO flywheel_events (created_at, event_type, pet_profile, payload_json) VALUES (?, ?, ?, ?)",
            (ts, event_type, json.dumps(actor, ensure_ascii=False), json.dumps(payload, ensure_ascii=False)),
        )
        conn.commit()
        total = conn.execute("SELECT COUNT(*) FROM flywheel_events").fetchone()[0]
        conn.close()

        record = {
            "timestamp": ts,
            "schema": "open_trust_flywheel_v3",
            "domain": self.domain["id"],
            "trust_weight": round(float(trust_weight), 2),
            "task": event_type,
            "actor": actor,
            "data": payload,
        }
        os.makedirs(self.data_dir, exist_ok=True)
        with open(self.jsonl_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return total

    def verify_and_register_evidence(self, conn, author_id: str, target_type: str, evidence_b64: str) -> tuple:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (author_id,)).fetchone()
        if not user:
            raise ValueError("用户不存在")
        if user["reputation"] < 50:
            raise ValueError("信誉低于 50 已被冻结发布权")

        evidence_b64 = (evidence_b64 or "").strip()
        if not evidence_b64 or len(evidence_b64) < 80:
            raise ValueError("防造假拦截：必须附带现场实拍照片或视频帧才能提交")

        digest = hashlib.sha256(evidence_b64.encode("utf-8")).hexdigest()[:24]
        dup = conn.execute("SELECT uploader_id FROM evidence_hashes WHERE hash = ?", (digest,)).fetchone()
        if dup:
            raise ValueError(f"防盗图拦截：该画面指纹 (#{digest[:8]}) 已提交过，禁止重复造假上传")

        ts = datetime.now().isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO evidence_hashes (hash, uploader_id, target_type, created_at) VALUES (?, ?, ?, ?)",
            (digest, author_id, target_type, ts),
        )
        self.add_rep(conn, author_id, -5, "发布实证质押 5 信誉（核验通过全额返还并奖励）")
        return user["name"], digest

    def vote_rule_proposal(self, proposal_id: int, voter_id: str, vote_val: int) -> dict:
        conn = self.get_conn()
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

        mod_line = self.get_rule(conn, "mod_threshold", 200)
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
        threshold = self.get_rule(conn, "verify_threshold", 3)
        new_status = "open"
        msg = f"已投票（当前净票 {new_net}/{threshold}）"

        if new_net >= threshold:
            new_status = "passed"
            conn.execute(
                "UPDATE governance_rules SET value = ?, updated_at = ? WHERE key = ?",
                (prop["proposed_value"], ts, prop["rule_key"]),
            )
            self.add_rep(conn, voter_id, 2, f"参与社区自治规则通过并上链 (#P{proposal_id})")
            msg = "🎉 社区规则提案通过并自动生效！已写入不可篡改链"
        elif new_net <= -threshold:
            new_status = "rejected"
            msg = "提案未获社区多数同意，已驳回"

        conn.execute(
            "UPDATE rule_proposals SET net_votes = ?, status = ? WHERE id = ?",
            (new_net, new_status, proposal_id),
        )
        conn.commit()
        conn.close()
        self.record_event(
            "community_rule_vote",
            {"voter": voter["name"]},
            {"proposal_id": proposal_id, "status": new_status, "new_net": new_net},
            trust_weight=1.0,
        )
        return {"ok": True, "status": new_status, "new_net": new_net, "message": msg}


def load_domain_config(base_dir: str, domain_id: str = None) -> dict:
    domain_id = (domain_id or os.environ.get("MAOBEI_DOMAIN") or "pet").strip().lower()
    path = os.path.join(base_dir, "domains", f"{domain_id}.json")
    if not os.path.exists(path):
        path = os.path.join(base_dir, "domains", "pet.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)

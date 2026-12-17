"""毛贝 (MaoBei) 三方共治、5 层防造假与数据飞轮 8 项自动化验证测试（零依赖）."""
import json
import os
import tempfile

import server


def run_tests():
    with tempfile.TemporaryDirectory() as tmp:
        server.DATA_DIR = tmp
        server.DB_PATH = os.path.join(tmp, "test.db")
        server.JSONL_PATH = os.path.join(tmp, "test.jsonl")
        server.init_storage()

        # 1. Initial state & seeded posts/alerts/tests
        st = server.get_full_state("u_me")
        assert len(st["posts"]) == 4, "Should seed 4 editorial pet posts"
        assert len(st["alerts"]) == 3, "Should seed 3 Shanghai safety alerts"
        assert st["me"]["reputation"] == 128

        # 2. Anti-fraud: block submission without live photo evidence
        try:
            conn = server.get_conn()
            server._verify_and_register_evidence(conn, "u_me", "safety", "")
            assert False, "Empty evidence should be rejected"
        except ValueError as e:
            assert "防造假拦截" in str(e)
        finally:
            conn.close()

        # 3. Valid live photo evidence stakes 5 rep and registers SHA-256 hash
        fake_photo = "data:image/jpeg;base64," + ("A" * 120)
        conn = server.get_conn()
        uname, digest = server._verify_and_register_evidence(conn, "u_me", "safety", fake_photo)
        conn.commit()
        conn.close()
        assert uname == "豆包麻麻" and len(digest) == 24
        assert server.get_full_state("u_me")["me"]["reputation"] == 123

        # 4. Anti-fraud: block duplicate / stolen photo hash across platform
        try:
            conn = server.get_conn()
            server._verify_and_register_evidence(conn, "u_venue", "safety", fake_photo)
            assert False, "Duplicate photo hash should be blocked"
        except ValueError as e:
            assert "防盗图拦截" in str(e)
        finally:
            conn.close()

        # 5. Anti-fraud: block self-voting
        pending_alert = next(a for a in st["alerts"] if a["status"] == "pending")
        try:
            server.cast_vote("safety", pending_alert["id"], pending_alert["author_id"], 1)
            assert False, "Self-voting should be blocked"
        except ValueError as e:
            assert "不能给自己" in str(e)

        # 6. Weighted vote settles pending alert -> verified & records public ledger
        res = server.cast_vote("safety", pending_alert["id"], "u_me", 1)
        assert res["status"] == "verified"
        st2 = server.get_full_state("u_me")
        assert st2["me"]["reputation"] == 124, "Aligned voter should get +1 rep"

        # 7. Fraud flag by arbitrator (rep >= 200, 2x weight) slashes faker -30 & rewards reporter +5
        # u_mod started at 215, got +10 when their alert verified in step 6 (=225), now +5 (=230)
        res_fraud = server.flag_fraud("safety", 2, "u_mod", "疑似网图造假")
        assert res_fraud["status"] == "rejected"
        st3 = server.get_full_state("u_mod")
        assert st3["me"]["reputation"] == 230, "Whistleblower arbitrator should be 215 + 10 + 5 = 230"

        # 8. Trust-weighted JSONL output verification
        server.record_event("day7_physical_survival", {"breed": "金毛"}, {"day7_status": "intact"}, trust_weight=0.95)
        with open(server.JSONL_PATH, encoding="utf-8") as f:
            lines = [json.loads(line) for line in f if line.strip()]
        assert len(lines) >= 3
        assert any(r["task"] == "day7_physical_survival" and r["trust_weight"] == 0.95 for r in lines)
        assert any(r["task"] == "anti_fraud_report" and r["trust_weight"] == 0.0 for r in lines)

        # 9. Community autonomous rule proposal voting updates live governance_rules
        res_prop = server.vote_rule_proposal(1, "u_me", 1)
        assert res_prop["status"] == "passed"
        conn = server.get_conn()
        assert server._get_rule(conn, "fraud_penalty", 30) == 40, "Passed proposal should update live fraud_penalty to 40"
        conn.close()

        # 10. Cryptographic SHA-256 hash chain verification & real tamper detection
        ok_chain = server.verify_hash_chain()
        assert ok_chain["valid"] is True and ok_chain["blocks"] >= 5

        # Simulate a rogue admin secretly editing 1 character in rep_ledger in SQLite
        conn = server.get_conn()
        conn.execute("UPDATE rep_ledger SET delta = 999 WHERE id = 1")
        conn.commit()
        conn.close()
        tampered = server.verify_hash_chain()
        assert tampered["valid"] is False and tampered["broken_block_id"] == 1

        # 11. Universal TrustEngine boots cleanly across ALL 3 vertical domain skins (pet / fishing / cycling)
        import trust_core
        for dom_id in ("pet", "fishing", "cycling"):
            cfg = trust_core.load_domain_config(server.BASE_DIR, dom_id)
            eng = trust_core.TrustEngine(os.path.join(tmp, f"dom_{dom_id}"), cfg)
            c = eng.get_conn()
            eng.init_core_tables(c)
            c.commit()
            c.close()
            vc = eng.verify_hash_chain()
            assert vc["valid"] is True and vc["blocks"] == 2, f"Domain {dom_id} chain failed"

        print("ALL 11 TESTS PASSED! (Universal trust_core across pet/fishing/cycling, SHA-256 chain, DAO rules, 5-layer anti-fraud)")


if __name__ == "__main__":
    run_tests()

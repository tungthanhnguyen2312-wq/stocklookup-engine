"""Offline K19 policy and observer tests using only synthetic evidence."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import canonical_post_close_pipeline as pipeline
from stocklookup_core.decision import post_handoff_presentation_attestation as observer
from stocklookup_core.decision import private_owner_surface as dashboard
from stocklookup_core.evidence import feedback_publication as publication
from stocklookup_core.research.ai_handoff_publication import _presentation_observer_payload
from tests.test_private_owner_surface import _track_record_sections
from tools.replay.market_data_recovery.first_real_session_acceptance import feedback_rows


FRIDAY = "2026-12-04"
MONDAY = "2026-12-07"
CALENDAR = {
    "segments": [{"start": "2026-11-27", "end": "2026-12-14",
                  "sessions": ["2026-11-27", FRIDAY, MONDAY, "2026-12-10", "2026-12-11", "2026-12-14"]}],
    "overlap_disagreements": [],
}


class WeeklyFeedback(unittest.TestCase):
    def publish_prior(self, evidence):
        path = evidence / observer.POST_FEEDBACK / FRIDAY / observer.FEEDBACK_FILE
        publication.publish_feedback(path, rows=lambda: iter(()), sections=_track_record_sections(),
                                     store_root=evidence / publication.STORE, session=FRIDAY)
        status = path.parent.parent / MONDAY / (path.name + ".status.json")
        status.parent.mkdir()
        status.write_text(json.dumps({"status": observer.DEFERRED, "session": MONDAY,
                                      "last_publication_session": FRIDAY}), encoding="utf-8")
        return status

    def test_policy(self):
        run = observer.should_run_feedback
        self.assertTrue(run("2026-12-11", FRIDAY, CALENDAR))
        self.assertFalse(run("2026-12-10", FRIDAY, CALENDAR))
        shortened = {"segments": [dict(CALENDAR["segments"][0],
                                       sessions=["2026-11-27", FRIDAY, MONDAY, "2026-12-10", "2026-12-14"])],
                     "overlap_disagreements": []}
        self.assertTrue(run("2026-12-10", FRIDAY, shortened))
        self.assertTrue(run(MONDAY, "2026-11-27", CALENDAR))
        self.assertTrue(run(MONDAY, None, CALENDAR))
        self.assertTrue(run(MONDAY, FRIDAY, None))
        self.assertTrue(run(MONDAY, FRIDAY, CALENDAR, daily=True))
        conflict = dict(CALENDAR, overlap_disagreements=[{"sessions": ["2026-12-11"]}])
        self.assertTrue(run(MONDAY, FRIDAY, conflict))

    def test_defer_and_daily_switch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            previous = root / "operations-review" / observer.POST_FEEDBACK / FRIDAY / observer.FEEDBACK_FILE
            with patch.dict("os.environ", {"STOCK_LOOKUP_FEEDBACK_DAILY": "0"}), \
                    patch.object(observer, "latest_feedback", return_value=previous), \
                    patch("stocklookup_core.evidence.prospective_pit_capture_retention.calendar_evidence_at_cutoff",
                          return_value=CALENDAR), \
                    patch.object(pipeline, "run_bounded_prospective_feedback",
                                 return_value={"status": "COLLECTED", "artifact_identity": "fresh"}) as child:
                result = pipeline.run_post_handoff_prospective_outcome_feedback(root, MONDAY)
                child.assert_not_called()
                self.assertEqual(result["status"], observer.DEFERRED)
                self.assertEqual(result["last_publication_session"], FRIDAY)
                self.assertNotIn("artifact_identity", result)
                status = previous.parent.parent / MONDAY / (previous.name + ".status.json")
                self.assertEqual(json.loads(status.read_bytes()), result)
                with patch.dict("os.environ", {"STOCK_LOOKUP_FEEDBACK_DAILY": "1"}):
                    self.assertEqual(pipeline.run_post_handoff_prospective_outcome_feedback(root, MONDAY)["status"],
                                     "COLLECTED")
                child.assert_called_once()

    def test_lost_deferral_record_takes_the_normal_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            previous = root / "operations-review" / observer.POST_FEEDBACK / FRIDAY / observer.FEEDBACK_FILE
            with patch.dict("os.environ", {"STOCK_LOOKUP_FEEDBACK_DAILY": "0"}), \
                    patch.object(observer, "latest_feedback", return_value=previous), \
                    patch("stocklookup_core.evidence.prospective_pit_capture_retention.calendar_evidence_at_cutoff",
                          return_value=CALENDAR), \
                    patch("stocklookup_core.acquisition.feedback_resource_guard.os.replace", side_effect=PermissionError), \
                    patch.object(pipeline, "run_bounded_prospective_feedback",
                                 return_value={"status": "FAILED", "reason_code": "TEST"}) as bounded:
                result = pipeline.run_post_handoff_prospective_outcome_feedback(root, MONDAY)
            bounded.assert_called_once()
            self.assertEqual(result["status"], "UNAVAILABLE")

    def test_summary_handoff_and_verification(self):
        feedback = {"status": observer.DEFERRED, "session": MONDAY, "last_publication_session": FRIDAY}
        expected = {"status": observer.DEFERRED, "identity": None, "last_publication_session": FRIDAY}
        self.assertEqual(observer.feedback_summary(feedback), expected)
        key = "post_handoff_prospective_decision_feedback"
        self.assertEqual(_presentation_observer_payload(MONDAY, {key: feedback})[key], expected)
        rows = feedback_rows({"post": feedback})
        post = next(row for row in rows if row["capability"] == "feedback_post_handoff")
        self.assertEqual(post["state"], "OPEN")
        self.assertFalse(post["details"]["gates_capture"])

    def test_dashboard_as_of(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence = root / "operations-review"
            status = self.publish_prior(evidence)
            track = dashboard._load_decision_track_record(root, MONDAY)
            self.assertEqual(track["status"], "AVAILABLE")
            self.assertEqual(track["session"], MONDAY)
            self.assertEqual(track["artifact_session"], FRIDAY)
            self.assertIn("esc(track.artifact_session)", dashboard._PRIVATE_OWNER_HOLDINGS_JS)
            self.assertIsNone(observer.latest_feedback(evidence, "2026-12-03"))
            status.write_text('{"status":"UNAVAILABLE"}', encoding="utf-8")
            self.assertEqual(dashboard._load_decision_track_record(root, MONDAY)["status"], "UNAVAILABLE")

    def test_coverage_uses_prior_session(self):
        from stocklookup_core.decision import decision_intelligence_coverage_calibration as coverage

        with tempfile.TemporaryDirectory() as directory:
            evidence = Path(directory)
            self.publish_prior(evidence)
            with patch.object(coverage, "load_retained_coverage",
                              return_value={"rows": [], "summary": {}, "index_identity": "fixture"}), \
                    patch.object(coverage.panel, "index_retained_root", return_value={"rows": []}), \
                    patch.object(coverage.panel, "enrich_panel", return_value={"rows": []}), \
                    patch.object(coverage, "panel_field_census", return_value={}), \
                    patch.object(coverage, "focus_reports", return_value={}):
                result = coverage.retained_closure(evidence, session=MONDAY)
                self.assertEqual(result["calibration"]["feedback_session"], FRIDAY)

    def test_weekly_parent_and_intervening_decisions(self):
        from tests.test_prospective_feedback_streaming import _add_modern, _build, _corpus

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            family = root / "operations-review" / observer.POST_FEEDBACK
            _corpus(root)
            parent = family / "2026-01-09" / observer.FEEDBACK_FILE
            _build(root, parent, state, incremental_publication=True)
            for step in range(10, 17):
                _add_modern(root, f"2026-01-{step}", step)
            output = family / "2026-01-16" / observer.FEEDBACK_FILE
            _build(root, output, state, incremental_publication=True)
            reader = publication.open_feedback(output)
            try:
                self.assertEqual(reader.parent.path, parent.resolve())
                sessions = {record["decision_session"] for record in reader.iter_feedback_records()}
                self.assertTrue({f"2026-01-{step}" for step in range(10, 17)} <= sessions)
            finally:
                reader.store.close()
                reader.parent.store.close()

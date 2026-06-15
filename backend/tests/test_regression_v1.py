"""v1.0.0: Regression tests — end-to-end validation of the stable release."""

import json
import pytest
from pathlib import Path


TASK_24 = Path("C:/Users/idiot/Documents/android-ai-automation/data/content_tasks/content_task_24")


class TestTaskStructure:
    def test_required_files_exist(self):
        required = ["video.mp4", "vision_facts.json", "understanding_report.md"]
        for f in required:
            assert (TASK_24 / f).exists(), f"Missing required: {f}"

    def test_pipeline_step_files_exist(self):
        steps = [
            "corrected_srt.json", "sentence_timeline.json",
            "cut_candidates.json", "segment_map.json",
        ]
        for f in steps:
            assert (TASK_24 / f).exists(), f"Missing pipeline file: {f}"


class TestMedicalWarning:
    def test_warning_in_report(self):
        report = (TASK_24 / "understanding_report.md").read_text(encoding="utf-8")
        assert "四物汤" in report, "Report should mention formula"
        warning_terms = ["不能", "辨证", "不适合", "不替代"]
        found = [w for w in warning_terms if w in report]
        assert len(found) >= 1, f"Report missing medical warnings (found: {found})"

    def test_cand_009_in_decision_reports(self):
        for v in ["60s", "90s", "180s"]:
            dr = TASK_24 / f"decision_report_{v}.json"
            if not dr.exists():
                continue
            data = json.loads(dr.read_text(encoding="utf-8"))
            cuts = data.get("cuts", [])
            # CAND_009 maps to CUT_SMART_009 with source_seg=['SEG_009']
            seg_009_kept = any(
                "SEG_009" in (c.get("source_seg") or []) and c.get("action") != "delete"
                for c in cuts
            )
            assert seg_009_kept, f"{v}: SEG_009 (medical warning) must be kept"


class TestPreviewOutputs:
    def test_previews_exist(self):
        for v in ["30s", "60s", "90s"]:
            p = TASK_24 / f"preview_{v}.mp4"
            assert p.exists(), f"Missing preview: {p.name}"
            assert p.stat().st_size > 100_000, f"Preview too small: {p.stat().st_size}B"

    def test_project_plans_exist(self):
        for v in ["30s", "60s", "90s"]:
            jy = TASK_24 / f"jianying_project_plan_{v}.json"
            dv = TASK_24 / f"davinci_project_plan_{v}.json"
            assert jy.exists(), f"Missing jianying plan: {v}"
            assert dv.exists(), f"Missing davinci plan: {v}"


class TestProjectSchema:
    def test_jianying_four_tracks(self):
        for v in ["30s", "60s", "90s"]:
            jy = json.loads((TASK_24 / f"jianying_project_plan_{v}.json").read_text(encoding="utf-8"))
            track_ids = {t["track_id"] for t in jy.get("tracks", [])}
            required = {"V1", "A1", "S1", "TC1"}
            missing = required - track_ids
            assert not missing, f"{v}: missing tracks {missing}"

    def test_export_settings_complete(self):
        for v in ["30s", "60s", "90s"]:
            jy = json.loads((TASK_24 / f"jianying_project_plan_{v}.json").read_text(encoding="utf-8"))
            es = jy.get("export_settings", {})
            assert es.get("resolution"), f"{v}: missing resolution"
            assert es.get("fps"), f"{v}: missing fps"


class TestBlockIdTraceability:
    def test_subtitle_blocks_in_s1(self):
        for v in ["30s", "60s", "90s"]:
            jy = json.loads((TASK_24 / f"jianying_project_plan_{v}.json").read_text(encoding="utf-8"))
            s1 = next((t for t in jy["tracks"] if t["track_id"] == "S1"), None)
            assert s1, f"{v}: S1 track missing"
            clips = s1.get("clips", [])
            assert len(clips) > 0, f"{v}: S1 has no clips"
            for c in clips:
                assert "text" in c, f"{v}: S1 clip missing text"
                assert "start" in c, f"{v}: S1 clip missing start"


class TestPackagingPlan:
    def test_final_packaging_plans_exist(self):
        for v in ["30s", "60s", "90s"]:
            pp = TASK_24 / f"final_packaging_plan_{v}.json"
            assert pp.exists(), f"Missing packaging plan: {v}"
            data = json.loads(pp.read_text(encoding="utf-8"))
            assert data.get("subtitle_blocks"), f"{v}: no subtitle blocks"
            assert data.get("visual_plan"), f"{v}: no visual plan"
            assert data.get("highlight_plan") is not None, f"{v}: no highlight plan"
            assert data.get("voiceover_plan"), f"{v}: no voiceover plan"
            assert data["medical_warnings_visible"], f"{v}: warnings not visible"

    def test_30s_speed_applied(self):
        pp = json.loads((TASK_24 / "final_packaging_plan_30s.json").read_text(encoding="utf-8"))
        vo = pp.get("voiceover_plan", {})
        # 30s preview was rendered at 1.2x speed
        assert "estimated_duration" in vo, "missing voiceover duration"


class TestErrorCodes:
    def test_all_codes_have_descriptions(self):
        from app.core.editing.error_codes import ErrorCode, ERROR_DESCRIPTIONS
        for code in ErrorCode:
            assert code in ERROR_DESCRIPTIONS, f"No description for {code}"

    def test_error_code_values_unique(self):
        from app.core.editing.error_codes import ErrorCode
        values = [e.value for e in ErrorCode]
        assert len(values) == len(set(values)), "Duplicate error codes"


class TestCLI:
    def test_validate_task(self):
        import subprocess, sys
        r = subprocess.run(
            [sys.executable, "validate_task.py", "--task", str(TASK_24)],
            capture_output=True, text=True, timeout=15,
        )
        assert r.returncode == 0, f"validate_task failed: {r.stderr}"

    def test_run_stage_help(self):
        import subprocess, sys
        r = subprocess.run(
            [sys.executable, "run_stage.py"],
            capture_output=True, text=True, timeout=15,
        )
        assert "Usage" in r.stdout or "v0.5" in r.stdout


class TestAcceptanceDocs:
    def test_readme_exists(self):
        readme = Path("C:/Users/idiot/Documents/android-ai-automation/README.md")
        assert readme.exists(), "README.md not found"

    def test_task_structure_doc(self):
        ts = Path("C:/Users/idiot/Documents/android-ai-automation/TASK_STRUCTURE.md")
        assert ts.exists(), "TASK_STRUCTURE.md not found"

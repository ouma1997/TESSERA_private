import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.trace import render_episode
from plugins.curator import _parse_ddhhmmss_hours
from plugins.teacher import (
    CRITIC_SYSTEM,
    TEACHER_SYSTEM,
    _compact_catalog_view,
    _known_variables,
    _normalize_tool_body,
    run_teacher,
    validate_agenda,
)


def _sample_multimodal_catalog() -> dict:
    return {
        "version": 1,
        "privacy_guarantee": "Aggregate metadata only: no donor IDs, no individual rows, no PHI.",
        "modalities": {
            "clinical": {
                "n_donors": 222,
                "diagnosis_counts": {"T1D control": 62, "T1DM": 47, "T2DM": 55, "T2D control": 47},
                "aab_stratification_by_dx": {"T1D control": {"aab_0": 40, "aab_1": 18, "aab_2plus": 4}},
                "qc_flags": {"bmi_mismatch_gt20pct": 2, "ieq_identity_mismatch_gt20pct": 5},
                "fields": {
                    "clinical_diagnosis": {
                        "type": "categorical",
                        "n_non_null": 222,
                        "n_unique": 4,
                        "top_values": {"T1D control": 62, "T2DM": 55, "T1DM": 47, "T2D control": 47},
                    },
                    "c_peptide_ng_ml": {"type": "numeric", "n_non_null": 210, "median": 1.2, "iqr": [0.5, 2.5]},
                    "hba1c": {"type": "numeric", "n_non_null": 205, "median": 5.6, "iqr": [5.2, 6.4]},
                    "aab_positive_count": {"type": "numeric", "n_non_null": 220, "median": 0.0, "iqr": [0.0, 1.0]},
                    "age_years": {"type": "numeric", "n_non_null": 222, "median": 34.0, "iqr": [22.0, 48.0]},
                    "bmi": {"type": "numeric", "n_non_null": 220, "median": 26.0, "iqr": [22.0, 30.0]},
                    "beta_cell_count": {"type": "numeric", "n_non_null": 180, "median": 55.0, "iqr": [35.0, 72.0]},
                    "cold_ischemia_hours": {"type": "numeric", "n_non_null": 200, "median": 11.5, "iqr": [8.0, 15.0]},
                    "qc_bmi_mismatch_gt20pct": {"type": "categorical", "n_non_null": 222, "n_unique": 2},
                    "acute_lung_injury": {"type": "categorical", "n_non_null": 218, "n_unique": 180},
                },
            },
            "UPenn_Perifusion": {
                "n_donors": 195,
                "protocol": "UPenn 1-min perifusion (ng/100 islets/min); never pool raw with Vanderbilt",
                "qc_flags": {"floor_clamp_donors": 4},
                "fields": {
                    "upenn_ins_g167_auc": {"type": "numeric", "n_non_null": 190, "median": 14.2, "iqr": [8.1, 22.5]},
                    "upenn_ins_kcl_peak": {"type": "numeric", "n_non_null": 188, "median": 25.0, "iqr": [14.0, 38.0]},
                    "upenn_gcg_g167_auc": {"type": "numeric", "n_non_null": 180, "median": 3.4, "iqr": [1.8, 5.6]},
                },
            },
            "Vanderbilt_Perifusion": {
                "n_donors": 118,
                "protocol": "Vanderbilt 3-min perifusion (% content/min)",
                "qc_flags": {"duplicate_runs": 2},
                "fields": {
                    "vand_ins_g167_auc": {"type": "numeric", "n_non_null": 115, "median": 0.42, "iqr": [0.21, 0.74]},
                    "vand_ins_kcl_peak": {"type": "numeric", "n_non_null": 115, "median": 0.85, "iqr": [0.45, 1.32]},
                },
            },
            "Calcium-Imaging": {
                "n_donors": 135,
                "fields": {
                    "ca_g167_auc": {"type": "numeric", "n_non_null": 132, "median": 1.18, "iqr": [0.85, 1.54]},
                    "ca_kcl_peak": {"type": "numeric", "n_non_null": 130, "median": 1.65, "iqr": [1.20, 2.10]},
                },
            },
            "Oxygen-Consumption": {
                "n_donors": 124,
                "fields": {
                    "ocr_basal": {"type": "numeric", "n_non_null": 120, "median": 1.10, "iqr": [0.80, 1.50]},
                    "ocr_g167_delta": {"type": "numeric", "n_non_null": 118, "median": 0.48, "iqr": [0.25, 0.78]},
                },
            },
            "scRNA-seq": {
                "n_donors": 92,
                "fields": {
                    "scrna_beta_frac": {"type": "numeric", "n_non_null": 92, "median": 0.38, "iqr": [0.22, 0.51]},
                    "scrna_alpha_frac": {"type": "numeric", "n_non_null": 92, "median": 0.34, "iqr": [0.24, 0.45]},
                },
            },
            "CODEX": {
                "source": "PancDB_metadata.zip",
                "n_donors": 190,
            },
        },
        "cross_modality_overlap": {
            "clinical": {"clinical": 222, "UPenn_Perifusion": 195, "Vanderbilt_Perifusion": 118, "Calcium-Imaging": 135, "Oxygen-Consumption": 124, "scRNA-seq": 92},
            "UPenn_Perifusion": {"clinical": 195, "UPenn_Perifusion": 195, "Vanderbilt_Perifusion": 108, "Calcium-Imaging": 128, "Oxygen-Consumption": 115},
        },
        "known_qc_rules": [
            "UPenn_Perifusion and Vanderbilt_Perifusion use different protocols/units and must NOT be pooled raw."
        ],
        "curated_tables": [
            {
                "name": "clinical_clean.csv",
                "modality": "clinical",
                "n_rows": 222,
                "n_cols": 11,
                "columns": [
                    "clinical_diagnosis",
                    "c_peptide_ng_ml",
                    "hba1c",
                    "aab_positive_count",
                    "age_years",
                    "bmi",
                    "beta_cell_count",
                    "cold_ischemia_hours",
                    "qc_bmi_mismatch_gt20pct",
                    "acute_lung_injury",
                ],
            },
            {
                "name": "upenn_perifusion.csv",
                "modality": "UPenn_Perifusion",
                "n_rows": 195,
                "n_cols": 4,
                "columns": ["upenn_ins_g167_auc", "upenn_ins_kcl_peak", "upenn_gcg_g167_auc"],
            },
            {
                "name": "vanderbilt_perifusion.csv",
                "modality": "Vanderbilt_Perifusion",
                "n_rows": 118,
                "n_cols": 3,
                "columns": ["vand_ins_g167_auc", "vand_ins_kcl_peak"],
            },
            {
                "name": "calcium_imaging.csv",
                "modality": "Calcium-Imaging",
                "n_rows": 135,
                "n_cols": 3,
                "columns": ["ca_g167_auc", "ca_kcl_peak"],
            },
            {
                "name": "ocr_summary.csv",
                "modality": "Oxygen-Consumption",
                "n_rows": 124,
                "n_cols": 3,
                "columns": ["ocr_basal", "ocr_g167_delta"],
            },
            {
                "name": "scrna_donor_summary.csv",
                "modality": "scRNA-seq",
                "n_rows": 92,
                "n_cols": 3,
                "columns": ["scrna_beta_frac", "scrna_alpha_frac"],
            },
        ],
    }


def _sample_valid_agenda() -> dict:
    return {
        "topics": [
            {
                "topic_id": "ca_ocr_gsis_amplification",
                "title": "Metabolic amplification vs calcium triggering in residual human GSIS heterogeneity",
                "modality": "clinical+calcium+ocr+perifusion",
                "curated_files": [
                    "clinical_clean.csv",
                    "upenn_perifusion.csv",
                    "vanderbilt_perifusion.csv",
                    "calcium_imaging.csv",
                    "ocr_summary.csv",
                ],
                "biological_question": "Conditional on glucose-evoked calcium recruitment and beta-cell abundance, does glucose-induced OCR explain residual glucose-stimulated insulin secretion across centers?",
                "novelty_justification": "Tests downstream metabolic amplification beyond settled T1D/T2D main effects using paired multimodal physiology and independent cross-center replication.",
                "competing_hypotheses": [
                    "H1: Glucose-induced OCR predicts cross-fitted residual GSIS after controlling for ca_g167_auc and beta_cell_count, replicating in Vanderbilt.",
                    "H2: Apparent calcium-secretion decoupling reflects endocrine composition or isolation covariates with no independent OCR signal.",
                ],
                "literature_grounding": ["Doliba et al. J Clin Invest 2022"],
                "variables": [
                    "clinical_diagnosis",
                    "age_years",
                    "bmi",
                    "beta_cell_count",
                    "cold_ischemia_hours",
                    "upenn_ins_g167_auc",
                    "vand_ins_g167_auc",
                    "ca_g167_auc",
                    "ocr_g167_delta",
                ],
                "confounders": ["clinical_diagnosis", "age_years", "bmi", "beta_cell_count", "cold_ischemia_hours"],
                "falsification_criterion": "Preregister standardized beta >= 0.20 and cross-validated delta R^2 >= 0.03. Falsified if 95% CI upper bound < 0.20; underpowered/inconclusive if 95% CI spans both 0 and 0.20.",
                "worker_prompt": (
                    "Join /data/clinical_clean.csv, /data/upenn_perifusion.csv, /data/calcium_imaging.csv, and "
                    "/data/ocr_summary.csv on donor_id; replicate independently in /data/vanderbilt_perifusion.csv "
                    "without raw pooling. Fit K-fold cross-fitted residual regression of upenn_ins_g167_auc on "
                    "ocr_g167_delta adjusting for ca_g167_auc, beta_cell_count, clinical_diagnosis, age_years, bmi, "
                    "and cold_ischemia_hours; distinguish falsified vs underpowered using 95% CI against beta=0.20."
                ),
            },
            {
                "topic_id": "scrna_beta_frac_secretory_decoupling",
                "title": "Transcriptomic beta-cell fraction vs ex-vivo insulin secretion decoupling across centers",
                "modality": "clinical+scrna+perifusion",
                "curated_files": [
                    "clinical_clean.csv",
                    "scrna_donor_summary.csv",
                    "upenn_perifusion.csv",
                    "vanderbilt_perifusion.csv",
                ],
                "biological_question": "Does donor scRNA-seq beta-cell fraction predict residual UPenn and Vanderbilt GSIS beyond in-vivo C-peptide and HbA1c?",
                "novelty_justification": "Separates compositional abundance in scRNA-seq from intrinsic secretory dysfunction across two independent perifusion centers.",
                "competing_hypotheses": [
                    "H1: scrna_beta_frac captures residual secretory capacity independent of C-peptide and HbA1c across both centers.",
                    "H2: Ex-vivo secretory variation decouples from scRNA beta-cell fraction due to dissociation sampling bias and intrinsic beta-cell state.",
                ],
                "literature_grounding": ["Brissova et al. Cell Rep 2018"],
                "variables": [
                    "clinical_diagnosis",
                    "c_peptide_ng_ml",
                    "hba1c",
                    "age_years",
                    "bmi",
                    "scrna_beta_frac",
                    "scrna_alpha_frac",
                    "upenn_ins_g167_auc",
                    "vand_ins_g167_auc",
                ],
                "confounders": ["clinical_diagnosis", "age_years", "bmi", "c_peptide_ng_ml", "hba1c"],
                "falsification_criterion": "Preregister partial |r| >= 0.25 with consistent sign in UPenn and Vanderbilt. Falsified if 95% CI excludes |r| >= 0.25; underpowered/inconclusive if CI spans 0 and 0.25.",
                "worker_prompt": (
                    "Join /data/clinical_clean.csv, /data/scrna_donor_summary.csv, and /data/upenn_perifusion.csv on "
                    "donor_id, and test independent replication in /data/vanderbilt_perifusion.csv (never pool raw). "
                    "Regress upenn_ins_g167_auc on scrna_beta_frac adjusting for clinical_diagnosis, c_peptide_ng_ml, "
                    "hba1c, age_years, and bmi; report bootstrap 95% CI and classify supported vs falsified vs underpowered."
                ),
            },
        ]
    }


class CuratorTeacherTests(unittest.TestCase):
    def test_parse_ddhhmmss_hours(self) -> None:
        self.assertAlmostEqual(_parse_ddhhmmss_hours("0:12:30:00"), 12.5)
        self.assertAlmostEqual(_parse_ddhhmmss_hours("1:02:00:00"), 26.0)
        self.assertAlmostEqual(_parse_ddhhmmss_hours("10:15:00"), 10.25)

    def test_compact_catalog_view_renders_all_curated_modalities_and_tables(self) -> None:
        catalog = _sample_multimodal_catalog()
        view = _compact_catalog_view(catalog)

        # Curated CSV tables section
        for csv_name in (
            "clinical_clean.csv",
            "upenn_perifusion.csv",
            "vanderbilt_perifusion.csv",
            "calcium_imaging.csv",
            "ocr_summary.csv",
            "scrna_donor_summary.csv",
        ):
            self.assertIn(csv_name, view)

        # Every curated modality's variables & QC flags are rendered
        for token in (
            "Modality: clinical",
            "Modality: UPenn_Perifusion",
            "Modality: Vanderbilt_Perifusion",
            "Modality: Calcium-Imaging",
            "Modality: Oxygen-Consumption",
            "Modality: scRNA-seq",
            "upenn_ins_g167_auc",
            "vand_ins_g167_auc",
            "ca_g167_auc",
            "ocr_g167_delta",
            "scrna_beta_frac",
            "floor_clamp_donors",
            "Cross-Modality Paired Donor Counts",
            "QC flag columns: `qc_bmi_mismatch_gt20pct`",
            "High-cardinality/text columns: `acute_lung_injury`",
        ):
            self.assertIn(token, view)

        # Coverage-only modalities are separated clearly
        self.assertIn("Coverage-Only Modalities", view)
        self.assertIn("CODEX (n=190)", view)

    def test_known_variables_and_multimodal_validation(self) -> None:
        catalog = _sample_multimodal_catalog()
        # Add an extra field only under modalities[...]["fields"] to ensure _known_variables scans all modalities
        catalog["modalities"]["Oxygen-Consumption"]["fields"]["ocr_max_fccp"] = {
            "type": "numeric",
            "n_non_null": 110,
            "median": 2.4,
            "iqr": [1.8, 3.1],
        }
        known = _known_variables(catalog)
        for col in ("c_peptide_ng_ml", "upenn_ins_g167_auc", "vand_ins_g167_auc", "ca_g167_auc", "ocr_max_fccp", "scrna_beta_frac"):
            self.assertIn(col, known)

        good_agenda = _sample_valid_agenda()
        retrieved = "Doliba et al. J Clin Invest 2022 Brissova et al. Cell Rep 2018"

        # Valid multi-modal agenda passes
        validated = validate_agenda(json.dumps(good_agenda), catalog=catalog, search_hits_count=2, retrieved_text=retrieved)
        self.assertEqual(len(validated["topics"]), 2)

        # Reject before any search
        with self.assertRaisesRegex(ValueError, "at least one `search`"):
            validate_agenda(json.dumps(good_agenda), catalog=catalog, search_hits_count=0, retrieved_text="")

        # Reject unknown column name
        bad_var = json.loads(json.dumps(good_agenda))
        bad_var["topics"][0]["variables"].append("nonexistent_col")
        with self.assertRaisesRegex(ValueError, "unknown catalog variables"):
            validate_agenda(json.dumps(bad_var), catalog=catalog, search_hits_count=2, retrieved_text=retrieved)

        # Reject > 12 variables
        too_many_vars = json.loads(json.dumps(good_agenda))
        too_many_vars["topics"][0]["variables"] = [
            "clinical_diagnosis",
            "c_peptide_ng_ml",
            "hba1c",
            "aab_positive_count",
            "age_years",
            "bmi",
            "beta_cell_count",
            "cold_ischemia_hours",
            "upenn_ins_g167_auc",
            "vand_ins_g167_auc",
            "ca_g167_auc",
            "ocr_g167_delta",
            "scrna_beta_frac",
        ]
        with self.assertRaisesRegex(ValueError, "<= 12"):
            validate_agenda(json.dumps(too_many_vars), catalog=catalog, search_hits_count=2, retrieved_text=retrieved)

        # Reject single curated_file when multi-table catalog is available
        single_file = json.loads(json.dumps(good_agenda))
        single_file["topics"][0]["curated_files"] = ["clinical_clean.csv"]
        with self.assertRaisesRegex(ValueError, ">= 2 curated tables"):
            validate_agenda(json.dumps(single_file), catalog=catalog, search_hits_count=2, retrieved_text=retrieved)

        # Reject missing curated_file mention inside worker_prompt
        missing_in_prompt = json.loads(json.dumps(good_agenda))
        missing_in_prompt["topics"][0]["worker_prompt"] = "Join clinical_clean.csv and upenn_perifusion.csv only."
        with self.assertRaisesRegex(ValueError, "worker_prompt must explicitly name"):
            validate_agenda(json.dumps(missing_in_prompt), catalog=catalog, search_hits_count=2, retrieved_text=retrieved)

        # Reject variables coming from only 1 table despite listing 2 curated_files
        one_table_vars = json.loads(json.dumps(good_agenda))
        one_table_vars["topics"][1]["variables"] = ["clinical_diagnosis", "c_peptide_ng_ml", "hba1c", "bmi"]
        with self.assertRaisesRegex(ValueError, "variables only cover table"):
            validate_agenda(json.dumps(one_table_vars), catalog=catalog, search_hits_count=2, retrieved_text=retrieved)

    def test_teacher_with_local_critic_revise_and_trace(self) -> None:
        catalog = _sample_multimodal_catalog()
        candidate_agenda = _sample_valid_agenda()
        revised_agenda = json.loads(json.dumps(candidate_agenda))
        revised_agenda["topics"][0]["title"] = "Refined: Mitochondrial OCR amplification vs calcium triggering in residual GSIS"

        critic_reply = {
            "verdict": "revise",
            "audit_notes": [
                {"topic_id": "ca_ocr_gsis_amplification", "status": "revised", "issues": ["Tightened title and verified zero circularity."]},
                {"topic_id": "scrna_beta_frac_secretory_decoupling", "status": "pass", "issues": []},
            ],
            "topics": revised_agenda["topics"],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat_path = root / "metadata_catalog.json"
            cat_path.write_text(json.dumps(catalog), encoding="utf-8")
            client = Mock(model="qwen4-35b-a3b", enable_thinking=True)
            client.chat.side_effect = [
                SimpleNamespace(
                    content="Search islet literature first.\n```search\nhuman islets insulin perifusion\n```",
                    raw_usage={"completion_tokens": 12, "total_tokens": 100},
                    reasoning="Need domain literature before choosing topics.",
                ),
                SimpleNamespace(
                    content="Consult research methodology skill.\n```skill\ndesign-fair-comparison\n```",
                    raw_usage={"completion_tokens": 14, "total_tokens": 140},
                    reasoning="Check anti-circularity and cross-center replication rules.",
                ),
                SimpleNamespace(
                    content=json.dumps(candidate_agenda),
                    raw_usage={"completion_tokens": 220, "total_tokens": 600},
                    reasoning="Drafted two cross-modal topics grounded in retrieved papers.",
                ),
                SimpleNamespace(
                    content=json.dumps(critic_reply),
                    raw_usage={"completion_tokens": 240, "total_tokens": 800},
                    reasoning="Audited all 4 gates: no textbook cliché, no shared denominator, cross-modal verified.",
                ),
            ]
            out_dir = root / "teacher_critic_run"
            agenda = run_teacher(client, cat_path, out_dir, online_search=False, budget=6, enable_critic=True)

            # Verify initial user prompt surfaced research skills principles
            first_call_msgs = client.chat.call_args_list[0].args[0]
            self.assertIn("Key Research Methodology Principles", first_call_msgs[1]["content"])
            self.assertIn("UPenn_Perifusion", first_call_msgs[1]["content"])
            # Verify Critic receives expanded token ceiling when enable_thinking=True
            critic_call_kwargs = client.chat.call_args_list[3].kwargs
            self.assertGreaterEqual(critic_call_kwargs["max_tokens"], 16384)
            for prompt_text in (TEACHER_SYSTEM, CRITIC_SYSTEM):
                self.assertIn("/work/plot.png", prompt_text)
                self.assertIn("separate per-center frames", prompt_text)
                self.assertIn("2-3 modular scripts", prompt_text)

            # Verify Critic refined agenda and recorded metadata
            self.assertEqual(agenda["topics"][0]["title"], revised_agenda["topics"][0]["title"])
            self.assertEqual(agenda["_meta"]["turns"], 4)
            self.assertEqual(agenda["_meta"]["skill_hits"], 1)
            self.assertEqual(agenda["_meta"]["critic"]["verdict"], "revise")
            self.assertTrue(agenda["_meta"]["critic"]["applied"])

            # Verify events.jsonl logged candidate_agenda + critic finish with reasoning preserved
            events = [json.loads(line) for line in (out_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(events), 4)
            self.assertEqual(events[2]["action"], "candidate_agenda")
            self.assertEqual(events[3]["origin"], "critic")
            self.assertEqual(events[3]["action"], "finish")
            self.assertIn("Audited all 4 gates", events[3]["reasoning"])

            # Verify core.trace renders cleanly with Critic reasoning
            trace_html = render_episode(out_dir)
            html_text = trace_html.read_text(encoding="utf-8")
            self.assertIn("Audited all 4 gates", html_text)

    def test_teacher_critic_approve_and_fallback_and_disable(self) -> None:
        catalog = _sample_multimodal_catalog()
        candidate_agenda = _sample_valid_agenda()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat_path = root / "metadata_catalog.json"
            cat_path.write_text(json.dumps(catalog), encoding="utf-8")

            # 1) Critic approves without repeating topics
            client_ok = Mock(model="fixture")
            client_ok.chat.side_effect = [
                SimpleNamespace(content="Search.\n```search\nhuman islets insulin perifusion\n```", raw_usage={}, reasoning=""),
                SimpleNamespace(content="Skill.\n```skill\nform-open-questions\n```", raw_usage={}, reasoning=""),
                SimpleNamespace(content=json.dumps(candidate_agenda), raw_usage={}, reasoning=""),
                SimpleNamespace(
                    content=json.dumps({"verdict": "approve", "audit_notes": [{"topic_id": "ca_ocr_gsis_amplification", "status": "pass", "issues": []}]}),
                    raw_usage={},
                    reasoning="All four gates satisfied.",
                ),
            ]
            agenda_ok = run_teacher(client_ok, cat_path, root / "run_approve", online_search=False, budget=5, enable_critic=True)
            self.assertEqual(agenda_ok["_meta"]["critic"]["verdict"], "approve")
            self.assertEqual(len(agenda_ok["topics"]), 2)

            # 2) Critic emits invalid output -> safely falls back to validated candidate_agenda
            client_fb = Mock(model="fixture")
            client_fb.chat.side_effect = [
                SimpleNamespace(content="Search.\n```search\nhuman islets insulin perifusion\n```", raw_usage={}, reasoning=""),
                SimpleNamespace(content="Skill.\n```skill\nchallenge-interpretation\n```", raw_usage={}, reasoning=""),
                SimpleNamespace(content=json.dumps(candidate_agenda), raw_usage={}, reasoning=""),
                SimpleNamespace(content="not valid json at all", raw_usage={}, reasoning="Oops malformed reply."),
            ]
            out_fb = root / "run_fallback"
            agenda_fb = run_teacher(client_fb, cat_path, out_fb, online_search=False, budget=5, enable_critic=True)
            self.assertEqual(agenda_fb["_meta"]["critic"]["verdict"], "fallback")
            self.assertFalse(agenda_fb["_meta"]["critic"]["applied"])
            self.assertEqual(len(agenda_fb["topics"]), 2)
            fb_events = [json.loads(line) for line in (out_fb / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertTrue(fb_events[-1]["critic_fallback"])
            self.assertIn("Oops malformed reply", fb_events[-1]["reasoning"])

            # 3) enable_critic=False skips critic pass
            client_nc = Mock(model="fixture")
            client_nc.chat.side_effect = [
                SimpleNamespace(content="Search.\n```search\nhuman islets insulin perifusion\n```", raw_usage={}, reasoning=""),
                SimpleNamespace(content="Skill.\n```skill\nform-open-questions\n```", raw_usage={}, reasoning=""),
                SimpleNamespace(content=json.dumps(candidate_agenda), raw_usage={}, reasoning=""),
            ]
            agenda_nc = run_teacher(client_nc, cat_path, root / "run_no_critic", online_search=False, budget=5, enable_critic=False)
            self.assertFalse(agenda_nc["_meta"]["critic"]["enabled"])
            self.assertEqual(agenda_nc["_meta"]["turns"], 3)

    def test_teacher_unwraps_json_search_skill_and_preamble_json(self) -> None:
        self.assertEqual(
            _normalize_tool_body("search", '{"query": "human islets insulin perifusion"}'),
            "human islets insulin perifusion",
        )
        self.assertEqual(
            _normalize_tool_body("skill", '{"name": "design-fair-comparison"}'),
            "design-fair-comparison",
        )
        self.assertEqual(
            _normalize_tool_body("skill", '{"skill": "form-open-questions"}'),
            "form-open-questions",
        )
        self.assertEqual(
            _normalize_tool_body("search", '"human islets calcium imaging"'),
            "human islets calcium imaging",
        )

        catalog = _sample_multimodal_catalog()
        candidate_agenda = _sample_valid_agenda()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cat_path = root / "metadata_catalog.json"
            cat_path.write_text(json.dumps(catalog), encoding="utf-8")
            client = Mock(model="qwen4-35b-a3b")
            client.chat.side_effect = [
                SimpleNamespace(
                    content='Search islet literature.\n```search\n{"query": "human islets insulin perifusion"}\n```',
                    raw_usage={},
                    reasoning="",
                ),
                SimpleNamespace(
                    content='Consult skill.\n```skill\n{"skill": "design-fair-comparison"}\n```',
                    raw_usage={},
                    reasoning="",
                ),
                SimpleNamespace(
                    content="Here is the final research agenda:\n" + json.dumps(candidate_agenda),
                    raw_usage={},
                    reasoning="",
                ),
                SimpleNamespace(
                    content=json.dumps({"verdict": "approve", "audit_notes": []}),
                    raw_usage={},
                    reasoning="Approved all gates.",
                ),
            ]
            out_dir = root / "teacher_unwrap"
            agenda = run_teacher(client, cat_path, out_dir, online_search=False, budget=6, enable_critic=True)
            self.assertEqual(len(agenda["topics"]), 2)
            self.assertEqual(agenda["_meta"]["skill_hits"], 1)
            self.assertGreater(agenda["_meta"]["search_hits"], 0)
            self.assertEqual(agenda["_meta"]["critic"]["verdict"], "approve")
            events = [json.loads(line) for line in (out_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertFalse(any(ev.get("rejected") for ev in events))


if __name__ == "__main__":
    unittest.main()

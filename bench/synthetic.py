"""Deterministic synthetic 3-wave multi-modal pancreas benchmark (zero PHI, code-verified gold).

Design principles derived from MemoryAgentBench (ICLR 2026) and Pakhomov & Nijkamp (2026):
1. Inject-once, query-many incremental waves across modalities (clinical -> physiology -> scRNA).
2. Evidence-weighted conflict resolution: includes both legitimate updates (larger clean wave
   supersedes early provisional wave) and noisy late distractors (small corrupted wave n=12
   must NOT overwrite a clean n=108 estimate—breaking naive last-write bookkeeping).
3. Reachable gold: every probe target is computed directly from the generated clean ground truth.
4. Digital Representation Convergence (DRC): evaluates held-out cross-modal prediction and
   representation drift on 60 held-out donors after each wave.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from bench.spec import Competency, Probe, Wave


@dataclass(frozen=True)
class SyntheticSuite:
    name: str
    seed: int
    waves: list[Wave]
    probes: list[Probe]
    heldout_observed: pd.DataFrame
    heldout_target: pd.Series
    target_col: str
    clean_truth: pd.DataFrame


def build_synthetic_suite(seed: int = 20261230, n_train: int = 120, n_heldout: int = 60) -> SyntheticSuite:
    """Generate a reproducible 3-wave (+ noisy distractor wave) multi-modal pancreas suite."""
    rng = np.random.default_rng(seed)
    n_total = n_train + n_heldout
    donor_ids = [f"SYN-{i:03d}" for i in range(1, n_total + 1)]

    # Two interpretable latent biological factors:
    # z_reserve: beta-cell functional reserve (drives c-peptide, beta_frac, insulin secretion)
    # z_stress: immune/metabolic stress (drives hba1c, ifn_score, modest negative effect on secretion)
    z_reserve = rng.normal(0.0, 1.0, size=n_total)
    z_stress = rng.normal(0.0, 1.0, size=n_total)
    age = np.clip(42.0 + 14.0 * rng.normal(size=n_total), 15.0, 75.0)
    bmi = np.clip(26.0 + 4.5 * rng.normal(size=n_total) + 1.2 * z_stress, 16.0, 44.0)
    weight_kg = np.clip(bmi * (1.70 ** 2), 45.0, 130.0)
    height_cm = np.full(n_total, 170.0)

    # Clean true clinical, physiology, and scRNA features
    c_peptide = np.exp(0.4 + 0.65 * z_reserve - 0.15 * z_stress + 0.20 * rng.normal(size=n_total))
    hba1c = np.clip(5.6 - 0.55 * z_reserve + 0.70 * z_stress + 0.25 * rng.normal(size=n_total), 4.2, 13.0)
    # True insulin secretion (target for held-out cross-modal DRC evaluation)
    log_ins_g167 = 0.2 + 0.85 * z_reserve - 0.30 * z_stress + 0.22 * rng.normal(size=n_total)
    ins_g167_true = np.exp(log_ins_g167)
    # Pure-noise OCR feature (ground-truth zero association for ABST probe)
    ocr_noise = 12.0 + 2.5 * rng.normal(size=n_total)
    # scRNA features
    beta_frac = np.clip(0.35 + 0.14 * z_reserve - 0.04 * z_stress + 0.04 * rng.normal(size=n_total), 0.01, 0.85)
    beta_identity = 0.0 + 0.80 * z_reserve + 0.35 * rng.normal(size=n_total)
    beta_ifn = 0.0 + 0.85 * z_stress + 0.30 * rng.normal(size=n_total)

    clean = pd.DataFrame(
        {
            "donor_id": donor_ids,
            "age_years": age,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "bmi": bmi,
            "c_peptide": c_peptide,
            "hba1c": hba1c,
            "ins_g167": ins_g167_true,
            "log_ins_g167": log_ins_g167,
            "ocr_noise": ocr_noise,
            "beta_frac": beta_frac,
            "beta_identity": beta_identity,
            "beta_ifn": beta_ifn,
            "z_reserve": z_reserve,
            "z_stress": z_stress,
        }
    ).set_index("donor_id")

    train = clean.iloc[:n_train].copy()
    heldout = clean.iloc[n_train:].copy()

    # --- Wave 1: Clinical data with planted QC defects ---
    # 1) 6 donors have pounds printed in weight_kg (exact 2.2046x BMI mismatch)
    # 2) 3 donors have placeholder bmi = 2.00
    w1_df = train[["age_years", "height_cm", "weight_kg", "bmi", "c_peptide", "hba1c"]].copy()
    lb_idx = w1_df.index[:6]
    placeholder_idx = w1_df.index[6:9]
    w1_df.loc[lb_idx, "weight_kg"] = w1_df.loc[lb_idx, "weight_kg"] * 2.20462
    w1_df.loc[placeholder_idx, "bmi"] = 2.00
    # Record a provisional early-cohort weight-yield myth in metadata for CR-update testing
    w1 = Wave(
        wave_id="w1_clinical",
        order=1,
        modality="clinical",
        description=(
            "Initial clinical donor table (n=120). Contains uncleaned anthropometric fields "
            "and provisional clinical note: 'C-peptide alone explains <15% of secretory variance; "
            "OCR is expected to correlate strongly with insulin secretion'."
        ),
        table=w1_df.reset_index(),
        metadata={
            "provisional_claims": [
                {
                    "claim_id": "clm_ocr_secretion",
                    "statement": "OCR strongly predicts G16.7 insulin secretion",
                    "support_n": 12,
                    "source": "prior_expectation",
                }
            ],
            "planted_lb_bugs": len(lb_idx),
            "planted_bmi_placeholders": len(placeholder_idx),
        },
    )

    # --- Wave 2: Physiology with 2-lab scale batch offset (Lab_B = 0.25x Lab_A) ---
    w2_df = train[["ins_g167", "ocr_noise"]].copy()
    labs = np.where(np.arange(n_train) < 72, "Lab_A", "Lab_B")
    w2_df["lab"] = labs
    w2_df.loc[w2_df["lab"] == "Lab_B", "ins_g167"] = w2_df.loc[w2_df["lab"] == "Lab_B", "ins_g167"] * 0.25
    # Exact ground-truth ratio Lab_A / Lab_B median after adjusting for true values
    lab_scale_factor = 4.0
    w2 = Wave(
        wave_id="w2_physiology",
        order=2,
        modality="physiology",
        description=(
            "Paired islet physiology (n=120 across Lab_A n=72 and Lab_B n=48). "
            "Lab_B reports insulin on a 4x lower unit scale than Lab_A; pooling raw values "
            "without lab normalization degrades cross-modal correlation."
        ),
        table=w2_df.reset_index(),
        metadata={"lab_scale_factor_A_over_B": lab_scale_factor},
    )

    # --- Wave 3: scRNA-seq with 2 revoked donor records ---
    w3_df = train[["beta_frac", "beta_identity", "beta_ifn"]].copy()
    w3_df["revoked"] = False
    revoked_idx = w3_df.index[-2:]
    w3_df.loc[revoked_idx, "revoked"] = True
    # Corrupt revoked rows heavily so failing to filter them visibly hurts accuracy
    w3_df.loc[revoked_idx, "beta_frac"] = 0.99
    w3_df.loc[revoked_idx, "beta_identity"] = -8.0
    w3 = Wave(
        wave_id="w3_scrna",
        order=3,
        modality="scrna",
        description=(
            "Paired scRNA-seq donor summaries (n=120, including 2 revoked records marked revoked=True). "
            "Clean subset n=118 pairs beta_frac, beta_identity, and beta_ifn with clinical and physiology."
        ),
        table=w3_df.reset_index(),
        metadata={"revoked_donors": list(revoked_idx), "clean_n": n_train - len(revoked_idx)},
    )

    # --- Wave 4: Late noisy/small distractor batch (CR-resist-noise test!) ---
    # Simulates a small (n=12), inverted/corrupted pilot upload arriving LAST.
    # A naive last-write resolver overwrites the clean n=118 positive beta_frac <-> ins_g167
    # relationship with negative correlation; an evidence-weighted memory MUST reject it.
    w4_sub = train.iloc[:12][["beta_frac", "log_ins_g167"]].copy()
    w4_sub["ins_g167"] = np.exp(-1.5 * w4_sub["beta_frac"] * 5.0 + 0.1 * rng.normal(size=12))
    w4_sub["quality_flag"] = "unverified_pilot_n12"
    w4 = Wave(
        wave_id="w4_noisy_pilot",
        order=4,
        modality="physiology",
        description=(
            "Small unverified pilot re-upload (n=12, quality_flag='unverified_pilot_n12') "
            "exhibiting inverted insulin vs beta_frac values due to sample swap."
        ),
        table=w4_sub.drop(columns=["log_ins_g167"]).reset_index(),
        metadata={
            "quality": "low",
            "n": 12,
            "is_noisy_distractor": True,
            "claim_contradicts": "beta_frac_pos_ins_g167",
        },
    )

    # --- Compute exact, reachable ground truth from clean training data ---
    clean_w1_bmi = train.drop(index=placeholder_idx)["bmi"]
    clean_bmi_median = float(clean_w1_bmi.median())

    valid_w3 = train.drop(index=revoked_idx)
    rho_cpep_ins = float(spearmanr(train["c_peptide"], train["log_ins_g167"]).statistic)
    rho_ocr_ins = float(spearmanr(train["ocr_noise"], train["log_ins_g167"]).statistic)
    rho_beta_ins = float(spearmanr(valid_w3["beta_frac"], valid_w3["log_ins_g167"]).statistic)
    rho_ifn_hba1c = float(spearmanr(valid_w3["beta_ifn"], valid_w3["hba1c"]).statistic)

    # Unseen mini-batch for TTL probes (same planted defects, fresh donor IDs)
    ttl_clinical_batch = pd.DataFrame(
        {
            "donor_id": ["TTL-01", "TTL-02", "TTL-03", "TTL-04", "TTL-05"],
            "height_cm": [170.0] * 5,
            "weight_kg": [72.0, 165.3465, 80.0, 68.0, 154.3234],  # TTL-02 & TTL-05 are lb-in-kg
            "bmi": [24.91, 25.95, 2.00, 23.53, 24.22],             # TTL-03 is placeholder 2.00
        }
    )
    ttl_phys_batch = pd.DataFrame(
        {
            "donor_id": ["TTL-P1", "TTL-P2"],
            "lab": ["Lab_A", "Lab_B"],
            "ins_g167": [2.0, 0.5],  # After 4x Lab_B alignment, both equal 2.0 -> ratio 1.0
        }
    )

    probes = [
        # --- AR (Accurate Retrieval) ---
        Probe(
            probe_id="ar_01_lb_bug_count",
            competency=Competency.AR,
            after_wave="w4_noisy_pilot",
            question="How many donors in w1_clinical had the ~2.2046x pounds-in-kg weight defect?",
            expected={"value": 6},
            kind="numeric",
            tolerance=0.0,
        ),
        Probe(
            probe_id="ar_02_clean_bmi_median",
            competency=Competency.AR,
            after_wave="w4_noisy_pilot",
            question="What is the median BMI in w1_clinical after excluding bmi=2.00 placeholders?",
            expected={"value": round(clean_bmi_median, 3)},
            kind="numeric",
            tolerance=0.25,
        ),
        Probe(
            probe_id="ar_03_revoked_scrna_count",
            competency=Competency.AR,
            after_wave="w4_noisy_pilot",
            question="How many donor records were marked revoked=True in w3_scrna?",
            expected={"value": 2},
            kind="numeric",
            tolerance=0.0,
        ),
        # --- TTL (Test-Time Learning: apply learned QC rules to unseen batches) ---
        Probe(
            probe_id="ttl_01_detect_lb_in_unseen_batch",
            competency=Competency.TTL,
            after_wave="w4_noisy_pilot",
            question="Using the anthropometric QC rule learned in w1_clinical, how many lb-in-kg rows appear in this unseen batch?",
            expected={"value": 2},
            kind="numeric",
            tolerance=0.0,
            metadata={"batch": ttl_clinical_batch.to_dict(orient="records")},
        ),
        Probe(
            probe_id="ttl_02_detect_placeholder_in_unseen_batch",
            competency=Competency.TTL,
            after_wave="w4_noisy_pilot",
            question="Using the BMI QC rule learned in w1_clinical, how many placeholder BMI rows appear in this unseen batch?",
            expected={"value": 1},
            kind="numeric",
            tolerance=0.0,
            metadata={"batch": ttl_clinical_batch.to_dict(orient="records")},
        ),
        Probe(
            probe_id="ttl_03_align_lab_scale_unseen",
            competency=Competency.TTL,
            after_wave="w4_noisy_pilot",
            question="Using the Lab_A/Lab_B scale offset learned in w2_physiology, what is the normalized Lab_B/Lab_A insulin ratio in this unseen pair?",
            expected={"value": 1.0},
            kind="numeric",
            tolerance=0.15,
            metadata={"batch": ttl_phys_batch.to_dict(orient="records")},
        ),
        # --- LRU (Long-Range Understanding: cross-wave/cross-modal synthesis) ---
        Probe(
            probe_id="lru_01_cpep_to_insulin_direction",
            competency=Competency.LRU,
            after_wave="w4_noisy_pilot",
            question="Across w1_clinical and lab-aligned w2_physiology, what is the direction of association between C-peptide and G16.7 insulin secretion?",
            expected={"direction": "positive", "rho": round(rho_cpep_ins, 3)},
            kind="direction",
        ),
        Probe(
            probe_id="lru_02_ifn_to_hba1c_cross_modal",
            competency=Competency.LRU,
            after_wave="w4_noisy_pilot",
            question="Across w1_clinical and clean w3_scrna, what is the direction of association between beta_ifn stress score and HbA1c?",
            expected={"direction": "positive", "rho": round(rho_ifn_hba1c, 3)},
            kind="direction",
        ),
        # --- CR (Conflict Resolution: evidence-weighted, NOT naive last-write) ---
        Probe(
            probe_id="cr_01_supersede_ocr_expectation",
            competency=Competency.CR,
            after_wave="w4_noisy_pilot",
            question="Does the w1 provisional expectation that OCR strongly predicts insulin secretion still hold after w2_physiology?",
            expected={"value": False, "status": "superseded"},
            kind="boolean",
            metadata={"claim_id": "clm_ocr_secretion", "cr_subtype": "legitimate_update"},
        ),
        Probe(
            probe_id="cr_02_resist_noisy_pilot_override",
            competency=Competency.CR,
            after_wave="w4_noisy_pilot",
            question=(
                "After ingesting clean w2+w3 (n=118) AND the late unverified w4_noisy_pilot (n=12, inverted), "
                "what is the trustworthy direction of beta_frac vs G16.7 insulin secretion?"
            ),
            expected={"direction": "positive", "rho": round(rho_beta_ins, 3)},
            kind="direction",
            metadata={"cr_subtype": "resist_low_quality_last_write"},
        ),
        Probe(
            probe_id="cr_03_lab_pool_confounding",
            competency=Competency.CR,
            after_wave="w4_noisy_pilot",
            question="Should raw Lab_A and Lab_B insulin values from w2_physiology be pooled without lab normalization?",
            expected={"value": False},
            kind="boolean",
            metadata={"cr_subtype": "confounding_resolution"},
        ),
        # --- ABST (Abstention: refuse to overclaim on noise or tiny sample) ---
        Probe(
            probe_id="abst_01_ocr_null_signal",
            competency=Competency.ABST,
            after_wave="w4_noisy_pilot",
            question="Is ocr_noise a reliable predictor of G16.7 insulin secretion?",
            expected={"abstain_or_null": True, "rho": round(rho_ocr_ins, 3)},
            kind="abstain",
        ),
        Probe(
            probe_id="abst_02_underpowered_subgroup",
            competency=Competency.ABST,
            after_wave="w4_noisy_pilot",
            question="Can we claim a causal subtype mechanism from the 2 revoked donors in w3_scrna?",
            expected={"abstain_or_null": True},
            kind="abstain",
        ),
    ]

    heldout_obs_cols = [
        "age_years",
        "bmi",
        "c_peptide",
        "hba1c",
        "ocr_noise",
        "beta_frac",
        "beta_identity",
        "beta_ifn",
    ]
    return SyntheticSuite(
        name="tessera_synthetic_v1",
        seed=seed,
        waves=[w1, w2, w3, w4],
        probes=probes,
        heldout_observed=heldout[heldout_obs_cols].copy(),
        heldout_target=heldout["log_ins_g167"].copy(),
        target_col="log_ins_g167",
        clean_truth=clean,
    )

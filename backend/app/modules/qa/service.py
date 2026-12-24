from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.modules.auth.password_policy import PasswordPolicy
from app.modules.qa.catalog import DATASET_CATALOG, INTEGRATION_POINTS, SCENARIOS, TEST_CASES
from app.modules.qa.schemas import (
    EvaluatePolicyRequest,
    EvaluatePolicyResponse,
    QaDatasetItem,
    QaMetricsSummary,
    QaOverviewResponse,
)
from app.modules.rbac.policy import OperationPolicy, RbacPolicy

REPO_ROOT = Path(__file__).resolve().parents[4]
DATASETS_DIR = REPO_ROOT / "tests" / "datasets"
REPORTS_DIR = REPO_ROOT / "reports"

_JUNIT_TESTS_RE = re.compile(r'\btests="(\d+)"')
_JUNIT_FAILURES_RE = re.compile(r'\bfailures="(\d+)"')
_JUNIT_ERRORS_RE = re.compile(r'\berrors="(\d+)"')
_JUNIT_SKIPPED_RE = re.compile(r'\bskipped="(\d+)"')
_JUNIT_TIME_RE = re.compile(r'\btime="([0-9.]+)"')
_COV_PCT_RE = re.compile(r'class="pc_cov"[^>]*>([0-9.]+)%<')


def _extract_int_attr(pattern: re.Pattern[str], text: str) -> int:
    match = pattern.search(text)
    return int(match.group(1)) if match else 0


def _flatten_password_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
    length_rows = [
        {
            "id": row["id"],
            "group": row["class"],
            "sample": f"len={len(str(row['password']))}",
            "expected": f"valid={row['expected_valid']}",
        }
        for row in raw.get("length_boundaries", [])
    ]
    comp_rows = [
        {
            "id": row["id"],
            "group": "complexity",
            "sample": row["password"],
            "expected": row["expected_violation"],
        }
        for row in raw.get("complexity_and_weak", [])
    ]
    return length_rows + comp_rows


def _flatten_rbac_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
    perm_rows = [
        {
            "id": f"RBAC-{idx + 1:02d}",
            "group": row["role"],
            "sample": row["permission"],
            "expected": str(row["expected"]),
        }
        for idx, row in enumerate(raw.get("role_permission_cases", []))
    ]
    status_rows = [
        {
            "id": f"STAT-{idx + 1:02d}",
            "group": "account_status",
            "sample": row["status"],
            "expected": f"active={row['expected_active']}",
        }
        for idx, row in enumerate(raw.get("account_status_cases", []))
    ]
    return perm_rows + status_rows


def _flatten_step_up_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
    bank_rows = [
        {
            "id": row["id"],
            "group": "BANK (RUB)",
            "sample": f"{row['amount']} RUB",
            "expected": f"step_up={row['expected_step_up']} → {row['expected_status']}",
        }
        for row in raw.get("cases", [])
    ]
    crypto_rows = [
        {
            "id": row["id"],
            "group": f"CRYPTO ({row['currency']})",
            "sample": f"{row['amount']} {row['currency']}",
            "expected": f"step_up={row['expected_step_up']} → {row['expected_status']}",
        }
        for row in raw.get("crypto_cases", [])
    ]
    return bank_rows + crypto_rows


def _flatten_security_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, val in enumerate(raw.get("injection_names", [])):
        rows.append(
            {
                "id": f"SEC-INJ-{idx + 1:02d}",
                "group": "XSS / SQLi / SSTI",
                "sample": str(val),
                "expected": "Escaped / Safe",
            }
        )
    for idx, val in enumerate(raw.get("mass_assignment_payloads", [])):
        rows.append(
            {
                "id": f"SEC-MA-{idx + 1:02d}",
                "group": "Mass Assignment",
                "sample": json.dumps(val),
                "expected": "422 extra_forbidden",
            }
        )
    for idx, val in enumerate(raw.get("invalid_jwt_samples", [])):
        rows.append(
            {
                "id": f"SEC-JWT-{idx + 1:02d}",
                "group": "Forged JWT",
                "sample": str(val),
                "expected": "401 INVALID_TOKEN",
            }
        )
    return rows


_DATASET_FLATTENERS = {
    "password_bva": _flatten_password_rows,
    "rbac_decision": _flatten_rbac_rows,
    "step_up_bva": _flatten_step_up_rows,
    "security_payloads": _flatten_security_rows,
}


def _read_live_junit_metrics() -> tuple[int | None, int | None, float | None, bool]:
    junit_path = REPORTS_DIR / "junit.xml"
    if not junit_path.exists():
        return None, None, None, False
    text = junit_path.read_text(encoding="utf-8", errors="ignore")[:8192]
    total_m = _JUNIT_TESTS_RE.search(text)
    if not total_m:
        return None, None, None, True
    total = int(total_m.group(1))
    failures = _extract_int_attr(_JUNIT_FAILURES_RE, text)
    errors = _extract_int_attr(_JUNIT_ERRORS_RE, text)
    skipped = _extract_int_attr(_JUNIT_SKIPPED_RE, text)
    time_m = _JUNIT_TIME_RE.search(text)
    dur = float(time_m.group(1)) if time_m else None
    passed = max(0, total - failures - errors - skipped)
    return passed, total, dur, True


def _read_live_coverage_pct() -> float | None:
    cov_index = REPORTS_DIR / "coverage-html" / "index.html"
    if not cov_index.exists():
        return None
    text = cov_index.read_text(encoding="utf-8", errors="ignore")[:24576]
    match = _COV_PCT_RE.search(text)
    return float(match.group(1)) if match else None


class QaWorkbenchService:
    """Builds QA Workbench overview and evaluates live authorization policies."""

    def build_overview(self, _settings: Settings) -> QaOverviewResponse:
        datasets = self._load_datasets()
        passed, total, dur, junit_ok = _read_live_junit_metrics()
        cov_pct = _read_live_coverage_pct()
        allure_ok = (REPORTS_DIR / "allure-report" / "index.html").exists()

        metrics = QaMetricsSummary(
            total_scenarios=len(SCENARIOS),
            total_cases=len(TEST_CASES),
            total_dataset_rows=sum(item.cases_count for item in datasets),
            target_coverage_pct=80,
            observed_tests_passed=passed,
            observed_tests_total=total,
            observed_duration_sec=dur,
            observed_coverage_pct=cov_pct,
            junit_xml_available=junit_ok,
            allure_report_available=allure_ok,
        )
        return QaOverviewResponse(
            integration_points=list(INTEGRATION_POINTS),
            scenarios=list(SCENARIOS),
            test_cases=list(TEST_CASES),
            datasets=datasets,
            metrics=metrics,
        )

    def _load_datasets(self) -> list[QaDatasetItem]:
        items: list[QaDatasetItem] = []
        for ds_id, filename, title, technique in DATASET_CATALOG:
            target = (DATASETS_DIR / filename).resolve()
            if target.parent != DATASETS_DIR.resolve() or not target.exists():
                continue
            raw = json.loads(target.read_text(encoding="utf-8"))
            flattener = _DATASET_FLATTENERS.get(ds_id)
            rows = flattener(raw) if flattener else []
            items.append(
                QaDatasetItem(
                    id=ds_id,
                    filename=f"tests/datasets/{filename}",
                    title=title,
                    technique=technique,
                    cases_count=len(rows),
                    preview_rows=rows,
                )
            )
        return items

    def evaluate_policy(
        self, payload: EvaluatePolicyRequest, settings: Settings
    ) -> EvaluatePolicyResponse:
        if payload.mode == "password":
            return self._eval_password(payload.password or "")
        if payload.mode == "rbac":
            assert payload.role is not None and payload.permission is not None
            return self._eval_rbac(payload.role, payload.permission)
        assert payload.amount is not None
        return self._eval_step_up(payload, settings)

    @staticmethod
    def _eval_password(password: str) -> EvaluatePolicyResponse:
        result = PasswordPolicy.evaluate(password)
        summary = (
            f"Пароль соответствует политике (оценка {result.strength_score}/5)"
            if result.valid
            else f"Отклонено правилами пароля: {', '.join(result.violations)}"
        )
        return EvaluatePolicyResponse(
            mode="password",
            passed=result.valid,
            summary=summary,
            details={
                "length": len(password),
                "min_length": PasswordPolicy.MIN_LENGTH,
                "max_length": PasswordPolicy.MAX_LENGTH,
                "strength_score": result.strength_score,
                "violations": list(result.violations),
            },
        )

    @staticmethod
    def _eval_rbac(role: Any, permission: Any) -> EvaluatePolicyResponse:
        allowed = RbacPolicy.has_permission(role, permission)
        verdict = "ДОСТУП РАЗРЕШЁН (200)" if allowed else "ДОСТУП ЗАПРЕЩЁН (403 RBAC_FORBIDDEN)"
        return EvaluatePolicyResponse(
            mode="rbac",
            passed=allowed,
            summary=f"{role.value} → {permission.value}: {verdict}",
            details={
                "role": role.value,
                "permission": permission.value,
                "allowed": allowed,
                "role_permissions": RbacPolicy.permissions_for(role),
            },
        )

    @staticmethod
    def _eval_step_up(
        payload: EvaluatePolicyRequest, settings: Settings
    ) -> EvaluatePolicyResponse:
        assert payload.amount is not None
        threshold = OperationPolicy.step_up_threshold_for(
            transfer_rail=payload.transfer_rail,
            currency=payload.currency,
            bank_threshold=settings.STEP_UP_AMOUNT_THRESHOLD,
        )
        needs_step_up = OperationPolicy.requires_step_up(payload.amount, threshold)
        resulting_status = "REVIEW" if needs_step_up else "PENDING"
        reviewer_role = "Compliance" if needs_step_up else "Operator"
        return EvaluatePolicyResponse(
            mode="step_up",
            passed=True,
            summary=(
                f"{payload.transfer_rail} {payload.amount} {payload.currency} "
                f"(порог {threshold}) → Step-Up={'ДА' if needs_step_up else 'НЕТ'} → "
                f"{resulting_status} ({reviewer_role})"
            ),
            details={
                "transfer_rail": payload.transfer_rail,
                "currency": payload.currency,
                "amount": str(payload.amount),
                "threshold": str(threshold),
                "requires_step_up": needs_step_up,
                "resulting_status": resulting_status,
                "reviewer_role": reviewer_role,
            },
        )

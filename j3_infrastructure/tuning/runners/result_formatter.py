# -*- coding: utf-8 -*-
"""결과 포매팅 및 출력."""

from __future__ import annotations

from typing import Any, Dict


def print_header(tuning_method: str, n_trials: int, study_name: str) -> None:
    """튜닝 시작 헤더 출력."""
    print("\n" + "=" * 80)
    print("🎯 하이퍼파라미터 튜닝 시작")
    print("=" * 80)
    print(f"⚙️ 방식: {tuning_method}")
    print(f"📌 시도 횟수: {n_trials}회")
    print(f"📌 Study 이름: {study_name}")
    print("=" * 80 + "\n")


def print_best_params(
    best_value: float,
    best_params: Dict[str, Any],
    score_label: str = "최고 수익률",
) -> None:
    """최고 파라미터 출력."""
    print("\n" + "=" * 80)
    print("🎉 튜닝 성공!")
    print("=" * 80)
    print(f"🏆 {score_label}: {best_value:.2f}%")
    print("\n💡 아래 파라미터를 전략별 설정에 적용하세요:")
    print("\nparams = {")
    for key, value in best_params.items():
        if isinstance(value, float):
            print(f"    '{key}': {value:.2f},")
        else:
            print(f"    '{key}': {value},")
    print("}")
    print("=" * 80)


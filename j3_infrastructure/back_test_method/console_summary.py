"""백테스트 결과 콘솔 출력 공용 헬퍼.

examples 스크립트(j3 step04, j4 등)에서 결과 요약을 표준화된 형식으로 출력하기 위한 함수들.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional


def print_run_header(start_time, end_time, accounts: Dict[str, Any], mode_label: str = "Sequential") -> None:
    """백테스트 실행 시작 헤더 출력."""
    print("=" * 80)
    print("🚀 백테스트 시작")
    print(f"📅 기간: {start_time} ~ {end_time}")
    print(f"📊 모드: {mode_label}")
    for name, acc in accounts.items():
        buy_watch = acc.get('buy_watch_tickers', [])
        sell_watch = acc.get('sell_watch_tickers') or buy_watch
        ccy = acc.get('payment_currency', 'KRW')
        print(
            f"  💰 [{name}] {acc['market']}  "
            f"매수감시 {buy_watch}  매도감시 {sell_watch}  "
            f"예산 {acc['budget']:,} {ccy}"
        )
    print("=" * 80 + "\n")


def print_account_summary(result: Dict[str, Any]) -> None:
    """계좌별 요약 + 전체 통계."""
    print("\n" + "=" * 80)
    for name, r in result.get('per_account', {}).items():
        ccy = r.get('payment_currency', 'KRW')
        print(
            f"  [{name}] {r['initial']:,.2f} {ccy} → {r['final']:,.2f} {ccy}  "
            f"({r['return']:+.2f}%)  "
            f"거래 {r['trades']}건  승률 {r['win_rate']:.1f}%  "
            f"수수료 {r['total_fees']:,.2f} {ccy}"
        )
    print("-" * 80)
    print(f"  🧠 사용된 최소 데이터 길이(window_size): {result.get('window_size', 0)}")
    print(f"  💼 전체 미청산 포지션: {result.get('open_positions', 0)}건")
    print(
        f"  📊 전체 거래 {len(result.get('trades', []))}건  |  "
        f"승률 {result.get('win_rate', 0):.1f}%  |  "
        f"평균 수익 {result.get('avg_profit', 0):.2f}%"
    )
    fees_by_currency = {}
    for account in result.get('per_account', {}).values():
        currency = str(account.get('payment_currency', 'KRW'))
        fees_by_currency[currency] = fees_by_currency.get(currency, 0.0) + float(
            account.get('total_fees', 0.0)
        )
    for currency, fees in sorted(fees_by_currency.items()):
        print(f"  💸 총 수수료 ({currency}): {fees:,.2f}")


def print_market_comparison(market_cmp: Dict[str, Any]) -> None:
    """시장 대비 수익률 비교."""
    if not market_cmp:
        return
    print("\n" + "=" * 80)
    print("📈 시장 대비 수익률 비교 (계좌별)")
    print("-" * 80)
    for acc_name, cmp_row in market_cmp.get('per_account', {}).items():
        print(
            f"  [{acc_name}] {cmp_row['market']} | "
            f"전략 {cmp_row['strategy_return']:+.2f}% vs "
            f"시장 {cmp_row['market_return']:+.2f}% | "
            f"초과수익(alpha) {cmp_row['alpha']:+.2f}%"
        )
        if cmp_row.get('missing_tickers'):
            print(f"      (참고) 데이터 누락 티커: {cmp_row['missing_tickers']}")

    print("-" * 80)
    print("📊 시장별 요약")
    for market, m in market_cmp.get('per_market', {}).items():
        print(
            f"  [{market}] 전략평균 {m['strategy_return']:+.2f}% | "
            f"시장평균 {m['market_return']:+.2f}% | "
            f"평균 alpha {m['alpha']:+.2f}% | 계좌 {m['account_count']}개"
        )


def print_wfo_sections(result: Dict[str, Any]) -> None:
    """WFO 섹션별 결과 출력 (result에 'sections'가 있는 경우만)."""
    sections = result.get('sections')
    if not sections:
        return
    print("-" * 80)
    print("📋 WFO 섹션별 결과")
    for sec in sections:
        sec_idx = sec.get('section_idx', '?')
        train_start = _date_str(sec.get('train_start'))
        test_start = _date_str(sec.get('test_start'))
        best_score = sec.get('best_score', 0)
        sec_result = sec.get('test_result', {})
        sec_ret = sec_result.get('total_return', 0)
        print(
            f"  [{sec_idx}] Train({train_start}) → Test({test_start}) | "
            f"튜닝점수 {best_score:.2f}% | 거래 수익 {sec_ret:+.2f}%"
        )


def print_artifact_paths(saved_paths: Dict[str, Any], manifest_path: Optional[Path] = None) -> None:
    """결과 파일 경로 출력 + manifest의 MDD 표시 (있으면)."""
    # MDD: manifest에서 읽기
    if manifest_path and manifest_path.exists():
        try:
            data = json.loads(manifest_path.read_text(encoding='utf-8'))
            mdd = data.get('metrics', {}).get('max_drawdown')
            if mdd is not None and not data.get('metrics', {}).get('mixed_currency', False):
                print(f"  📉 최대 낙폭(MDD): {mdd:+.2f}%")
        except Exception:
            pass

    print(f"  🗂️ 결과 폴더: {saved_paths.get('output_dir')}")
    print(f"  🌐 HTML 리포트: {saved_paths.get('report_html')}")
    print(f"  📌 최신 실행 매니페스트: {saved_paths.get('latest_manifest')}")
    print("=" * 80)


def _date_str(d) -> str:
    """datetime → YYYY-MM-DD."""
    try:
        return d.strftime('%Y-%m-%d')
    except Exception:
        return str(d)
"""console summary placeholder"""

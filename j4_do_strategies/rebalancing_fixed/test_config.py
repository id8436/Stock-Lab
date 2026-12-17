"""계좌별 설정과 시작 예산을 확인하는 간단한 smoke test."""
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from j4_do_strategies.rebalancing_fixed import step01_config as config


def main() -> None:
    for name, account in config.accounts.items():
        budget = account["budget"]
        currency = account["payment_currency"]
        rebalance = account["rebalance"]
        weights = rebalance["target_weights"]
        assert budget > 0, f"{name}: budget must be positive"
        assert abs(sum(float(weight) for weight in weights.values()) - 1.0) <= 1e-8, (
            f"{name}: target weights must sum to 1"
        )
        assert rebalance["trigger"]["mode"] == "time", f"{name}: weekly cadence must be time-based"
        assert rebalance["trigger"]["schedule"] == {"unit": "week", "interval": 1}, (
            f"{name}: schedule must be one Monday-anchored calendar week"
        )
        print(f"{name}: {budget:,.2f} {currency} | {len(weights)} tickers | OK")


def test_account_configuration():
    main()


if __name__ == "__main__":
    main()

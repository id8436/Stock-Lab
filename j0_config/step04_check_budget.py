# Add sys.path adjustment for imports
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Step 04: 현재 계좌 상태(잔고) 확인
# 이 스크립트는 j0_config.step02_fill_account_info 에 정의된
# 계좌 설정과 broker_match 함수를 사용해 실제 브로커 인스턴스를 생성하고
# 각 계좌의 잔고를 조회해 콘솔에 출력합니다.
# 결과는 personal_data에.

from j0_config.step02_fill_account_info import accounts as account_defs
# Import BithumbBroker for type check
from j1_data_pipeline.phase01_trading_engine.bithumb.api2_1_0.client import BithumbBroker
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from datetime import datetime
import pandas as pd

# Prepare data for dashboard
def collect_dashboard_data():
    dashboard = []
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for acc_name, acc in account_defs.items():
        broker_cls = acc.get("broker")
        if broker_cls is None:
            continue
        try:
            broker = broker_cls(account_id=acc_name, is_paper=False) if broker_cls is not BithumbBroker else broker_cls(account_id=acc_name)
            balance_df = broker.get_balance()
        except Exception as e:
            meta = {
                "계좌 번호": acc.get("account_number"),
                "브로커 타입": acc.get("broker_type"),
                "시장": acc.get("market"),
                "상태": f"잔고 조회 실패: {e}",
            }
            dashboard.append({
                "name": acc_name,
                "market": acc.get("market"),
                "meta": meta,
                "table": pd.DataFrame([{"상태": str(e)}]).to_html(
                    index=False, justify="center", classes="table table-striped table-hover"
                ),
                "chart_labels": [],
                "chart_values": [],
            })
            continue
        if balance_df is None or balance_df.empty:
            balance_error = getattr(broker, "last_balance_error", None)
            status = f"잔고 조회 실패: {balance_error}" if balance_error else "보유 종목 및 예수금 데이터 없음"
            meta = {
                "계좌 번호": acc.get("account_number"),
                "브로커 타입": acc.get("broker_type"),
                "시장": acc.get("market"),
                "상태": status,
            }
            dashboard.append({
                "name": acc_name,
                "market": acc.get("market"),
                "meta": meta,
                "table": pd.DataFrame([{"상태": status}]).to_html(
                    index=False, justify="center", classes="table table-striped table-hover"
                ),
                "chart_labels": [],
                "chart_values": [],
            })
            continue

        # Determine which column to use for value
        val_col = "평가금액" if "평가금액" in balance_df.columns else "평가금액(KRW)" if "평가금액(KRW)" in balance_df.columns else None
        total_value = 0
        total_profit_str = "-"
        cash_ratio = None

        if val_col:
            # 1. Sort by value descending
            balance_df = balance_df.sort_values(by=val_col, ascending=False)

            # 2. Calculate weight and format
            total_value = balance_df[val_col].sum()
            balance_df["비중(%)"] = balance_df[val_col].apply(lambda v: f"{v/total_value*100:.2f}%")

            # Cash share is only computable when the broker returns currency labels.
            if "통화" in balance_df.columns:
                cash_amount = balance_df[balance_df["통화"].isin(["KRW", "USD"])][val_col].sum()
                cash_ratio = cash_amount / total_value if total_value else 0

            # --- Profit/Loss calculation (MUST be done before formatting columns to strings) ---
            profit_col = next((c for c in ["평가손익", "profit_loss", "pnl"] if c in balance_df.columns), None)
            total_profit_str = "-"
            if profit_col:
                total_profit = balance_df[profit_col].sum()
                total_profit_str = f"{total_profit:,.0f}"

            # 3. Format numeric columns with commas for display
            for col in balance_df.columns:
                if col not in ["비중(%)", "종목명", "심볼", "asset", "symbol", "ticker", "통화", "평가금액", "평가금_금액(KRW)", "평가금액(KRW)"]:
                    if balance_df[col].dtype in ['float64', 'int64']:
                        balance_df[col] = balance_df[col].apply(lambda x: f"{x:,.0f}")

            # Ensure the value column itself is formatted
            balance_df[val_col] = balance_df[val_col].apply(lambda x: f"{x:,.0f}")

        meta = {
            "계좌 번호": acc.get("account_number"),
            "브로커 타입": acc.get("broker_type"),
            "시장": acc.get("market"),
            "결제 통화": acc.get("payment_currency"),
            "수수료(commission_rate)": acc.get("fees", {}).get("commission_rate"),
            "수수료(flat_fee)": acc.get("fees", {}).get("flat_fee"),
            "수수료(minimum_fee)": acc.get("fees", {}).get("minimum_fee"),
            "수수료(minimum_order)": acc.get("funds", {}).get("minimum_order"),
        }

        if val_col:
            meta["총 평가금액"] = f"{total_value:,.0f}"
            meta["총 평가손익"] = total_profit_str
            meta["보유 종목 수"] = (
                int((balance_df["자산구분"] != "예수금").sum())
                if "자산구분" in balance_df.columns else len(balance_df)
            )


            # Add cash ratio to meta
            meta["예수금 비중"] = f"{cash_ratio*100:.2f}%" if cash_ratio is not None else "확인 불가"

            # Prepare Chart Data
            chart_data = balance_df.copy()
            symbol_col = None
            for col in ["종목명", "심볼", "asset", "symbol", "ticker", "통화"]:
                if col in balance_df.columns:
                    symbol_col = col
                    break

            if symbol_col:
                chart_labels = chart_data[symbol_col].tolist()
                chart_values = chart_data[val_col].apply(lambda x: float(x.replace(',', ''))).tolist()
            else:
                chart_labels = [f"Asset {i}" for i in range(len(chart_data))]
                chart_values = chart_data[val_col].apply(lambda x: float(x.replace(',', ''))).tolist()

            # Store chart data in the account dict, NOT in meta
            acc["chart_labels"] = chart_labels
            acc["chart_values"] = chart_values
        else:
            meta["총 평가금액"] = "-"
            meta["보유 종목 수"] = len(balance_df)
            acc["chart_labels"] = []
            acc["chart_values"] = []

        dashboard.append({
            "name": acc_name,
            "market": acc.get("market"),
            "meta": meta,
            "table": balance_df.to_html(index=False, justify="center", classes="table table-striped table-hover"),
            "chart_labels": acc.get("chart_labels", []),
            "chart_values": acc.get("chart_values", []),
        })

    return {"accounts": dashboard, "timestamp": timestamp}

def main():
    dashboard_data = collect_dashboard_data()
    out_dir = Path("personal_data")
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / "account_dashboard.html"
    env = Environment(loader=FileSystemLoader("infrastructure/templates"))
    tmpl = env.get_template("balance_dashboard.html")
    html = tmpl.render(dashboard=dashboard_data)
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"  Dashboard saved to {out_file}")

if __name__ == "__main__":
    main()

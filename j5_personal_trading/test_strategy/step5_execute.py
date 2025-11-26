import argparse
import os
import pandas as pd
from typing import Optional

from j1_data_pipeline.step01_get_origin_data.base_data_machine import InfoMachine
from j1_data_pipeline.step00_trading_engine.bithumb.machine import Machine


def execute_from_signals(signals_file: str, dry_run: bool = True, payment_currency: str = 'KRW'):
    if not os.path.exists(signals_file):
        raise FileNotFoundError(f"시그널 파일이 없습니다: {signals_file}")

    df = pd.read_csv(signals_file)
    if df.empty:
        print("[INFO] 시그널이 비어있습니다.")
        return

    info_machine = InfoMachine(asset_type='crypto')
    trading_machine = Machine()

    act_df = df[df['determined'] == True] if 'determined' in df.columns else df
    if act_df.empty:
        print("[INFO] 매수 대상 없음.")
        return

    for _, row in act_df.iterrows():
        ticker = row.get('ticker') or row.get('key')
        how_many = row.get('how_many')
        target_price = row.get('target_price')
        if not ticker or pd.isna(how_many) or pd.isna(target_price):
            continue
        try:
            # 현재가 확인
            price_df = info_machine.get_price_df(interval='1m', code=str(ticker), payment_currency=payment_currency)
            current_price = float(price_df.iloc[-1]['close'])

            buy_price, unit = trading_machine.set_unit(num_coin=float(how_many), current=current_price)
            sell_price, unit_for_sell = trading_machine.set_unit(num_coin=float(how_many), current=float(target_price))

            if dry_run:
                print(f"[DRY-RUN] BUY {ticker}: unit={unit} @ {buy_price}; then LIMIT SELL @ {sell_price}")
            else:
                order_info = trading_machine.market_buy(currency=str(ticker), unit=unit, payment_currency=payment_currency)
                print(f"[LIVE] market_buy result: {order_info}")
                sell_info = trading_machine.limits_sell(currency=str(ticker), unit=unit_for_sell, price=sell_price, payment_currency=payment_currency)
                print(f"[LIVE] limits_sell result: {sell_info}")
        except Exception as e:
            print(f"[ERROR] 실행 실패: {ticker}: {e}")


def main():
    parser = argparse.ArgumentParser(description='Step5: 시그널에 따라 주문 실행(또는 드라이런)')
    parser.add_argument('--signals-file', type=str, default=os.path.join(os.path.dirname(__file__), 'outputs', 'signals', 'signals.csv'))
    parser.add_argument('--dry-run', action='store_true', help='실제 주문하지 않고 출력만')
    parser.add_argument('--payment-currency', type=str, default='KRW')
    args = parser.parse_args()

    execute_from_signals(args.signals_file, dry_run=args.dry_run, payment_currency=args.payment_currency)


if __name__ == '__main__':
    main()

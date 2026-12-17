"""
성과 보고서 생성

백테스트 결과를 종합하여 상세한 HTML 보고서를 생성합니다.
"""
import sys
import os
from datetime import datetime

# 프로젝트 루트를 경로에 추가
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


class PerformanceReport:
    """성과 보고서 생성기"""

    def __init__(self, result_csv_path):
        """
        Args:
            result_csv_path: 백테스트 결과 CSV 파일 경로
        """
        self.result_path = result_csv_path
        self.df = pd.read_csv(result_csv_path)
        self.report_dir = os.path.join(
            os.path.dirname(result_csv_path),
            "reports"
        )
        os.makedirs(self.report_dir, exist_ok=True)

    def generate(self):
        """보고서 생성"""
        print(f"\n{'='*80}")
        print(f"📄 성과 보고서 생성 중...")
        print(f"{'='*80}")

        # HTML 보고서 생성
        html_content = self._create_html_report()

        # 저장
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"performance_report_{timestamp}.html"
        filepath = os.path.join(self.report_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"✅ 보고서 생성 완료: {filepath}")

        # 자동으로 브라우저에서 열기
        import webbrowser
        webbrowser.open(f'file://{os.path.abspath(filepath)}')

    def _create_html_report(self):
        """HTML 보고서 생성"""
        # 기본 통계
        stats = self._calculate_statistics()

        # 차트 생성
        fig = self._create_charts()
        chart_html = fig.to_html(include_plotlyjs='cdn')

        # HTML 템플릿
        html = f"""
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>백테스트 성과 보고서</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            margin: 0;
            font-size: 2.5em;
        }}
        .header p {{
            margin: 10px 0 0 0;
            opacity: 0.9;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .stat-label {{
            font-size: 0.9em;
            color: #666;
            margin-bottom: 5px;
        }}
        .stat-value {{
            font-size: 2em;
            font-weight: bold;
            color: #333;
        }}
        .stat-value.positive {{ color: #10b981; }}
        .stat-value.negative {{ color: #ef4444; }}
        .chart-container {{
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }}
        .footer {{
            text-align: center;
            color: #666;
            margin-top: 50px;
            padding: 20px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 백테스트 성과 보고서</h1>
        <p>생성일시: {datetime.now().strftime('%Y년 %m월 %d일 %H:%M:%S')}</p>
    </div>
    
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-label">총 수익률</div>
            <div class="stat-value {('positive' if stats['return_rate'] > 0 else 'negative')}">
                {stats['return_rate']:+.2f}%
            </div>
        </div>
        <div class="stat-card">
            <div class="stat-label">최종 자산</div>
            <div class="stat-value">{stats['final_krw']:,.0f}원</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">거래 횟수</div>
            <div class="stat-value">{stats['trade_count']:.0f}회</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">승률</div>
            <div class="stat-value">{stats.get('win_rate', 0):.1f}%</div>
        </div>
    </div>
    
    <div class="chart-container">
        {chart_html}
    </div>
    
    <div class="footer">
        <p>🪙 자동매매 트레이딩 시스템</p>
    </div>
</body>
</html>
"""
        return html

    def _calculate_statistics(self):
        """통계 계산"""
        return {
            'return_rate': self.df['return_rate'].mean() if 'return_rate' in self.df.columns else 0,
            'final_krw': self.df['final_krw'].mean() if 'final_krw' in self.df.columns else 0,
            'trade_count': self.df['trade_count'].mean() if 'trade_count' in self.df.columns else 0,
            'win_rate': self.df.get('win_rate', pd.Series([0])).mean()
        }

    def _create_charts(self):
        """차트 생성"""
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('수익률 분포', '파라미터별 수익률', '거래 횟수 분포', '상위 10개 조합'),
            specs=[[{"type": "histogram"}, {"type": "scatter"}],
                   [{"type": "box"}, {"type": "bar"}]]
        )

        # 1. 수익률 분포
        if 'return_rate' in self.df.columns:
            fig.add_trace(
                go.Histogram(x=self.df['return_rate'], name='수익률', nbinsx=30),
                row=1, col=1
            )

        # 2. 파라미터별 수익률 (param1 vs return_rate)
        if 'param1' in self.df.columns and 'return_rate' in self.df.columns:
            fig.add_trace(
                go.Scatter(x=self.df['param1'], y=self.df['return_rate'],
                          mode='markers', name='param1'),
                row=1, col=2
            )

        # 3. 거래 횟수 분포
        if 'trade_count' in self.df.columns:
            fig.add_trace(
                go.Box(y=self.df['trade_count'], name='거래 횟수'),
                row=2, col=1
            )

        # 4. 상위 10개 조합
        if 'return_rate' in self.df.columns:
            top10 = self.df.nlargest(10, 'return_rate')
            fig.add_trace(
                go.Bar(x=list(range(1, 11)), y=top10['return_rate'], name='상위 10개'),
                row=2, col=2
            )

        fig.update_layout(height=800, showlegend=False, title_text="백테스트 분석 차트")
        return fig


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='성과 보고서 생성')
    parser.add_argument('--csv', required=True, help='백테스트 결과 CSV 파일')

    args = parser.parse_args()

    report = PerformanceReport(args.csv)
    report.generate()


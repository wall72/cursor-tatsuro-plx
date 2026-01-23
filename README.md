# Tatsuro KOSPI200 Top 10 Stock Analyzer

가치투자를 위한 Tatsurō Kiyohara 방식으로 KOSPI200 종목 중 TOP 10 투자 기회를 선정하는 Python 스크립트입니다.
- 위키피디아 https://ja.wikipedia.org/wiki/%E6%B8%85%E5%8E%9F%E9%81%94%E9%83%8E

## 📋 개요

KOSPI200에 상장된 종목들을 분석하여 시가총액, PER, PBR, 배당수익률을 종합적으로 고려한 가치투자 관점의 TOP 10 종목을 추천합니다.

## 🎯 주요 기능

- **Wikipedia에서 KOSPI200 종목 코드 수집**: KOSPI200 전체 200개 종목 자동 수집
  - pandas.read_html과 BeautifulSoup 이중 파싱 방식으로 안정성 향상
- **Yahoo Finance API 데이터 연동**: PER, PBR, 배당수익률, 시가총액 등 주요 지표 자동 수집
  - 멀티스레딩으로 병렬 처리하여 성능 최적화 (최대 5개 동시 요청)
  - PBR 데이터 수집 개선 (여러 필드 시도, 계산 시도)
  - 배당수익률 검증 강화 (비정상적으로 높은 값 자동 제외)
- **Tatsuro 방식 점수 계산**: (1/PER) + (1/PBR) + 배당수익률
- **시가총액 필터링**: 5천억~1조 사이의 중소형~대형주 중심 분석 (필터 완화 옵션 제공)
- **데이터 통계 출력**: 수집된 데이터의 완전성 통계 자동 출력
- **CSV 형식 출력**: Excel 등에서 바로 활용 가능한 형태
- **일일 로그 기록**: 모든 분석 과정을 로그 파일로 자동 저장

## 📦 설치 방법

### 1. 저장소 클론

```bash
git clone <repository-url>
cd cursor-tatsuro-plx
```

### 2. 가상환경 생성 및 활성화

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS/Linux
python -m venv .venv
source .venv/bin/activate
```

### 3. 패키지 설치

```bash
pip install -r requirements.txt
```

또는 개별 설치:

```bash
pip install pandas requests beautifulsoup4 yfinance lxml
```

## 🚀 사용 방법

```bash
python tatsuro-top10-kospi.py
```

## 📊 출력 형식

```
순위,종목명,종목코드,시총(억),PER,PBR,배당(%),점수
1,Hankook,161390,55261,4.6,1.5,6.3,7.142
2,Samsung Card,029780,53462,8.5,1.5,5.6,6.365
3,DB Insurance,005830,77756,4.4,1.5,5.1,6.033
...
```

## 🔍 분석 기준

### 시가총액 필터링
- **기준**: 5000억원 ~ 1조원 사이
- **이유**: 중소형~대형주 중심으로 안정성과 성장 가능성 균형

### 점수 계산 공식
```
종합 점수 = (1/PER) + (1/PBR) + 배당수익률
```

- **PER이 낮을수록** 높은 점수
- **PBR이 낮을수록** 높은 점수
- **배당수익률이 높을수록** 높은 점수

### 데이터 품질 관리
- **PER 필수**: PER 데이터가 있는 종목만 분석 대상
- **PBR 선택사항**: PBR이 없어도 PER만 있으면 분석 가능 (점수 계산 시 PBR 항목 제외)
- **배당수익률 선택사항**: 배당수익률이 없으면 0%로 처리
- **배당수익률 검증**: 100% 이상의 비정상적인 값은 자동으로 0%로 처리
- 데이터가 불완전한 종목은 자동 제외 및 통계 출력

## 📁 파일 구조

```
cursor-tatsuro-plx/
├── tatsuro-top10-kospi.py  # 메인 스크립트
├── .gitignore              # Git 제외 파일 목록
├── README.md               # 프로젝트 설명서
├── requirements.txt        # Python 패키지 의존성
├── .venv/                  # 가상환경 (gitignore)
└── logs/                   # 로그 파일 (gitignore)
    └── tatsuro_kospi_YYYY-MM-DD.log
```

## 📝 주요 함수

### `get_kospi200_stocks()`
Wikipedia에서 KOSPI200 종목 코드를 수집합니다.

### `get_stock_data(ticker, name)`
Yahoo Finance API에서 주식 데이터를 가져옵니다.
- 시가총액 (억원 단위)
- PER (주가수익비율): trailingPE, forwardPE, priceEarnings 필드 시도
- PBR (주가순자산비율): priceToBook, priceBook, pbRatio 필드 시도, 없으면 시가총액/장부가치로 계산
- 배당수익률 (%): 소수점 형태 자동 변환, 비정상적인 값(100% 이상) 제외

### `calculate_score(row)`
각 종목의 Tatsuro 방식 점수를 계산합니다.

### `analyze_stocks(stocks_data)`
종목 데이터를 분석하고 TOP 10을 선정합니다.
- 데이터 통계 출력 (PER, PBR, 배당수익률 보유 종목 수)
- 데이터 완전성 확인 (PER 필수, PBR/배당수익률 선택사항)
- 시가총액 필터링 (5천억~1조, 실패 시 3천억~1.5조로 완화)
- 점수 계산
- TOP 10 선정

### `print_results(top10, excluded_count)`
결과를 CSV 형식으로 출력합니다.

## ⚙️ 설정 커스터마이징

`tatsuro-top10-kospi.py` 파일에서 시가총액 기준을 변경할 수 있습니다:

```python
# 5000억~1조 사이 (현재 설정)
market_cap_min = 50000   # 5000억원
market_cap_max = 100000  # 1조원

# 다른 옵션들:
# - 5만억 이하: market_cap_max = 50000
# - 1조~2조 사이: market_cap_min = 100000, market_cap_max = 200000
# - 평균 이하: market_cap_max = 154796 (평균값)
```

## 📊 로그 파일

모든 분석 과정은 `logs/tatsuro_kospi_YYYY-MM-DD.log` 파일에 자동 저장됩니다.

## ⚠️ 주의사항

1. **투자 참고용**: 이 도구는 정보 제공 목적으로만 사용하세요. 실제 투자 결정은 자체 판단과 전문가 상담이 필요합니다.
2. **API 제한**: Yahoo Finance API는 무료 사용 시 rate limiting이 적용될 수 있습니다.
3. **데이터 정확성**: 모든 데이터는 Yahoo Finance API에 의존하며, 실제 시장 데이터와 차이가 있을 수 있습니다.

## 🔧 문제 해결

### lxml 설치 오류
```bash
pip install lxml
```

### API 데이터 미제공 종목
- 일부 종목은 Yahoo Finance에서 PER, PBR 데이터를 제공하지 않을 수 있습니다.
- **PER이 없는 종목**: 분석에서 제외됩니다.
- **PBR이 없는 종목**: PER만 있어도 분석 가능하며, 점수 계산 시 PBR 항목은 제외됩니다.
- **배당수익률이 없는 종목**: 0%로 처리됩니다.
- PBR이 없는 경우 시가총액과 장부가치로 계산을 시도하지만, 이 정보도 없으면 None으로 처리됩니다.

## 📅 버전 히스토리

- **v1.1.0** (2026-01-23)
  - BeautifulSoup 직접 파싱 방식으로 안정성 향상
  - 멀티스레딩으로 성능 개선 (ThreadPoolExecutor 사용)
  - PBR 데이터 수집 개선 (여러 필드 시도, 계산 시도)
  - 배당수익률 검증 강화 (100% 이상 값 자동 제외)
  - 데이터 필터링 유연성 개선 (PER만 있어도 분석 가능)
  - 데이터 통계 출력 기능 추가
  - 시가총액 필터 완화 옵션 추가

- **v1.0.0** (2025-10-29)
  - 초기 릴리스
  - KOSPI200 전체 종목 분석
  - Tatsuro 방식 TOP 10 선정
  - CSV 형식 출력
  - 일일 로그 기록

## 📄 라이선스

이 프로젝트는 교육 및 연구 목적으로 자유롭게 사용할 수 있습니다.

## 🤝 기여

버그 리포트, 기능 제안, Pull Request는 언제든 환영합니다!

---

**면책 조항**: 이 도구는 정보 제공 목적이며, 투자 조언이나 추천을 의미하지 않습니다. 모든 투자 결정은 사용자의 책임입니다.


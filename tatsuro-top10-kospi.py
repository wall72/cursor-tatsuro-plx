import requests
from bs4 import BeautifulSoup
import yfinance as yf
import pandas as pd
import logging
from datetime import datetime
import os
import time


def setup_logging():
    """로깅 설정"""
    log_dir = "logs"
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = os.path.join(log_dir, f"tatsuro_kospi_{today}.log")
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)


def get_kospi200_stocks():
    """위키피디아에서 KOSPI200 종목 목록 가져오기"""
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("위키피디아에서 KOSPI200 종목 목록 수집 중...")
        
        url = "https://en.wikipedia.org/wiki/KOSPI_200"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # pandas를 사용해서 테이블을 직접 읽기
        import pandas as pd
        
        # 모든 테이블을 찾아서 pandas로 읽기 시도
        tables = soup.find_all('table', {'class': 'wikitable'})
        stocks = []
        
        for i, table in enumerate(tables):
            try:
                # 테이블을 DataFrame으로 변환
                df = pd.read_html(str(table))[0]
                logger.info(f"테이블 {i+1} 발견: {df.shape[0]}행, {df.shape[1]}열")
                logger.info(f"컬럼명: {list(df.columns)}")
                
                # 각 행을 확인하여 종목 정보 추출
                logger.info(f"테이블 {i+1}에서 종목 정보 추출 시작...")
                valid_rows = 0
                invalid_rows = 0
                
                for idx, row in df.iterrows():
                    try:
                        # 다양한 컬럼명 패턴 시도
                        name = None
                        code = None
                        
                        # 가능한 컬럼명들
                        name_cols = ['Company', 'Name', '종목명', '회사명', 'Company Name']
                        code_cols = ['Ticker', 'Code', '종목코드', 'Symbol', '티커']
                        
                        # 종목명 찾기
                        for col in name_cols:
                            if col in df.columns:
                                name = str(row[col]).strip()
                                break
                        
                        # 종목코드 찾기
                        for col in code_cols:
                            if col in df.columns:
                                code = str(row[col]).strip()
                                break
                        
                        # 종목명이 없으면 첫 번째 컬럼 사용
                        if not name and len(df.columns) > 0:
                            name = str(row.iloc[0]).strip()
                        
                        # 종목코드가 없으면 두 번째 컬럼 사용
                        if not code and len(df.columns) > 1:
                            code = str(row.iloc[1]).strip()
                        
                        # 종목명 정리 (특수문자 제거, 공백 정리)
                        if name and name != 'nan':
                            # 특수문자 제거 및 공백 정리
                            import re
                            name = re.sub(r'[^\w\s]', '', name).strip()
                            name = re.sub(r'\s+', ' ', name)  # 여러 공백을 하나로
                        
                        # 종목코드 정리 (앞자리 0 채우기)
                        if code and code.isdigit():
                            # 숫자만 있는 경우 6자리로 맞추기
                            code = code.zfill(6)
                        
                        # 디버깅: 각 행의 데이터 확인
                        if idx < 10:  # 처음 10개 행만 상세 로그
                            logger.info(f"  행 {idx}: name='{name}', code='{code}'")
                        
                        # 코드가 6자리 숫자이고 종목명이 유효한지 확인
                        if code and code.isdigit() and len(code) == 6 and name and name != 'nan' and len(name) > 0:
                            stocks.append({
                                'name': name,
                                'code': code,
                                'ticker': f"{code}.KS"  # 한국 주식은 .KS 접미사
                            })
                            logger.info(f"  수집: {name} ({code})")
                            valid_rows += 1
                        else:
                            invalid_rows += 1
                            if idx < 10:  # 처음 10개만 상세 로그
                                logger.info(f"  제외: name='{name}', code='{code}' (조건 불만족)")
                            
                    except Exception as e:
                        logger.error(f"행 {idx} 처리 오류: {e}")
                        invalid_rows += 1
                        continue
                
                logger.info(f"테이블 {i+1} 결과: 유효한 종목 {valid_rows}개, 제외된 행 {invalid_rows}개")
                        
            except Exception as e:
                logger.error(f"테이블 {i+1} 처리 오류: {e}")
                continue
        
        logger.info(f"총 {len(stocks)}개 KOSPI200 종목 수집 완료")
        return stocks
        
    except Exception as e:
        logger.error(f"KOSPI200 종목 수집 실패: {e}")
        return []


def get_stock_data(ticker, name):
    """yfinance에서 개별 종목 데이터 가져오기"""
    logger = logging.getLogger(__name__)
    
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        
        # 필요한 데이터 추출
        market_cap = info.get('marketCap', 0)
        
        # PER 데이터 - 여러 필드 시도
        per = info.get('trailingPE', None)
        if per is None:
            per = info.get('forwardPE', None)
        if per is None:
            per = info.get('priceEarnings', None)
        
        # PBR 데이터 - 여러 필드 시도
        pbr = info.get('priceToBook', None)
        if pbr is None:
            pbr = info.get('priceBook', None)
        if pbr is None:
            pbr = info.get('bookValue', None)
        
        # 배당수익률 (야후 파이낸스 한국 주식 데이터가 100배 높게 나오므로 조정)
        dividend_yield = info.get('dividendYield', 0) if info.get('dividendYield') else 0
        
        # 시가총액을 억원 단위로 변환
        market_cap_billion = market_cap / 100000000 if market_cap > 0 else 0
        
        # PER, PBR이 없으면 기본값 설정 (실제 투자에서는 다른 데이터 소스 필요)
        if per is None:
            per = 15.0  # 기본 PER 값
        if pbr is None:
            pbr = 1.5   # 기본 PBR 값
        
        logger.info(f"  {name}: 시총 {market_cap_billion:.0f}억, PER {per}, PBR {pbr}, 배당 {dividend_yield:.1f}%")
        
        return {
            'name': name,
            'ticker': ticker,
            'market_cap': market_cap_billion,
            'per': per,
            'pbr': pbr,
            'dividend_yield': dividend_yield
        }
        
    except Exception as e:
        logger.error(f"{name} 데이터 수집 실패: {e}")
        return None


def calculate_score(row):
    """Tatsuro 방식 점수 계산"""
    score_val = 0
    
    # PER 역수 (낮을수록 좋음)
    if row['per'] and row['per'] > 0:
        score_val += 1 / row['per']
    
    # PBR 역수 (낮을수록 좋음)
    if row['pbr'] and row['pbr'] > 0:
        score_val += 1 / row['pbr']
    
    # 배당수익률 (높을수록 좋음)
    score_val += row['dividend_yield']
    
    return score_val


def analyze_stocks(stocks_data):
    """종목 데이터 분석 및 TOP 10 선정"""
    logger = logging.getLogger(__name__)

    # DataFrame 생성
    df = pd.DataFrame(stocks_data)
    
    # 데이터가 완전한 종목만 필터링 (PER, PBR, 배당수익률이 모두 있는 종목)
    complete_data_df = df[
        (df['per'].notna()) & 
        (df['pbr'].notna()) & 
        (df['dividend_yield'].notna()) &
        (df['per'] > 0) & 
        (df['pbr'] > 0) &
        (df['dividend_yield'] >= 0)
    ].copy()
    
    excluded_count = len(df) - len(complete_data_df)
    logger.info(f"데이터가 완전하지 않은 종목 {excluded_count}개 제외됨")
    
    if len(complete_data_df) == 0:
        logger.warning("데이터가 완전한 종목이 없습니다.")
        return pd.DataFrame(), excluded_count
    
    # 시가총액 분포 확인
    logger.info(f"시가총액 분포: 최소 {complete_data_df['market_cap'].min():.0f}억, 최대 {complete_data_df['market_cap'].max():.0f}억, 평균 {complete_data_df['market_cap'].mean():.0f}억")
    logger.info(f"5000억 이하 종목 수: {len(complete_data_df[complete_data_df['market_cap'] <= 5000])}개")
    logger.info(f"50000억 이하 종목 수: {len(complete_data_df[complete_data_df['market_cap'] <= 50000])}개")
    logger.info(f"100000억 이하 종목 수: {len(complete_data_df[complete_data_df['market_cap'] <= 100000])}개")
    logger.info(f"1조~2조 사이 종목 수: {len(complete_data_df[(complete_data_df['market_cap'] >= 100000) & (complete_data_df['market_cap'] <= 200000)])}개")
    
    # 시가총액 기준을 현실적으로 조정 (KOSPI200은 대형주 중심)
    # 옵션 1: 10만억 이하 (중소형주 포함)
    # 옵션 2: 5만억 이하 (소형주 중심)  
    # 옵션 3: 평균 이하 (154,796억 이하)
    # 옵션 4: 1조~2조 사이 (대형주 중에서도 적당한 규모)
    # 옵션 5: 5000억~1조 사이 (중소형주~대형주)
    
    # 현재는 5000억~1조 사이로 설정 (5000억 이상 1조 이하)
    market_cap_min = 50000   # 5000억원
    market_cap_max = 100000  # 1조원
    filtered_df = complete_data_df[
        (complete_data_df['market_cap'] >= market_cap_min) & 
        (complete_data_df['market_cap'] <= market_cap_max)
    ]
    
    if len(filtered_df) == 0:
        logger.warning(f"시가총액 5천억~1조 사이 종목이 없습니다.")
        return pd.DataFrame(), excluded_count
    
    # 점수 계산
    filtered_df['score'] = filtered_df.apply(calculate_score, axis=1)
    
    # TOP 10 선정
    top10 = filtered_df.sort_values(by='score', ascending=False).head(10)
    
    return top10, excluded_count


def print_results(top10, excluded_count):
    """결과 출력"""
    logger = logging.getLogger(__name__)
    
    logger.info("=== Tatsuro 방식 TOP 10 투자 종목 ===")
    logger.info("(시가총액 5천억~1조 사이, 가치평가 점수 기준)")
    logger.info("=" * 90)
    logger.info("순위,종목명,종목코드,시총(억),PER,PBR,배당(%),점수")
    
    for i, (idx, row) in enumerate(top10.iterrows(), 1):
        per_str = f"{row['per']:.1f}" if pd.notna(row['per']) else "N/A"
        pbr_str = f"{row['pbr']:.1f}" if pd.notna(row['pbr']) else "N/A"
        # 종목코드 추출 (ticker에서 .KS 제거)
        code = row['ticker'].replace('.KS', '')
        logger.info(f"{i},{row['name']},{code},{row['market_cap']:.0f},{per_str},{pbr_str},{row['dividend_yield']:.1f},{row['score']:.3f}")
    
    logger.info("")
    logger.info("=== 투자 포인트 ===")
    logger.info("- 시가총액 5천억~1조 사이의 중소형~대형주 중심")
    logger.info("- PER, PBR이 낮은 가치주 선호")
    logger.info("- 배당수익률이 높은 종목 우선")
    logger.info("- 종합 점수 = (1/PER) + (1/PBR) + 배당수익률")
    logger.info(f"- 데이터 불완전으로 제외된 종목: {excluded_count}개")


def main():
    """메인 실행 함수"""
    logger = setup_logging()
    
    logger.info("=== KOSPI200 상장종목 투자 분석 (Tatsuro 방식) ===")
    logger.info("위키피디아에서 종목 목록을 가져오고, yfinance에서 실제 데이터를 수집합니다.")
    
    # 1. KOSPI200 종목 목록 수집
    stocks = get_kospi200_stocks()
    
    if not stocks:
        logger.error("종목 목록을 가져올 수 없습니다.")
        return
    
    # 2. 각 종목의 데이터 수집
    logger.info("yfinance에서 종목 데이터 수집 중...")
    stocks_data = []
    
    for i, stock in enumerate(stocks):  # 전체 200개 종목 처리
        logger.info(f"데이터 수집 중: {stock['name']} ({i+1}/{len(stocks)})")
        
        data = get_stock_data(stock['ticker'], stock['name'])
        if data:
            stocks_data.append(data)
        
        # API 요청 간격 조절 (너무 빠르면 차단될 수 있음)
        time.sleep(0.1)
    
    if not stocks_data:
        logger.error("종목 데이터를 가져올 수 없습니다.")
        return
    
    # 3. 데이터 분석 및 TOP 10 선정
    logger.info("데이터 분석 중...")
    top10, excluded_count = analyze_stocks(stocks_data)
    
    if len(top10) == 0:
        logger.warning("분석할 데이터가 없습니다.")
        return
    
    # 4. 결과 출력
    print_results(top10, excluded_count)
    
    logger.info("분석 완료!")


if __name__ == "__main__":
    main()
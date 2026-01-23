import requests
from bs4 import BeautifulSoup
import yfinance as yf
import pandas as pd
import logging
from datetime import datetime
import os
import time
import re
from concurrent.futures import ThreadPoolExecutor, as_completed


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
        
        # pandas의 read_html을 URL에 직접 사용 (더 안정적)
        try:
            dfs = pd.read_html(url, attrs={'id': 'constituents'})
            if dfs:
                df = dfs[0]
                logger.info(f"종목 테이블 발견: {df.shape[0]}행, {df.shape[1]}열")
                logger.info(f"컬럼명: {list(df.columns)}")
            else:
                # id로 찾지 못하면 모든 테이블 시도
                dfs = pd.read_html(url)
                df = None
                for table_df in dfs:
                    # Company와 Symbol 컬럼이 있는 테이블 찾기
                    if 'Company' in table_df.columns and 'Symbol' in table_df.columns:
                        df = table_df
                        logger.info(f"종목 테이블 발견: {df.shape[0]}행, {df.shape[1]}열")
                        break
                
                if df is None:
                    logger.warning("종목 테이블을 찾을 수 없습니다. 첫 번째 테이블 사용")
                    df = dfs[0] if dfs else None
        except Exception as e:
            logger.warning(f"pandas.read_html 실패: {e}, BeautifulSoup으로 재시도...")
            # BeautifulSoup으로 대체
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # constituents 테이블 찾기
            table = soup.find('table', {'id': 'constituents'})
            if not table:
                # 모든 wikitable 중에서 Company와 Symbol 컬럼이 있는 테이블 찾기
                tables = soup.find_all('table', {'class': 'wikitable'})
                for t in tables:
                    headers_row = t.find('tr')
                    if headers_row:
                        headers_text = headers_row.get_text().lower()
                        if 'company' in headers_text and 'symbol' in headers_text:
                            table = t
                            break
            
            if not table:
                raise Exception("종목 테이블을 찾을 수 없습니다")
            
            # BeautifulSoup으로 직접 파싱
            rows = table.find_all('tr')
            if not rows:
                raise Exception("테이블에 데이터가 없습니다")
            
            # 헤더 추출
            header_row = rows[0]
            headers = [th.get_text(strip=True) for th in header_row.find_all(['th', 'td'])]
            
            # 데이터 행 추출
            data_rows = []
            for row in rows[1:]:
                cells = row.find_all(['td', 'th'])
                if len(cells) >= 2:  # 최소 2개 컬럼 필요
                    row_data = [cell.get_text(strip=True) for cell in cells]
                    data_rows.append(row_data)
            
            # DataFrame 생성
            if data_rows:
                df = pd.DataFrame(data_rows, columns=headers[:len(data_rows[0])] if len(headers) >= len(data_rows[0]) else None)
                if df.columns[0] != headers[0]:  # 컬럼명이 제대로 설정되지 않은 경우
                    df.columns = headers[:len(df.columns)]
            else:
                raise Exception("테이블 데이터를 추출할 수 없습니다")
        
        if df is None:
            raise Exception("데이터프레임을 생성할 수 없습니다")
        
        stocks = []
        valid_rows = 0
        invalid_rows = 0
        
        # 컬럼명 정규화
        df.columns = [col.strip() for col in df.columns]
        
        # 가능한 컬럼명들
        name_cols = ['Company', 'Name', '종목명', '회사명', 'Company Name']
        code_cols = ['Symbol', 'Ticker', 'Code', '종목코드', '티커']
        
        # 실제 컬럼명 찾기
        name_col = None
        code_col = None
        
        for col in name_cols:
            if col in df.columns:
                name_col = col
                break
        
        for col in code_cols:
            if col in df.columns:
                code_col = col
                break
        
        # 컬럼을 찾지 못한 경우 첫 번째, 두 번째 컬럼 사용
        if not name_col and len(df.columns) > 0:
            name_col = df.columns[0]
        if not code_col and len(df.columns) > 1:
            code_col = df.columns[1]
        
        logger.info(f"사용 컬럼: 종목명='{name_col}', 종목코드='{code_col}'")
        
        # 각 행 처리
        for idx, row in df.iterrows():
            try:
                # 종목명 추출
                name = str(row[name_col]).strip() if name_col else None
                code = str(row[code_col]).strip() if code_col else None
                
                # 종목명에서 링크 텍스트 추출 (BeautifulSoup 링크 제거)
                if name and '<' in name:
                    # HTML 태그가 포함된 경우 BeautifulSoup으로 파싱
                    name_soup = BeautifulSoup(name, 'html.parser')
                    name = name_soup.get_text().strip()
                
                # 종목명 정리 (특수문자 제거, 공백 정리)
                if name and name != 'nan':
                    name = re.sub(r'[^\w\s]', '', name).strip()
                    name = re.sub(r'\s+', ' ', name)
                
                # 종목코드 정리 (앞자리 0 채우기)
                if code:
                    # 숫자만 추출
                    code_digits = re.sub(r'\D', '', code)
                    if code_digits.isdigit():
                        code = code_digits.zfill(6)
                    else:
                        code = None
                
                # 유효성 검사
                if code and len(code) == 6 and name and name != 'nan' and len(name) > 0:
                    # 중복 제거
                    if not any(s['code'] == code for s in stocks):
                        stocks.append({
                            'name': name,
                            'code': code,
                            'ticker': f"{code}.KS"
                        })
                        valid_rows += 1
                        if valid_rows <= 10:  # 처음 10개만 로그
                            logger.info(f"  수집: {name} ({code})")
                else:
                    invalid_rows += 1
                    if invalid_rows <= 5:  # 처음 5개만 로그
                        logger.debug(f"  제외: name='{name}', code='{code}'")
                        
            except Exception as e:
                logger.debug(f"행 {idx} 처리 오류: {e}")
                invalid_rows += 1
                continue
        
        logger.info(f"총 {len(stocks)}개 KOSPI200 종목 수집 완료 (유효: {valid_rows}, 제외: {invalid_rows})")
        return stocks
        
    except Exception as e:
        logger.error(f"KOSPI200 종목 수집 실패: {e}", exc_info=True)
        return []


def get_stock_data(ticker, name):
    """yfinance에서 개별 종목 데이터 가져오기"""
    logger = logging.getLogger(__name__)
    
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        
        # info가 비어있거나 None인 경우 처리
        if not info or len(info) == 0:
            logger.debug(f"{name}: 정보가 없습니다")
            return None
        
        # 필요한 데이터 추출
        market_cap = info.get('marketCap', 0) or 0
        
        # 시가총액이 0이면 스킵
        if market_cap == 0:
            logger.debug(f"{name}: 시가총액 정보가 없습니다")
            return None
        
        # PER 데이터 - 여러 필드 시도
        per = info.get('trailingPE') or info.get('forwardPE') or info.get('priceEarnings')
        
        # PBR 데이터 - 여러 필드 시도
        pbr = info.get('priceToBook') or info.get('priceBook') or info.get('pbRatio')
        
        # PBR이 없으면 시가총액과 장부가치로 계산 시도
        if pbr is None:
            book_value = info.get('bookValue')
            current_price = info.get('currentPrice') or info.get('regularMarketPrice')
            if book_value and current_price and book_value > 0:
                pbr = current_price / book_value
        
        # 배당수익률 (야후 파이낸스는 소수점 형태로 제공, 예: 0.03 = 3%)
        dividend_yield = info.get('dividendYield', 0) or 0
        # 소수점을 퍼센트로 변환 (0.03 -> 3.0)
        # 한국 주식의 경우 이미 퍼센트 단위일 수 있으므로 확인
        if dividend_yield:
            # 1보다 작으면 소수점 형태 (0.03 = 3%)
            if dividend_yield < 1:
                dividend_yield = dividend_yield * 100
            # 비정상적으로 높은 값(100% 이상)은 제외
            if dividend_yield > 100:
                dividend_yield = 0
        
        # 시가총액을 억원 단위로 변환
        market_cap_billion = market_cap / 100000000
        
        # PER, PBR이 없으면 None으로 유지 (나중에 필터링)
        # 기본값을 설정하지 않고, 데이터가 완전한 종목만 사용
        
        logger.debug(f"  {name}: 시총 {market_cap_billion:.0f}억, PER {per}, PBR {pbr}, 배당 {dividend_yield:.1f}%")
        
        return {
            'name': name,
            'ticker': ticker,
            'market_cap': market_cap_billion,
            'per': per,
            'pbr': pbr,
            'dividend_yield': dividend_yield
        }
        
    except Exception as e:
        logger.debug(f"{name} 데이터 수집 실패: {e}")
        return None


def calculate_score(row):
    """Tatsuro 방식 점수 계산
    
    점수 = (1/PER) + (1/PBR) + 배당수익률
    - PER, PBR이 낮을수록 좋음 (역수 사용)
    - 배당수익률이 높을수록 좋음
    """
    score_val = 0.0
    
    # PER 역수 (낮을수록 좋음, 0보다 큰 값만 사용)
    if pd.notna(row['per']) and row['per'] > 0:
        score_val += 1.0 / row['per']
    
    # PBR 역수 (낮을수록 좋음, 0보다 큰 값만 사용)
    if pd.notna(row['pbr']) and row['pbr'] > 0:
        score_val += 1.0 / row['pbr']
    
    # 배당수익률 (높을수록 좋음, 퍼센트 단위)
    if pd.notna(row['dividend_yield']) and row['dividend_yield'] >= 0:
        score_val += row['dividend_yield']  # 퍼센트 단위 그대로 사용
    
    return score_val


def analyze_stocks(stocks_data):
    """종목 데이터 분석 및 TOP 10 선정"""
    logger = logging.getLogger(__name__)

    # DataFrame 생성
    df = pd.DataFrame(stocks_data)
    
    # 데이터 통계 출력
    logger.info(f"총 {len(df)}개 종목 데이터 수집됨")
    logger.info(f"  - PER 데이터 있는 종목: {df['per'].notna().sum()}개")
    logger.info(f"  - PBR 데이터 있는 종목: {df['pbr'].notna().sum()}개")
    logger.info(f"  - 배당수익률 데이터 있는 종목: {df['dividend_yield'].notna().sum()}개")
    logger.info(f"  - PER과 PBR 모두 있는 종목: {((df['per'].notna()) & (df['pbr'].notna())).sum()}개")
    
    # 데이터 필터링: PER이 있고 양수인 종목 (PBR은 선택사항)
    # 배당수익률은 선택사항으로 처리 (없으면 0으로 간주)
    complete_data_df = df[
        (df['per'].notna()) & 
        (df['per'] > 0)
    ].copy()
    
    # PBR이 없는 경우 None으로 유지 (점수 계산 시 제외)
    # 배당수익률이 없는 경우 0으로 설정
    complete_data_df['dividend_yield'] = complete_data_df['dividend_yield'].fillna(0)
    complete_data_df['dividend_yield'] = complete_data_df['dividend_yield'].clip(lower=0)
    
    excluded_count = len(df) - len(complete_data_df)
    logger.info(f"데이터가 완전하지 않은 종목 {excluded_count}개 제외됨")
    logger.info(f"분석 대상 종목: {len(complete_data_df)}개")
    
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
    # Tatsuro 방식: 적당한 규모의 가치주 선호
    # 현재는 5천억~1조 사이로 설정 (중소형~대형주)
    market_cap_min = 50000   # 5천억원
    market_cap_max = 100000  # 1조원
    
    filtered_df = complete_data_df[
        (complete_data_df['market_cap'] >= market_cap_min) & 
        (complete_data_df['market_cap'] <= market_cap_max)
    ]
    
    if len(filtered_df) == 0:
        logger.warning(f"시가총액 {market_cap_min//10000}천억~{market_cap_max//10000}조 사이 종목이 없습니다.")
        # 필터를 완화하여 재시도
        logger.info("필터를 완화하여 재시도...")
        market_cap_min = 30000  # 3천억원
        market_cap_max = 150000  # 1.5조원
        filtered_df = complete_data_df[
            (complete_data_df['market_cap'] >= market_cap_min) & 
            (complete_data_df['market_cap'] <= market_cap_max)
        ]
        if len(filtered_df) == 0:
            logger.warning("완화된 필터로도 종목을 찾을 수 없습니다.")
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
    
    # 2. 각 종목의 데이터 수집 (멀티스레딩으로 성능 개선)
    logger.info(f"yfinance에서 {len(stocks)}개 종목 데이터 수집 중...")
    stocks_data = []
    
    def fetch_stock_data(stock):
        """종목 데이터를 가져오는 헬퍼 함수"""
        try:
            data = get_stock_data(stock['ticker'], stock['name'])
            return data
        except Exception as e:
            logger.debug(f"{stock['name']} 데이터 수집 실패: {e}")
            return None
    
    # ThreadPoolExecutor를 사용하여 병렬 처리 (최대 5개 동시 요청)
    with ThreadPoolExecutor(max_workers=5) as executor:
        # 모든 작업 제출
        future_to_stock = {
            executor.submit(fetch_stock_data, stock): stock 
            for stock in stocks
        }
        
        # 완료된 작업 처리
        completed = 0
        for future in as_completed(future_to_stock):
            completed += 1
            stock = future_to_stock[future]
            try:
                data = future.result()
                if data:
                    stocks_data.append(data)
                if completed % 10 == 0 or completed == len(stocks):
                    logger.info(f"진행 상황: {completed}/{len(stocks)} 완료 (수집 성공: {len(stocks_data)}개)")
            except Exception as e:
                logger.debug(f"{stock['name']} 처리 중 오류: {e}")
            
            # API 요청 간격 조절 (너무 빠르면 차단될 수 있음)
            time.sleep(0.05)
    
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
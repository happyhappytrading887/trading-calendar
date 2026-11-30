import streamlit as st
import pandas as pd
import calendar
from datetime import datetime, date
import gspread
from google.oauth2.service_account import Credentials

# 페이지 기본 설정
st.set_page_config(page_title="200만 → 2,000만 실전 매매일지", layout="wide")

START_CAPITAL = 2000000    # 시작 시드 200만 원
TARGET_CAPITAL = 20000000  # 목표 금액 2,000만 원
COLUMNS = ["date", "profit", "ticker", "note", "journal"]

# 구글 시트 연결 함수
@st.cache_resource
def get_worksheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    client = gspread.authorize(creds)
    return client.open_by_key(st.secrets["SHEET_ID"]).sheet1

# 데이터 불러오기
def load_data():
    try:
        ws = get_worksheet()
        records = ws.get_all_records()
        if not records:
            return pd.DataFrame(columns=COLUMNS)
        df = pd.DataFrame(records)
        for col in COLUMNS:
            if col not in df.columns:
                df[col] = ""
        df["date"] = df["date"].astype(str)
        df["profit"] = pd.to_numeric(df["profit"], errors="coerce").fillna(0)
        df["ticker"] = df["ticker"].astype(str)
        df["note"] = df["note"].astype(str)
        df["journal"] = df["journal"].astype(str)
        return df[COLUMNS]
    except Exception as e:
        st.error(f"구글 시트 연결 오류: {e}")
        return pd.DataFrame(columns=COLUMNS)

# 데이터 저장하기 (구글 시트 영구 반영)
def save_data(df):
    ws = get_worksheet()
    ws.clear()
    upload_df = df[COLUMNS].fillna("")
    data_to_upload = [COLUMNS] + upload_df.values.tolist()
    ws.update(data_to_upload)

# 모바일용 만 원 단위 축약 포맷 함수
def format_mobile_profit(val):
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    abs_val = abs(val)
    if abs_val == 0:
        return "0원"
    elif abs_val >= 10000:
        man = abs_val / 10000
        return f"{sign}{int(man):,}만" if man.is_integer() else f"{sign}{man:,.1f}만"
    else:
        return f"{sign}{int(abs_val):,}"

# 상세 일지 팝업 다이얼로그
@st.dialog("📖 상세 매매일지")
def show_journal_dialog(d_str, row_data):
    p_val = row_data["profit"]
    sign = "+" if p_val > 0 else ""
    color = "#ff4b4b" if p_val > 0 else ("#3b82f6" if p_val < 0 else "#aaaaaa")
    
    st.markdown(f"### 📅 {d_str}")
    st.markdown(f"**당일 손익:** <span style='color:{color}; font-size:18px; font-weight:bold;'>{sign}{p_val:,.0f}원</span>", unsafe_allow_html=True)
    if row_data["ticker"].strip():
        st.markdown(f"**주요 종목:** {row_data['ticker']}")
    if row_data["note"].strip():
        st.markdown(f"**한줄 요약:** {row_data['note']}")
    st.divider()
    if row_data["journal"].strip():
        st.write(row_data["journal"])
    else:
        st.caption("작성된 상세 복기 내용이 없습니다.")

df = load_data()

# URL 쿼리 파라미터로 일지 보기 버튼 클릭 감지
selected_date = st.query_params.get("view_date", None)
if selected_date and not df.empty:
    matched = df[df["date"] == selected_date]
    if not matched.empty:
        # 파라미터 초기화 후 팝업 실행
        st.query_params.clear()
        show_journal_dialog(selected_date, matched.iloc[0])

# 상단 타이틀 & 핵심 지표
st.title("📈 [200만 → 2,000만] 실전 데이트레이딩 매매일지")

total_profit = df["profit"].sum() if not df.empty else 0
current_balance = START_CAPITAL + total_profit
progress = min(max((current_balance - START_CAPITAL) / (TARGET_CAPITAL - START_CAPITAL), 0.0), 1.0)
trade_days = df["date"].nunique() if not df.empty else 0
win_days = len(df[df["profit"] > 0]) if not df.empty else 0
loss_days = len(df[df["profit"] < 0]) if not df.empty else 0
win_rate = (win_days / (win_days + loss_days) * 100) if (win_days + loss_days) > 0 else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("현재 계좌 잔고", f"{current_balance:,.0f}원", f"{total_profit:+,.0f}원")
col2.metric("누적 매매 횟수", f"{trade_days}회")
col3.metric("누적 승률 (일 기준)", f"{win_rate:.1f}%", f"{win_days}승 {loss_days}패")
col4.metric("남은 목표 금액", f"{max(TARGET_CAPITAL - current_balance, 0):,.0f}원")

st.progress(progress)
st.divider()

# 사이드바: 관리자 전용 매매일지 작성 & 삭제
with st.sidebar:
    st.header("✍️ 매매일지 관리")
    admin_pw = st.text_input("관리자 비밀번호", type="password")
    
    if admin_pw == st.secrets.get("ADMIN_PASSWORD", "1234"):
        st.subheader("1. 일지 작성 / 수정")
        input_date = st.date_input("매매일", value=date.today())
        
        date_str = input_date.strftime("%Y-%m-%d")
        existing = df[df["date"] == date_str]
        def_profit = int(existing["profit"].iloc[0]) if not existing.empty else 0
        def_ticker = existing["ticker"].iloc[0] if not existing.empty else ""
        def_note = existing["note"].iloc[0] if not existing.empty else ""
        def_journal = existing["journal"].iloc[0] if not existing.empty else ""

        input_profit = st.number_input("당일 실현손익 (원)", value=def_profit, step=10000, format="%d")
        input_ticker = st.text_input("주요 매매 종목", value=def_ticker, placeholder="예: 가온전선, 알테오젠")
        input_note = st.text_input("캘린더 한줄 요약", value=def_note, placeholder="예: 5일선 돌파 미수 풀배팅 (+14%)")
        input_journal = st.text_area(
            "상세 매매일지 (진입 근거 / 복기)",
            value=def_journal,
            height=180,
            placeholder="1. 진입 자리 및 수급 근거:\n2. 청산 및 손절 기준:\n3. 오늘 매매 복기:"
        )
        
        if st.button("구글 시트에 저장하기", use_container_width=True):
            df = df[df["date"] != date_str]
            new_row = pd.DataFrame([{
                "date": date_str,
                "profit": int(input_profit),
                "ticker": input_ticker,
                "note": input_note,
                "journal": input_journal
            }])
            df = pd.concat([df, new_row], ignore_index=True).sort_values("date")
            save_data(df)
            st.success(f"{date_str} 매매일지가 저장되었습니다!")
            st.rerun()

        st.divider()
        st.subheader("2. 기록 삭제")
        if not df.empty:
            del_date = st.selectbox("삭제할 날짜 선택", df["date"].tolist()[::-1])
            if st.button("선택한 날짜 기록 삭제", type="primary", use_container_width=True):
                df = df[df["date"] != del_date]
                save_data(df)
                st.warning(f"{del_date} 기록이 삭제되었습니다.")
                st.rerun()
        else:
            st.caption("삭제할 매매 기록이 없습니다.")
    else:
        st.info("시청자 열람 모드입니다. (작성·수정은 관리자 전용)")

# 메인 화면: 월별 손익 캘린더
c_year, c_month, _ = st.columns([1, 1, 4])
sel_year = c_year.selectbox("연도", [2026, 2027], index=0)
sel_month = c_month.selectbox("월", list(range(1, 13)), index=datetime.now().month - 1)

month_prefix = f"{sel_year}-{sel_month:02d}"
month_df = df[df["date"].str.startswith(month_prefix)] if not df.empty else pd.DataFrame()
month_profit = month_df["profit"].sum() if not month_df.empty else 0
st.subheader(f"🗓️ {sel_year}년 {sel_month}월 손익 합계: {month_profit:+,.0f}원")

cal = calendar.monthcalendar(sel_year, sel_month)
days_kr = ["월", "화", "수", "목", "금", "토", "일"]

profit_map = dict(zip(df["date"], df["profit"])) if not df.empty else {}
note_map = dict(zip(df["date"], df["note"])) if not df.empty else {}
journal_map = dict(zip(df["date"], df["journal"])) if not df.empty else {}
ticker_map = dict(zip(df["date"], df["ticker"])) if not df.empty else {}

calendar_html = (
    '<style>'
    '.cal-wrapper { background-color: #0F172A; padding: 14px; border-radius: 12px; border: 1px solid #1E293B; }'
    '.cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; width: 100%; }'
    '.cal-header { text-align: center; font-weight: bold; padding: 6px 0; font-size: 13px; color: #E2E8F0; }'
    '.cal-cell { border-radius: 8px; padding: 7px; min-height: 94px; display: flex; flex-direction: column; justify-content: space-between; overflow: hidden; }'
    '.cal-day { font-size: 12px; font-weight: 600; color: #F8FAFC; }'
    '.cal-day-empty { font-size: 12px; color: #94A3B8; }'
    '.cal-profit-pc { font-size: 14px; font-weight: bold; margin-top: 3px; display: block; }'
    '.cal-profit-mob { display: none; font-size: 11px; font-weight: bold; margin-top: 2px; letter-spacing: -0.5px; }'
    '.cal-note { font-size: 11px; color: #CBD5E1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 3px; }'
    '.cal-btn { display: inline-block; text-align: center; background-color: #334155; color: #F8FAFC !important; text-decoration: none !important; font-size: 11px; font-weight: 600; padding: 4px 0; border-radius: 5px; margin-top: 5px; border: 1px solid #475569; transition: 0.2s; }'
    '.cal-btn:hover { background-color: #475569; border-color: #94A3B8; }'
    '@media (max-width: 600px) {'
    '  .cal-wrapper { padding: 8px 6px; border-radius: 8px; }'
    '  .cal-grid { gap: 3px; }'
    '  .cal-cell { padding: 4px 2px; min-height: 68px; border-radius: 5px; }'
    '  .cal-day, .cal-day-empty { font-size: 10px; }'
    '  .cal-profit-pc { display: none; }'
    '  .cal-profit-mob { display: block; }'
    '  .cal-note { display: none; }'
    '  .cal-btn { font-size: 9px; padding: 2px 0; margin-top: 3px; }'
    '}'
    '</style>'
    '<div class="cal-wrapper"><div class="cal-grid">'
)

for day_name in days_kr:
    calendar_html += f'<div class="cal-header">{day_name}</div>'

for week in cal:
    for day in week:
        if day == 0:
            calendar_html += '<div class="cal-cell" style="background:transparent; border:none;"></div>'
        else:
            d_str = f"{sel_year}-{sel_month:02d}-{day:02d}"
            if d_str in profit_map:
                p = profit_map[d_str]
                n = note_map.get(d_str, "")
                j = journal_map.get(d_str, "").strip()
                t = ticker_map.get(d_str, "").strip()
                
                if p > 0:
                    bg_color = "#3B1219"
                    border_color = "#FF4D4F"
                    txt_color = "#FF6B6B"
                elif p < 0:
                    bg_color = "#102A4C"
                    border_color = "#3B82F6"
                    txt_color = "#60A5FA"
                else:
                    bg_color = "#1E293B"
                    border_color = "#64748B"
                    txt_color = "#E2E8F0"
                    
                sign = "+" if p > 0 else ""
                pc_text = f"{sign}{p:,.0f}원"
                mob_text = format_mobile_profit(p)
                
                btn_html = f'<a class="cal-btn" href="?view_date={d_str}" target="_self">일지 보기</a>' if (j or t or n) else ''
                
                calendar_html += (
                    f'<div class="cal-cell" style="background-color:{bg_color}; border:1px solid {border_color};">'
                    f'<div><div class="cal-day">{day}</div>'
                    f'<div class="cal-profit-pc" style="color:{txt_color};">{pc_text}</div>'
                    f'<div class="cal-profit-mob" style="color:{txt_color};">{mob_text}</div>'
                    f'<div class="cal-note">{n}</div></div>'
                    f'{btn_html}'
                    f'</div>'
                )
            else:
                calendar_html += (
                    f'<div class="cal-cell" style="background-color:#1E293B; border:1px solid #334155;">'
                    f'<div class="cal-day-empty">{day}</div>'
                    f'</div>'
                )

calendar_html += '</div></div>'
st.markdown(calendar_html, unsafe_allow_html=True)
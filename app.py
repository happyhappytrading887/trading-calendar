import streamlit as st
import pandas as pd
import calendar
from datetime import datetime, date
import gspread
from google.oauth2.service_account import Credentials

# 페이지 기본 설정
st.set_page_config(
    page_title="200만 → 2,000만 실전 매매일지",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"  # 시청자 접속 시 깔끔한 전체화면 유지
)

START_CAPITAL = 2000000    # 시작 시드 200만 원
TARGET_CAPITAL = 20000000  # 목표 금액 2,000만 원
COLUMNS = ["date", "profit", "ticker", "note", "journal"]

# 전역 다크 트레이딩 터미널 CSS 주입 (라이트/다크 모드 무관하게 전체 디자인 통일)
st.markdown("""
<style>
    /* 전체 앱 배경 및 기본 텍스트 색상 강제 통일 */
    .stApp {
        background-color: #0B1120 !important;
        color: #F8FAFC !important;
    }
    /* 상단 기본 Streamlit 헤더 투명화 */
    header[data-testid="stHeader"] {
        background-color: rgba(11, 17, 32, 0.85) !important;
    }
    /* 사이드바 다크 테마 통일 */
    section[data-testid="stSidebar"] {
        background-color: #0F172A !important;
        border-right: 1px solid #1E293B !important;
    }
    section[data-testid="stSidebar"] * {
        color: #E2E8F0 !important;
    }
    section[data-testid="stSidebar"] input,
    section[data-testid="stSidebar"] textarea,
    section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
        background-color: #1E293B !important;
        border-color: #334155 !important;
        color: #F8FAFC !important;
    }
    /* 메인 화면 셀렉트박스(연도/월) 다크 스타일링 */
    div[data-baseweb="select"] > div {
        background-color: #111827 !important;
        border: 1px solid #1E293B !important;
        color: #F8FAFC !important;
        border-radius: 8px !important;
    }
    div[data-baseweb="select"] span {
        color: #F8FAFC !important;
    }
    /* 상단 타이틀 배너 */
    .hero-box {
        background: linear-gradient(135deg, #111827 0%, #0F172A 100%);
        border: 1px solid #1E293B;
        border-radius: 14px;
        padding: 20px 24px;
        margin-bottom: 18px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
    }
    .hero-badge {
        display: inline-block;
        background: rgba(239, 68, 68, 0.15);
        color: #F87171;
        border: 1px solid rgba(239, 68, 68, 0.4);
        font-size: 11px;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 999px;
        letter-spacing: 0.5px;
        margin-bottom: 6px;
    }
    .hero-title {
        font-size: 24px;
        font-weight: 800;
        color: #F8FAFC;
        margin: 0;
        letter-spacing: -0.5px;
    }
    .hero-sub {
        font-size: 13px;
        color: #94A3B8;
        margin-top: 4px;
    }
    /* 커스텀 KPI 4종 카드 그리드 */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 12px;
        margin-bottom: 16px;
    }
    .kpi-card {
        background-color: #111827;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 16px 18px;
    }
    .kpi-label {
        font-size: 12px;
        color: #94A3B8;
        font-weight: 600;
        margin-bottom: 6px;
    }
    .kpi-value {
        font-size: 22px;
        font-weight: 800;
        color: #F8FAFC;
        letter-spacing: -0.5px;
    }
    .kpi-delta {
        font-size: 12px;
        font-weight: 700;
        margin-top: 4px;
    }
    /* 목표 달성률 게이지 바 */
    .prog-wrap {
        background-color: #111827;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 22px;
    }
    .prog-header {
        display: flex;
        justify-content: space-between;
        font-size: 12px;
        color: #CBD5E1;
        font-weight: 600;
        margin-bottom: 8px;
    }
    .prog-track {
        width: 100%;
        height: 10px;
        background-color: #1E293B;
        border-radius: 999px;
        overflow: hidden;
    }
    .prog-fill {
        height: 100%;
        background: linear-gradient(90deg, #EF4444 0%, #F59E0B 100%);
        border-radius: 999px;
        transition: width 0.4s ease;
    }
    /* 모바일 반응형 조정 */
    @media (max-width: 768px) {
        .kpi-grid { grid-template-columns: repeat(2, 1fr); gap: 8px; }
        .kpi-card { padding: 12px 14px; }
        .kpi-value { font-size: 18px; }
        .hero-title { font-size: 19px; }
    }
</style>
""", unsafe_allow_html=True)

# 일반 시청자 접속 시 좌측 상단 사이드바 열기 버튼(>) 완전 숨김
if st.query_params.get("mode") != "admin":
    st.markdown(
        "<style>[data-testid='collapsedControl'], [data-testid='stSidebarCollapsedControl'] { display: none !important; }</style>",
        unsafe_allow_html=True
    )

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

# 데이터 저장하기
def save_data(df):
    ws = get_worksheet()
    ws.clear()
    upload_df = df[COLUMNS].fillna("")
    data_to_upload = [COLUMNS] + upload_df.values.tolist()
    ws.update(data_to_upload)

# 오늘 방문자 수 기록 및 불러오기 (두 번째 'visitors' 탭 사용)
def track_and_get_visitors():
    today_str = date.today().strftime("%Y-%m-%d")
    try:
        scopes = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]
        creds_dict = dict(st.secrets["gcp_service_account"])
        creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        client = gspread.authorize(creds)
        v_ws = client.open_by_key(st.secrets["SHEET_ID"]).worksheet("visitors")
        
        records = v_ws.get_all_records()
        v_df = pd.DataFrame(records) if records else pd.DataFrame(columns=["date", "count"])
        if not v_df.empty:
            v_df["date"] = v_df["date"].astype(str)
            v_df["count"] = pd.to_numeric(v_df["count"], errors="coerce").fillna(0).astype(int)

        # 같은 세션(브라우저 탭) 내 새로고침 중복 카운트 방지
        if st.session_state.get("counted_date") != today_str:
            if today_str in v_df["date"].values:
                v_df.loc[v_df["date"] == today_str, "count"] += 1
            else:
                new_v = pd.DataFrame([{"date": today_str, "count": 1}])
                v_df = pd.concat([v_df, new_v], ignore_index=True)
            
            v_ws.clear()
            v_ws.update([["date", "count"]] + v_df[["date", "count"]].values.tolist())
            st.session_state["counted_date"] = today_str

        today_count = int(v_df.loc[v_df["date"] == today_str, "count"].iloc[0])
        total_count = int(v_df["count"].sum())
        return today_count, total_count
    except Exception:
        return 1, 1
    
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
    color = "#FF4D4F" if p_val > 0 else ("#3B82F6" if p_val < 0 else "#94A3B8")
    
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
today_visitors, total_visitors = track_and_get_visitors()

# URL 쿼리 파라미터로 일지 보기 버튼 클릭 감지
selected_date = st.query_params.get("view_date", None)
if selected_date and not df.empty:
    matched = df[df["date"] == selected_date]
    if not matched.empty:
        st.query_params.clear()
        show_journal_dialog(selected_date, matched.iloc[0])

# 지표 계산 (초기 시드 제외, 순수 누적 수익금 기준 2,000만 원 목표)
total_profit = df["profit"].sum() if not df.empty else 0
current_balance = START_CAPITAL + total_profit
progress_pct = min(max((total_profit / TARGET_CAPITAL) * 100, 0.0), 100.0)
remaining_profit = max(TARGET_CAPITAL - total_profit, 0)
total_profit = df["profit"].sum() if not df.empty else 0
current_balance = START_CAPITAL + total_profit
progress_pct = min(max((total_profit / TARGET_CAPITAL) * 100, 0.0), 100.0)
remaining_profit = max(TARGET_CAPITAL - total_profit, 0)

# 당일 손익 계산 (오늘 날짜 기준)
today_str = date.today().strftime("%Y-%m-%d")
today_df = df[df["date"] == today_str] if not df.empty else pd.DataFrame()
today_profit = today_df["profit"].sum() if not today_df.empty else 0
today_color = "#FF6B6B" if today_profit > 0 else ("#60A5FA" if today_profit < 0 else "#F8FAFC")
today_sign = "+" if today_profit > 0 else ""
today_sub = f"{today_str} 기준" if not today_df.empty else "금일 기록 전"

win_days = len(df[df["profit"] > 0]) if not df.empty else 0
loss_days = len(df[df["profit"] < 0]) if not df.empty else 0
win_rate = (win_days / (win_days + loss_days) * 100) if (win_days + loss_days) > 0 else 0

profit_color = "#FF6B6B" if total_profit > 0 else ("#60A5FA" if total_profit < 0 else "#94A3B8")
profit_sign = "+" if total_profit > 0 else ""

# 1. 상단 통일 헤더 배너 (우측 상단 오늘 방문자 수 포함)
st.markdown(
    f'<div class="hero-box">'
    f'  <div>'
    f'    <div class="hero-badge">REAL-TIME TRADING LOG</div>'
    f'    <h1 class="hero-title">200만 → 2,000만 실전 데이트레이딩 일지</h1>'
    f'    <div class="hero-sub">통계와 수급 기반 단기 매매 기록 · 모든 손익과 복기를 투명하게 공개합니다</div>'
    f'  </div>'
    f'  <div style="background:#0B1120; border:1px solid #1E293B; border-radius:10px; padding:10px 16px; text-align:right; min-width:130px;">'
    f'    <div style="font-size:11px; color:#94A3B8; font-weight:600;">👀 오늘 방문자</div>'
    f'    <div style="font-size:20px; font-weight:800; color:#38BDF8; margin-top:2px;">{today_visitors:,}명</div>'
    f'    <div style="font-size:11px; color:#64748B; margin-top:2px;">누적 {total_visitors:,}명</div>'
    f'  </div>'
    f'</div>',
    unsafe_allow_html=True
)

# 2. 커스텀 KPI 4종 카드
st.markdown(
    f'<div class="kpi-grid">'
    f'  <div class="kpi-card">'
    f'    <div class="kpi-label">현재 계좌 잔고</div>'
    f'    <div class="kpi-value">{current_balance:,.0f}원</div>'
    f'    <div class="kpi-delta" style="color:{profit_color};">{profit_sign}{total_profit:,.0f}원 (누적손익)</div>'
    f'  </div>'
    f'  <div class="kpi-card">'
    f'    <div class="kpi-label">당일 손익</div>'
    f'    <div class="kpi-value" style="color:{today_color};">{today_sign}{today_profit:,.0f}원</div>'
    f'    <div class="kpi-delta" style="color:#94A3B8;">{today_sub}</div>'
    f'  </div>'
    f'  <div class="kpi-card">'
    f'    <div class="kpi-label">누적 승률 (일 기준)</div>'
    f'    <div class="kpi-value">{win_rate:.1f}%</div>'
    f'    <div class="kpi-delta" style="color:#CBD5E1;">{win_days}승 {loss_days}패</div>'
    f'  </div>'
    f'  <div class="kpi-card">'
    f'    <div class="kpi-label">목표까지 남은 수익금</div>'
    f'    <div class="kpi-value">{remaining_profit:,.0f}원</div>'
    f'    <div class="kpi-delta" style="color:#FBBF24;">목표 순수익 2,000만 원</div>'
    f'  </div>'
    f'</div>',
    unsafe_allow_html=True
)

# 3. 커스텀 목표 달성 게이지
st.markdown(
    f'<div class="prog-wrap">'
    f'  <div class="prog-header">'
    f'    <span>🎯 200만원으로 2,000만원 챌린지 진행률</span>'
    f'    <span style="color:#FBBF24;">{progress_pct:.2f}% 달성 ({total_profit:,.0f}원 / 20,000,000원)</span>'
    f'  </div>'
    f'  <div class="prog-track">'
    f'    <div class="prog-fill" style="width:{progress_pct:.2f}%;"></div>'
    f'  </div>'
    f'</div>',
    unsafe_allow_html=True
)

# 사이드바: ?mode=admin 으로 접속했을 때만 관리자 메뉴 활성화
if st.query_params.get("mode") == "admin":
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
            st.info("관리자 비밀번호를 입력하세요.")
            
# 4. 월별 선택 및 월간 손익 배너
c_year, c_month, c_summary = st.columns([1, 1, 4])
sel_year = c_year.selectbox("연도", [2026, 2027], index=0)
sel_month = c_month.selectbox("월", list(range(1, 13)), index=datetime.now().month - 1)

month_prefix = f"{sel_year}-{sel_month:02d}"
month_df = df[df["date"].str.startswith(month_prefix)] if not df.empty else pd.DataFrame()
month_profit = month_df["profit"].sum() if not month_df.empty else 0
m_color = "#FF6B6B" if month_profit > 0 else ("#60A5FA" if month_profit < 0 else "#94A3B8")
m_sign = "+" if month_profit > 0 else ""

c_summary.markdown(
    f'<div style="background:#111827; border:1px solid #1E293B; border-radius:10px; padding:12px 16px; margin-top:26px; display:flex; justify-content:space-between; align-items:center;">'
    f'<span style="font-size:14px; font-weight:700; color:#E2E8F0;">🗓️ {sel_year}년 {sel_month}월 손익 합계</span>'
    f'<span style="font-size:17px; font-weight:800; color:{m_color};">{m_sign}{month_profit:,.0f}원</span>'
    f'</div>',
    unsafe_allow_html=True
)

# 5. 통일된 다크 트레이딩 캘린더
cal = calendar.monthcalendar(sel_year, sel_month)
days_kr = ["월", "화", "수", "목", "금", "토", "일"]

profit_map = dict(zip(df["date"], df["profit"])) if not df.empty else {}
note_map = dict(zip(df["date"], df["note"])) if not df.empty else {}
journal_map = dict(zip(df["date"], df["journal"])) if not df.empty else {}
ticker_map = dict(zip(df["date"], df["ticker"])) if not df.empty else {}

calendar_html = (
    '<style>'
    '.cal-wrapper { background-color: #111827; padding: 16px; border-radius: 14px; border: 1px solid #1E293B; margin-top: 8px; }'
    '.cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 8px; width: 100%; }'
    '.cal-header { text-align: center; font-weight: 700; padding: 6px 0; font-size: 13px; color: #94A3B8; }'
    '.cal-cell { border-radius: 10px; padding: 8px; min-height: 98px; display: flex; flex-direction: column; justify-content: space-between; overflow: hidden; }'
    '.cal-day { font-size: 12px; font-weight: 700; color: #F8FAFC; }'
    '.cal-day-empty { font-size: 12px; color: #64748B; }'
    '.cal-profit-pc { font-size: 15px; font-weight: 800; margin-top: 4px; display: block; letter-spacing: -0.3px; }'
    '.cal-profit-mob { display: none; font-size: 11px; font-weight: 800; margin-top: 2px; letter-spacing: -0.5px; }'
    '.cal-note { font-size: 11px; color: #CBD5E1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 3px; }'
    '.cal-btn { display: inline-block; text-align: center; background-color: rgba(255,255,255,0.1); color: #F8FAFC !important; text-decoration: none !important; font-size: 11px; font-weight: 600; padding: 4px 0; border-radius: 6px; margin-top: 6px; border: 1px solid rgba(255,255,255,0.18); transition: 0.2s; }'
    '.cal-btn:hover { background-color: rgba(255,255,255,0.22); border-color: rgba(255,255,255,0.4); }'
    '@media (max-width: 600px) {'
    '  .cal-wrapper { padding: 8px 6px; border-radius: 10px; }'
    '  .cal-grid { gap: 3px; }'
    '  .cal-cell { padding: 4px 2px; min-height: 68px; border-radius: 6px; }'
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
                    bg_color = "rgba(239, 68, 68, 0.16)"
                    border_color = "#EF4444"
                    txt_color = "#F87171"
                elif p < 0:
                    bg_color = "rgba(59, 130, 246, 0.16)"
                    border_color = "#3B82F6"
                    txt_color = "#60A5FA"
                else:
                    bg_color = "#1E293B"
                    border_color = "#475569"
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
                    f'<div class="cal-cell" style="background-color:#0F172A; border:1px solid #1E293B;">'
                    f'<div class="cal-day-empty">{day}</div>'
                    f'</div>'
                )

calendar_html += '</div></div>'
st.markdown(calendar_html, unsafe_allow_html=True)
import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
import calendar
from datetime import datetime, date

# 1. 페이지 기본 설정
st.set_page_config(
    page_title="전직 1조 펀드매니저 출신의 텐베거 챌린지",
    layout="wide"
)

START_CAPITAL = 2_000_000    # 시작 시드 200만 원
TARGET_CAPITAL = 20_000_000  # 목표 금액 2,000만 원
SHEET_NAME = "Trades"        # 구글 시트 하단 탭 이름

# 2. 구글 시트 API 연결 (캐싱으로 속도 최적화)
@st.cache_resource
def get_worksheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(st.secrets["SHEET_ID"]).worksheet(SHEET_NAME)
    return sheet

# 3. 데이터 로드 (60초 캐싱으로 API 호출 한도 방어)
@st.cache_data(ttl=60)
def load_data():
    ws = get_worksheet()
    records = ws.get_all_records()
    cols = ["date", "profit", "summary", "journal", "youtube_url"]
    if not records:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(records)
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    df["date"] = df["date"].astype(str)
    df["profit"] = pd.to_numeric(df["profit"], errors="coerce").fillna(0)
    df["summary"] = df["summary"].astype(str)
    df["journal"] = df["journal"].astype(str)
    df["youtube_url"] = df["youtube_url"].astype(str)
    return df

# 4. 구글 시트에 전체 데이터 덮어쓰기 저장
def save_data_to_gsheet(df):
    ws = get_worksheet()
    df_sorted = df.sort_values("date").reset_index(drop=True)
    header = ["date", "profit", "summary", "journal", "youtube_url"]
    rows = df_sorted[header].values.tolist()
    ws.clear()
    ws.update([header] + rows)
    load_data.clear()  # 캐시 즉시 초기화

df = load_data()

# URL 쿼리 파라미터 확인 (?date=2026-11-30 형태면 상세 매매일지 페이지로 전환)
selected_date = st.query_params.get("date", None)

# ==============================================================================
# 사이드바: 관리자 전용 입력/수정 패널
# ==============================================================================
with st.sidebar:
    st.header("✍️ 관리자 매매 기록 입력")
    admin_pw = st.text_input("관리자 비밀번호", type="password")

    if admin_pw == st.secrets.get("ADMIN_PASSWORD", "1234"):
        default_d = datetime.strptime(selected_date, "%Y-%m-%d").date() if selected_date else date.today()
        input_date = st.date_input("매매일", value=default_d)
        date_str = input_date.strftime("%Y-%m-%d")

        existing = df[df["date"] == date_str]
        def_profit = int(existing["profit"].values[0]) if not existing.empty else 0
        def_summary = existing["summary"].values[0] if not existing.empty else ""
        def_journal = existing["journal"].values[0] if not existing.empty else ""
        def_yt = existing["youtube_url"].values[0] if not existing.empty else ""

        input_profit = st.number_input("당일 실현손익 (원)", value=def_profit, step=10000, format="%d")
        input_summary = st.text_input("캘린더 한줄 요약", value=def_summary, placeholder="예: 알테오젠 5일선 돌파 (+14%)")
        input_yt = st.text_input("유튜브 복기 영상 URL (선택)", value=def_yt, placeholder="https://youtu.be/...")
        input_journal = st.text_area(
            "상세 매매일지 (복기 본문)",
            value=def_journal,
            height=240,
            placeholder="오늘 시장 주도 섹터, 진입 타점 근거, 손절/익절 복기 내용을 작성하세요."
        )

        col_save, col_del = st.columns(2)
        if col_save.button("💾 저장하기", use_container_width=True):
            df_filtered = df[df["date"] != date_str]
            new_row = pd.DataFrame([{
                "date": date_str,
                "profit": input_profit,
                "summary": input_summary,
                "journal": input_journal,
                "youtube_url": input_yt
            }])
            updated_df = pd.concat([df_filtered, new_row], ignore_index=True)
            save_data_to_gsheet(updated_df)
            st.success("구글 시트 저장 완료!")
            st.rerun()

        if not existing.empty and col_del.button("🗑️ 삭제", use_container_width=True):
            updated_df = df[df["date"] != date_str]
            save_data_to_gsheet(updated_df)
            st.warning("기록 삭제 완료!")
            st.rerun()
    else:
        st.info("👀 시청자 열람 모드입니다.\n캘린더에서 '📝 일지 보기'를 누르면 당일 복기 내용을 볼 수 있습니다.")

# ==============================================================================
# 뷰 분기 1: 상세 매매일지 페이지 (?date=YYYY-MM-DD)
# ==============================================================================
if selected_date:
    if st.button("⬅️ 전체 수익 캘린더로 돌아가기"):
        st.query_params.clear()
        st.rerun()

    row = df[df["date"] == selected_date]
    st.title(f"📓 {selected_date} 실전 매매일지")

    if not row.empty:
        p = float(row["profit"].values[0])
        s = row["summary"].values[0]
        j = row["journal"].values[0]
        yt = row["youtube_url"].values[0]

        color = "#ff4b4b" if p > 0 else ("#3b82f6" if p < 0 else "#aaaaaa")
        sign = "+" if p > 0 else ""

        st.markdown(f"""
        <div style="background:rgba(255,255,255,0.04); border-left:5px solid {color}; padding:16px; border-radius:8px; margin-bottom:20px;">
            <div style="font-size:14px; color:#aaa;">당일 실현손익</div>
            <div style="font-size:28px; font-weight:bold; color:{color};">{sign}{p:,.0f}원</div>
            <div style="font-size:16px; color:#eee; margin-top:6px;">📌 핵심 요약: {s if s else '요약 없음'}</div>
        </div>
        """, unsafe_allow_html=True)

        # 유튜브 링크가 등록된 경우 플레이어 자동 임베드
        if yt and yt.strip().startswith("http"):
            st.subheader("🎥 당일 매매 복기 영상")
            st.video(yt.strip())

        st.subheader("📝 상세 복기 및 매매 근거")
        if j.strip():
            st.markdown(j.replace("\n", "  \n"))
        else:
            st.write("작성된 상세 매매일지가 없습니다.")
    else:
        st.warning("해당 날짜에 기록된 매매 내역이 없습니다.")

    st.divider()
    st.caption("※ 본 매매일지는 운영자의 개인적인 매매 기록이며, 특정 종목에 대한 매수·매도 추천이나 투자 자문이 아닙니다.")

# ==============================================================================
# 뷰 분기 2: 메인 화면 (수익 캘린더 + KPI 대시보드)
# ==============================================================================
else:
    st.title("📈 [200만 → 2,000만] 실전 데이트레이딩 수익 캘린더")
    st.caption("전직 1조 원대 주식 펀드매니저 팀 출신 | 리딩X · 후원X · 순수 실전 기록")

    total_profit = df["profit"].sum() if not df.empty else 0
    current_balance = START_CAPITAL + total_profit
    progress = min(max((current_balance - START_CAPITAL) / (TARGET_CAPITAL - START_CAPITAL), 0.0), 1.0)
    win_days = len(df[df["profit"] > 0]) if not df.empty else 0
    loss_days = len(df[df["profit"] < 0]) if not df.empty else 0
    win_rate = (win_days / (win_days + loss_days) * 100) if (win_days + loss_days) > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("현재 계좌 잔고", f"{current_balance:,.0f}원", f"{total_profit:+,.0f}원")
    col2.metric("목표 달성률 (2,000만 원)", f"{(current_balance / TARGET_CAPITAL) * 100:.1f}%")
    col3.metric("누적 승률 (일 기준)", f"{win_rate:.1f}%", f"{win_days}승 {loss_days}패")
    col4.metric("남은 목표 금액", f"{max(TARGET_CAPITAL - current_balance, 0):,.0f}원")

    st.progress(progress)
    st.divider()

    c_year, c_month, _ = st.columns([1, 1, 4])
    sel_year = c_year.selectbox("연도", [2026, 2027], index=0)
    sel_month = c_month.selectbox("월", list(range(1, 13)), index=datetime.now().month - 1)

    month_prefix = f"{sel_year}-{sel_month:02d}"
    month_df = df[df["date"].str.startswith(month_prefix)] if not df.empty else pd.DataFrame()
    month_profit = month_df["profit"].sum() if not month_df.empty else 0
    st.subheader(f"🗓️ {sel_year}년 {sel_month}월 손익 합계: {month_profit:+,.0f}원")

    cal = calendar.monthcalendar(sel_year, sel_month)
    days_kr = ["월", "화", "수", "목", "금", "토", "일"]
    header_cols = st.columns(7)
    for idx, day_name in enumerate(days_kr):
        header_cols[idx].markdown(f"<div style='text-align:center; font-weight:bold; padding:4px;'>{day_name}</div>", unsafe_allow_html=True)

    data_map = df.set_index("date").to_dict("index") if not df.empty else {}

    for week in cal:
        cols = st.columns(7)
        for idx, day in enumerate(week):
            if day == 0:
                cols[idx].markdown("<div style='height:125px;'></div>", unsafe_allow_html=True)
            else:
                d_str = f"{sel_year}-{sel_month:02d}-{day:02d}"
                if d_str in data_map:
                    item = data_map[d_str]
                    p = float(item["profit"])
                    s = item["summary"]

                    bg_color = "rgba(255, 75, 75, 0.16)" if p > 0 else ("rgba(59, 130, 246, 0.16)" if p < 0 else "rgba(128,128,128,0.1)")
                    txt_color = "#ff4b4b" if p > 0 else ("#3b82f6" if p < 0 else "#aaaaaa")
                    sign = "+" if p > 0 else ""

                    cols[idx].markdown(f"""
                    <div style="background:{bg_color}; border:1px solid {txt_color}; border-radius:8px; padding:8px; margin-bottom:4px;">
                        <div style="font-size:12px; color:#ccc;">{day}일</div>
                        <div style="font-size:15px; font-weight:bold; color:{txt_color}; margin:2px 0;">{sign}{p:,.0f}원</div>
                        <div style="font-size:11px; color:#ddd; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{s}</div>
                    </div>
                    """, unsafe_allow_html=True)

                    if cols[idx].button("📝 일지 보기", key=f"btn_{d_str}", use_container_width=True):
                        st.query_params["date"] = d_str
                        st.rerun()
                else:
                    cols[idx].markdown(f"""
                    <div style="background:rgba(255,255,255,0.02); border:1px solid #333; border-radius:8px; padding:8px; height:115px; margin-bottom:8px;">
                        <div style="font-size:12px; color:#666;">{day}일</div>
                    </div>
                    """, unsafe_allow_html=True)
                    

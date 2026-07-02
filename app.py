import sys
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from supabase import create_client, Client
import plotly.express as px  # 🌟 新增：导入 Plotly 图表库

# ==========================================
# 🌟 自动启动拦截器
# ==========================================
if __name__ == "__main__":
    from streamlit.web import cli as stcli
    from streamlit.runtime.scriptrunner import get_script_run_ctx

    if not get_script_run_ctx():
        print("🚀 检测到直接运行，正在为您启动 Streamlit 网页服务...")
        sys.argv = ["streamlit", "run", __file__]
        sys.exit(stcli.main())

# ==========================================
# 0. 页面基础配置 (设置为宽屏模式，让图表更好看)
# ==========================================
st.set_page_config(page_title="SubTracker 订阅管家", page_icon="📱", layout="wide")

# ==========================================
# 1. 数据库连接与初始化
# ==========================================
if "SUPABASE_URL" not in st.secrets or "SUPABASE_KEY" not in st.secrets:
    st.error("⚠️ 未检测到数据库配置！")
    st.info("请在项目目录下新建 `.streamlit/secrets.toml` 文件，并配置 `SUPABASE_URL` 和 `SUPABASE_KEY`。")
    st.stop()


@st.cache_resource
def init_connection() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


supabase = init_connection()


@st.cache_data(ttl=2)
def load_data():
    try:
        response = supabase.table('subscriptions').select('*').execute()
        df = pd.DataFrame(response.data)
        if df.empty:
            return pd.DataFrame(columns=['id', 'app_name', 'amount', 'cycle', 'next_date'])
        return df
    except Exception as e:
        st.error(f"❌ 数据库连接失败或表结构错误: {e}")
        st.stop()


df = load_data()
if df is None:
    df = pd.DataFrame(columns=['id', 'app_name', 'amount', 'cycle', 'next_date'])


# ==========================================
# 2. 核心业务逻辑计算引擎
# ==========================================
def calculate_metrics(data):
    monthly_total, yearly_total = 0, 0
    if not data.empty:
        for _, row in data.iterrows():
            amt = float(row['amount'])
            if row['cycle'] == '每月':
                monthly_total += amt
                yearly_total += amt * 12
            elif row['cycle'] == '每年':
                monthly_total += amt / 12
                yearly_total += amt
    return monthly_total, yearly_total


# 🌟 新增功能：计算统一的“月均等值”，用于公平地画饼图
def get_monthly_equivalent(row):
    amt = float(row['amount'])
    return amt if row['cycle'] == '每月' else amt / 12


today = datetime.now().date()
fifteen_days_later = today + timedelta(days=15)

if not df.empty:
    df['next_date'] = pd.to_datetime(df['next_date']).dt.date
    monthly_est, yearly_est = calculate_metrics(df)

    # 为数据表新增一列“月均支出”
    df['monthly_equivalent'] = df.apply(get_monthly_equivalent, axis=1)

    upcoming_df = df[(df['next_date'] >= today) & (df['next_date'] <= fifteen_days_later)].copy()
    if not upcoming_df.empty:
        upcoming_df['倒计时(天)'] = (upcoming_df['next_date'] - today).apply(lambda x: x.days)
        upcoming_df = upcoming_df.sort_values('倒计时(天)')
else:
    monthly_est, yearly_est = 0.0, 0.0
    upcoming_df = pd.DataFrame()

# ==========================================
# 3. 前端 UI 渲染
# ==========================================
st.title("📱 SubTracker 订阅管家 (云端版)")
tab1, tab2, tab3 = st.tabs(["📊 看板概览", "🎬 管理我的订阅", "⚙️ 设置"])

# --- Tab 1: 看板 (全新可视化排版) ---
with tab1:
    # 顶部核心指标区
    col_m1, col_m2, col_m3 = st.columns(3)
    with col_m1:
        st.metric(label="💰 本月预估支出", value=f"¥ {monthly_est:,.2f}")
    with col_m2:
        st.metric(label="📅 年度总额估算", value=f"¥ {yearly_est:,.2f}")
    with col_m3:
        st.metric(label="📦 当前订阅数量", value=f"{len(df)} 个")

    st.divider()

    # 🌟 主视觉区：左侧图表，右侧扣款提醒
    col_chart, col_upcoming = st.columns([1.2, 1])  # 1.2 : 1 的比例

    with col_chart:
        st.markdown("#### 🍩 每月各项支出占比")
        if not df.empty:
            # 渲染一个高级的环形图 (Donut Chart)
            fig = px.pie(
                df,
                values='monthly_equivalent',
                names='app_name',
                hole=0.4,  # 中间挖空变成环形
                color_discrete_sequence=px.colors.qualitative.Pastel  # 使用好看的马卡龙色系
            )
            fig.update_traces(textposition='inside', textinfo='percent+label')
            fig.update_layout(margin=dict(t=0, b=0, l=0, r=0))  # 减少图表白边
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("暂无数据，添加订阅后生成图表。")

    with col_upcoming:
        st.markdown("#### ⏳ 即将扣款 (未来 15 天)")
        if upcoming_df.empty:
            st.success("🎉 太棒了！未来 15 天内没有任何扣费项目。")
        else:
            display_upcoming = upcoming_df[['app_name', 'amount', 'next_date', '倒计时(天)']].rename(
                columns={'app_name': '应用', 'amount': '金额(¥)', 'next_date': '扣款日'}
            )
            st.dataframe(display_upcoming, width="stretch", hide_index=True)

# --- Tab 2: 订阅管理 (保持不变) ---
with tab2:
    st.markdown("#### 📋 当前订阅列表")

    if not df.empty:
        display_df = df[['app_name', 'amount', 'cycle', 'next_date']].rename(
            columns={'app_name': '应用名称', 'amount': '金额(¥)', 'cycle': '扣费周期', 'next_date': '下次扣费日'}
        )
        st.dataframe(display_df, width="stretch", hide_index=True)
    else:
        st.caption("暂无数据，请在下方添加。")

    st.divider()
    st.markdown("#### ➕ 新增订阅")

    if "form_reset" not in st.session_state:
        st.session_state.form_reset = 0

    add_col1, add_col2, add_col3, add_col4 = st.columns([2, 1.5, 1.5, 2])
    with add_col1:
        new_name = st.text_input("应用名称*", placeholder="如：Spotify", key=f"name_{st.session_state.form_reset}")
    with add_col2:
        new_amt = st.number_input("金额(¥)*", min_value=0.0, format="%.2f", step=10.0,
                                  key=f"amt_{st.session_state.form_reset}")
    with add_col3:
        new_cycle = st.selectbox("扣费周期*", ["每月", "每年"], key=f"cycle_{st.session_state.form_reset}")
    with add_col4:
        new_date = st.date_input("下次扣费日*", value=today, key=f"date_{st.session_state.form_reset}")

    if st.button("✅ 确认添加", width="stretch"):
        if new_name.strip() == "":
            st.error("⚠️ 提交失败：应用名称不能为空！")
        elif new_amt <= 0:
            st.error("⚠️ 提交失败：金额必须大于 0！")
        else:
            new_record = {"app_name": new_name.strip(), "amount": new_amt, "cycle": new_cycle,
                          "next_date": str(new_date)}
            supabase.table('subscriptions').insert(new_record).execute()
            st.session_state.form_reset += 1
            st.cache_data.clear()
            st.rerun()

    st.divider()
    st.markdown("#### 🗑️ 取消并删除订阅")

    if not df.empty:
        options_dict = {f"{row['app_name']} (¥{row['amount']} {row['cycle']})": row['id'] for _, row in df.iterrows()}
        del_col1, del_col2 = st.columns([3, 1])
        with del_col1:
            selected_option = st.selectbox("请选择不再续费的订阅项：", ["请选择..."] + list(options_dict.keys()))
        with del_col2:
            st.markdown("<div style='margin-top: 28px;'></div>", unsafe_allow_html=True)
            if st.button("🚨 确认删除", width="stretch", type="primary"):
                if selected_option != "请选择...":
                    record_id = options_dict[selected_option]
                    supabase.table('subscriptions').delete().eq('id', record_id).execute()
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.warning("👈 请先在左侧选择要删除的项目")
    else:
        st.caption("云端订阅列表空空如也，无需删除。")

# --- Tab 3: 设置 (保持不变) ---
with tab3:
    st.markdown("#### 🎨 数据导出")
    st.markdown("将云端的订阅清单导出为 Excel/CSV 格式，方便对账。")
    if not df.empty:
        export_df = df.drop(columns=['id', 'monthly_equivalent']).rename(
            columns={'app_name': '应用名称', 'amount': '金额(¥)', 'cycle': '扣费周期', 'next_date': '下次扣费日'}
        )
        csv_data = export_df.to_csv(index=False).encode('utf-8')
        st.download_button("📥 下载我的云端数据 (CSV)", data=csv_data, file_name='my_cloud_subscriptions.csv',
                           mime='text/csv')
    else:
        st.caption("暂无数据可导出。")
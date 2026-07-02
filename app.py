import streamlit as st
import pandas as pd
from datetime import datetime, timedelta

# ==========================================
# 0. 页面基础配置
# ==========================================
st.set_page_config(page_title="SubTracker 订阅管家", page_icon="📱", layout="centered")

# ==========================================
# 1. 初始化持久化数据
# ==========================================
if 'subs_data' not in st.session_state:
    st.session_state.subs_data = pd.DataFrame([
        {"应用": "Netflix", "金额(¥)": 98.0, "周期": "每月", "下次扣费日": datetime.now().date() + timedelta(days=3)},
        {"应用": "iCloud+", "金额(¥)": 21.0, "周期": "每月", "下次扣费日": datetime.now().date() + timedelta(days=5)},
        {"应用": "ChatGPT Plus", "金额(¥)": 145.0, "周期": "每月",
         "下次扣费日": datetime.now().date() + timedelta(days=20)},
        {"应用": "Apple One", "金额(¥)": 228.0, "周期": "每年",
         "下次扣费日": datetime.now().date() + timedelta(days=100)}
    ])


# 用于清空输入框的回调函数
def clear_add_inputs():
    st.session_state.add_name = ""
    st.session_state.add_amt = 0.0


df = st.session_state.subs_data.copy()


# ==========================================
# 2. 核心业务逻辑计算引擎
# ==========================================
def calculate_metrics(data):
    monthly_total, yearly_total = 0, 0
    if not data.empty:
        for _, row in data.iterrows():
            amt = float(row['金额(¥)'])
            if row['周期'] == '每月':
                monthly_total += amt
                yearly_total += amt * 12
            elif row['周期'] == '每年':
                monthly_total += amt / 12
                yearly_total += amt
    return monthly_total, yearly_total


today = datetime.now().date()
fifteen_days_later = today + timedelta(days=15)

df['下次扣费日'] = pd.to_datetime(df['下次扣费日']).dt.date
monthly_est, yearly_est = calculate_metrics(df)

upcoming_df = df[(df['下次扣费日'] >= today) & (df['下次扣费日'] <= fifteen_days_later)].copy()
if not upcoming_df.empty:
    upcoming_df['倒计时(天)'] = (upcoming_df['下次扣费日'] - today).apply(lambda x: x.days)
    upcoming_df = upcoming_df.sort_values('倒计时(天)')

# ==========================================
# 3. 前端 UI 渲染
# ==========================================
st.title("📱 SubTracker 订阅管家")
tab1, tab2, tab3 = st.tabs(["📊 看板概览", "🎬 管理我的订阅", "⚙️ 设置"])

# --- Tab 1: 看板 ---
with tab1:
    st.markdown("### 💰 本月预估支出")
    st.title(f"¥ {monthly_est:,.2f}")

    col1, col2 = st.columns(2)
    with col1:
        st.metric(label="年度总额估算", value=f"¥ {yearly_est:,.2f}")
    with col2:
        st.metric(label="当前订阅数量", value=f"{len(df)} 个")

    st.divider()
    st.markdown("#### ⏳ 即将扣款 (未来 15 天)")
    if upcoming_df.empty:
        st.success("🎉 太棒了！未来 15 天内没有任何扣费项目。")
    else:
        st.dataframe(upcoming_df, use_container_width=True, hide_index=True)

# --- Tab 2: 订阅管理 ---
with tab2:
    st.markdown("#### 📋 订阅列表")
    st.info("💡 提示：你可以直接在表格内双击微调金额或日期。")

    edited_df = st.data_editor(
        df,
        num_rows="fixed",
        use_container_width=True,
        column_config={
            "周期": st.column_config.SelectboxColumn("扣费周期", options=["每月", "每年"], required=True),
            "金额(¥)": st.column_config.NumberColumn("金额(¥)", min_value=0.0, format="%.2f", required=True),
            "下次扣费日": st.column_config.DateColumn("下次扣费日", format="YYYY-MM-DD", required=True)
        }
    )
    st.session_state.subs_data = edited_df

    st.divider()

    # ----------------------------------------
    # 🔥 核心修正：放弃 st.form，使用无嵌套风险的独立组件
    # ----------------------------------------
    st.markdown("#### ➕ 新增订阅")

    # 初始化输入框状态（防止报错）
    if "add_name" not in st.session_state:
        st.session_state.add_name = ""
    if "add_amt" not in st.session_state:
        st.session_state.add_amt = 0.0

    add_col1, add_col2, add_col3, add_col4 = st.columns([2, 1.5, 1.5, 2])

    with add_col1:
        new_name = st.text_input("应用名称*", placeholder="如：Spotify", key="add_name")
    with add_col2:
        new_amt = st.number_input("金额(¥)*", min_value=0.0, format="%.2f", step=10.0, key="add_amt")
    with add_col3:
        new_cycle = st.selectbox("扣费周期*", ["每月", "每年"], key="add_cycle")
    with add_col4:
        new_date = st.date_input("下次扣费日*", value=today, key="add_date")

    if st.button("✅ 确认添加", use_container_width=True):
        if new_name.strip() == "":
            st.error("⚠️ 提交失败：应用名称不能为空！")
        elif new_amt <= 0:
            st.error("⚠️ 提交失败：金额必须大于 0！")
        else:
            new_row = pd.DataFrame([{
                "应用": new_name.strip(),
                "金额(¥)": new_amt,
                "周期": new_cycle,
                "下次扣费日": new_date
            }])
            st.session_state.subs_data = pd.concat([st.session_state.subs_data, new_row], ignore_index=True)
            # 添加成功后清理输入框状态，并刷新页面
            clear_add_inputs()
            st.rerun()

    st.divider()

    # ----------------------------------------
    # 删除功能区
    # ----------------------------------------
    st.markdown("#### 🗑️ 取消并删除订阅")
    app_list = edited_df["应用"].tolist()

    if len(app_list) > 0:
        options_dict = {f"[{i + 1}] {app_name}": i for i, app_name in enumerate(app_list)}
        del_col1, del_col2 = st.columns([3, 1])

        with del_col1:
            selected_option = st.selectbox("请选择不再续费的订阅项：", ["请选择..."] + list(options_dict.keys()))

        with del_col2:
            st.markdown("<div style='margin-top: 28px;'></div>", unsafe_allow_html=True)
            if st.button("🚨 确认删除", use_container_width=True, type="primary"):
                if selected_option != "请选择...":
                    index_to_delete = options_dict[selected_option]
                    st.session_state.subs_data = st.session_state.subs_data.drop(
                        st.session_state.subs_data.index[index_to_delete]).reset_index(drop=True)
                    st.rerun()
                else:
                    st.warning("👈 请先在左侧选择要删除的项目")
    else:
        st.caption("你的订阅列表空空如也，无需删除。")

# --- Tab 3: 设置 ---
with tab3:
    st.markdown("#### 🎨 数据导出")
    st.markdown("将当前的订阅清单导出为 Excel/CSV 格式，方便对账。")
    csv_data = df.to_csv(index=False).encode('utf-8')
    st.download_button("📥 下载我的订阅数据 (CSV)", data=csv_data, file_name='my_subscriptions.csv', mime='text/csv')

# ==========================================
# 🌟 自动启动拦截器
# ==========================================
if __name__ == "__main__":
    import sys
    from streamlit.web import cli as stcli
    from streamlit.runtime.scriptrunner import get_script_run_ctx

    if not get_script_run_ctx():
        print("🚀 检测到直接运行，正在为您启动 Streamlit 网页服务...")
        sys.argv = ["streamlit", "run", __file__]
        sys.exit(stcli.main())
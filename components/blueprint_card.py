import streamlit as st

def render_blueprint_card(bp, lang):
    labels = {
        "简体中文": ["角色", "目标用户", "使命", "输入", "输出", "风险等级", "人工确认"],
        "繁體中文": ["角色", "目標使用者", "使命", "輸入", "輸出", "風險等級", "人工確認"],
        "日本語": ["役割", "対象", "使命", "入力", "出力", "リスク", "人間の確認"],
    }.get(lang, ["Role", "Target user", "Mission", "Input", "Output", "Risk level", "Human confirmation"])
    st.subheader(bp["agent_name"])
    for label, field in zip(labels, ("role_description", "target_user", "core_mission",
                                      "input_needed", "output_format", "risk_level", "human_confirmation")):
        st.caption(label)
        st.text(bp[field])

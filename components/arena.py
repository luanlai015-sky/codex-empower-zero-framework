import streamlit as st
from core.generator import create_client
from core.governance import slots as prompt_slots
def render_arena(api_key: str, system_prompt: str, agent_name: str, lang: str, base_url: str, available_models: list):
    t = {
        "English": {"title": "A/B Model Arena", "info": "Test how different models interpret your System Prompt with sequential requests.", "msg": "Send a message to both models:", "btn": "Fight! 🥊", "err": "Please set your API Key.", "fill": "💡 Fill template variables first:"},
        "简体中文": {"title": "大模型 A/B 竞技场", "info": "同一套提示词，分别发送给两个不同的模型，看看谁更聪明！", "msg": "给两个模型发送相同的指令：", "btn": "开始对决 🥊", "err": "请先配置 API Key。", "fill": "💡 请先填写动态插槽："},
        "繁體中文": {"title": "大模型 A/B 競技場", "info": "同一套提示詞，分別發送給兩個不同的模型，看看誰更聰明！", "msg": "給兩個模型發送相同的指令：", "btn": "開始對決 🥊", "err": "請先配置 API Key。", "fill": "💡 請先填寫動態插槽："},
        "日本語": {"title": "A/B アリーナ", "info": "同じプロンプトを異なるモデルに送信し、結果を比較します。", "msg": "両方のモデルにメッセージを送信：", "btn": "対決 🥊", "err": "API Keyを設定してください。", "fill": "💡 変数を入力してください："}
    }.get(lang, {"title": "A/B Model Arena", "info": "Test models.", "msg": "Message:", "btn": "Fight! 🥊", "err": "API Key missing.", "fill": "Fill variables:"})

    st.markdown(f"### ⚖️ {t['title']}")
    st.info(t['info'])

    # Handle variables for Arena too
    slots = prompt_slots(system_prompt)
    filled_prompt = system_prompt

    if slots:
        st.markdown(f"**{t['fill']}**")
        cols = st.columns(len(slots) if len(slots) <= 3 else 3)
        slot_values = {}
        for i, slot in enumerate(slots):
            with cols[i % 3]:
                slot_values[slot] = st.text_input(slot, key=f"arena_slot_{slot}_{agent_name}")

        for slot, val in slot_values.items():
            if val.strip():
                filled_prompt = filled_prompt.replace(f"{{{{{slot}}}}}", val)
            else:
                filled_prompt = filled_prompt.replace(f"{{{{{slot}}}}}", f"[{slot}]")

    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        model_a = st.selectbox("Model A (Red Corner)", available_models, index=0, key="model_a")
    with col2:
        model_b = st.selectbox("Model B (Blue Corner)", available_models, index=min(1, len(available_models)-1), key="model_b")

    user_msg = st.text_area(t['msg'], height=100)

    if st.button(t['btn'], type="primary", use_container_width=True):
        if not api_key:
            st.error(t['err'])
            return
        if not user_msg.strip():
            return

        client = create_client(api_key, base_url)
        c1, c2 = st.columns(2)

        with c1:
            st.subheader(model_a)
            with st.spinner("Generating..."):
                try:
                    res_a = client.chat.completions.create(
                        model=model_a,
                        messages=[{"role": "system", "content": filled_prompt}, {"role": "user", "content": user_msg}]
                    )
                    st.success(res_a.choices[0].message.content)
                except Exception as e:
                    st.error(f"Request failed: {type(e).__name__}")
        with c2:
            st.subheader(model_b)
            with st.spinner("Generating..."):
                try:
                    res_b = client.chat.completions.create(
                        model=model_b,
                        messages=[{"role": "system", "content": filled_prompt}, {"role": "user", "content": user_msg}]
                    )
                    st.info(res_b.choices[0].message.content)
                except Exception as e:
                    st.error(f"Request failed: {type(e).__name__}")
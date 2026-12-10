"""
Insulin Pump Simulator (Python + Streamlit)
-------------------------------------------
Models a CGM-linked insulin pump with the features found on real devices
(e.g. Tandem t:slim X2, Medtronic MiniMed 780G, Omnipod 5):

INPUTS  : CGM glucose reading, carbs entered, pump settings (target, ICR, ISF,
          max bolus, max basal, alert thresholds), user commands
          (bolus, extended bolus, temp basal, suspend/resume).
OUTPUTS : basal insulin delivery, bolus delivery, insulin on board (IOB),
          glucose display + trend arrow, history graph, alarms and alerts.
SAFETY  : bolus limits, low-glucose suspend, predictive suspend, occlusion
          detection, reservoir/battery monitoring, sensor-loss detection,
          maximum daily insulin limit.

Run locally:   streamlit run app.py
"""

import random
from datetime import datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Insulin Pump Simulator", page_icon="💉", layout="wide")

STEP_MIN = 5  # one simulation step = 5 minutes (CGM reading interval)

# --------------------------------------------------------------------------
# Alarm catalogue: severity, icon, message and what the user must do
# --------------------------------------------------------------------------
ALARMS = {
    "URGENT_LOW": ("critical", "🔴", "Urgent low glucose",
                   "Take 15–20 g fast-acting sugar now. Recheck in 15 min. Insulin is suspended."),
    "OCCLUSION": ("critical", "🚫", "Occlusion detected – insulin is NOT being delivered",
                  "Change the infusion set and tubing. Check glucose; high glucose and ketones can develop fast."),
    "EMPTY_RESERVOIR": ("critical", "🧪", "Reservoir empty – delivery stopped",
                        "Refill the reservoir immediately or use a backup insulin pen."),
    "BATTERY_DEAD": ("critical", "🪫", "Battery depleted – pump stopped",
                     "Charge or replace the battery now. Use backup insulin if needed."),
    "LOW": ("warning", "🟠", "Low glucose",
            "Eat fast-acting carbs. Pump has suspended basal insulin."),
    "HIGH": ("warning", "🟡", "High glucose",
             "Check for occlusion, consider a correction bolus, test ketones if above 250 mg/dL."),
    "RAPID_FALL": ("warning", "📉", "Glucose falling fast",
                   "Watch closely; a low may follow. Avoid more insulin."),
    "LOW_RESERVOIR": ("warning", "🧪", "Low reservoir (under 20 U)",
                      "Plan to refill soon."),
    "LOW_BATTERY": ("warning", "🔋", "Low battery (under 20%)",
                    "Charge the pump soon."),
    "SENSOR_LOST": ("warning", "📡", "CGM signal lost",
                    "Automatic adjustments are paused. Use a fingerstick meter."),
    "MAX_DAILY": ("warning", "⛔", "Maximum daily insulin reached",
                  "No more bolus allowed today. Contact your doctor if glucose stays high."),
    "SUSPENDED": ("info", "⏸️", "Insulin delivery suspended", "Resume when it is safe."),
}
SEVERITY_ORDER = {"critical": 0, "warning": 1, "info": 2}


# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------
def init_state():
    s = st.session_state
    s.time = datetime.now().replace(second=0, microsecond=0)
    s.bg = 120.0
    s.history = []
    t = s.time - timedelta(minutes=STEP_MIN * 36)
    for k in range(36):
        s.history.append({"time": t + timedelta(minutes=STEP_MIN * k),
                          "glucose": round(120 + 18 * (k % 12) / 12)})
    s.iob = 0.0           # insulin on board (U)
    s.cob = 0.0           # carbs on board (g)
    s.reservoir = 200.0   # units
    s.battery = 85.0      # %
    s.suspended = False
    s.manual_suspend = False
    s.temp_basal = None   # {"pct": int, "until": datetime}
    s.extended = None     # {"per_step": float, "steps": int}
    s.exercise_steps = 0
    s.occlusion = False
    s.sensor_ok = True
    s.daily_total = 0.0
    s.boluses = []
    s.log = []
    s.active = set()


if "time" not in st.session_state:
    init_state()
S = st.session_state

# Settings (sidebar inputs)
with st.sidebar:
    st.header("⚙️ Pump settings")
    target = st.number_input("🎯 Target glucose (mg/dL)", 80, 150, 110)
    icr = st.number_input("🍞 Insulin-to-carb ratio (g per U)", 3, 30, 10)
    isf = st.number_input("📏 Correction factor (mg/dL per U)", 10, 150, 40)
    basal_rate = st.number_input("⏱️ Basal rate (U/hr)", 0.1, 3.0, 0.8, 0.05)
    max_bolus = st.number_input("🛑 Max single bolus (U)", 1.0, 25.0, 10.0, 0.5)
    max_daily = st.number_input("⛔ Max daily insulin (U)", 10.0, 100.0, 50.0, 1.0)
    low_th = st.number_input("🔻 Low alert (mg/dL)", 60, 90, 70)
    high_th = st.number_input("🔺 High alert (mg/dL)", 160, 300, 250)
    auto_mode = st.toggle("🤖 Automatic low-glucose suspend", value=True)
    st.caption("All values are for simulation and education only.")


def log(kind, text, sev="info", icon="ℹ️"):
    S.log.insert(0, {"Time": S.time.strftime("%H:%M"), "": icon, "Severity": sev.title(),
                     "Event": text, "Type": kind})
    S.log = S.log[:60]


def deliver(units):
    """Deliver insulin if safe. Returns units actually delivered."""
    if S.occlusion or S.reservoir <= 0 or S.battery <= 0 or S.suspended:
        return 0.0
    units = min(units, S.reservoir)
    S.reservoir -= units
    S.iob += units
    S.daily_total += units
    return units


def current_basal():
    if S.suspended:
        return 0.0
    if S.temp_basal and S.time < S.temp_basal["until"]:
        return basal_rate * S.temp_basal["pct"] / 100
    S.temp_basal = None
    return basal_rate


def trend():
    h = [p["glucose"] for p in S.history[-4:]]
    d = h[-1] - h[0]
    if d > 30: return "⬆️⬆️", d
    if d > 15: return "⬆️", d
    if d > 6: return "↗️", d
    if d < -30: return "⬇️⬇️", d
    if d < -15: return "⬇️", d
    if d < -6: return "↘️", d
    return "➡️", d


# --------------------------------------------------------------------------
# Simulation step (5 minutes)
# --------------------------------------------------------------------------
def step():
    S.time += timedelta(minutes=STEP_MIN)
    if S.time.hour == 0 and S.time.minute < STEP_MIN:
        S.daily_total = 0.0

    # Body model: carbs raise glucose, active insulin lowers it
    absorbed = min(S.cob, 5.0)
    S.cob -= absorbed
    S.bg += absorbed * isf / icr
    acting = min(S.iob, S.iob * 0.05 + 0.02)
    S.iob -= acting
    S.bg -= acting * isf
    rate = current_basal()
    S.bg += (1 - rate / basal_rate) * 2.0          # less basal than needed -> rise
    if S.exercise_steps:
        S.bg -= 3.0
        S.exercise_steps -= 1
    S.bg += random.uniform(-3, 3)
    S.bg = max(39, min(400, S.bg))

    # Pump outputs
    deliver(rate / 60 * STEP_MIN)
    if S.extended:
        deliver(S.extended["per_step"])
        S.extended["steps"] -= 1
        if S.extended["steps"] <= 0:
            S.extended = None
            log("BOLUS", "Extended bolus finished", "info", "💉")
    S.battery = max(0.0, S.battery - 0.15)

    reading = round(S.bg) if S.sensor_ok else None
    S.history.append({"time": S.time, "glucose": reading if reading else S.history[-1]["glucose"]})
    S.history = S.history[-288:]  # 24 h

    # Predictive low-glucose suspend (like Basal-IQ / SmartGuard)
    if auto_mode and S.sensor_ok and not S.manual_suspend:
        _, d = trend()
        predicted = S.bg + d * 2  # ~30 min ahead
        if (S.bg < low_th or predicted < low_th) and not S.suspended:
            S.suspended = True
            log("SUSPEND", f"Auto-suspend: glucose {round(S.bg)}, predicted {round(predicted)}", "warning", "⏸️")
        elif S.suspended and S.bg > low_th + 20 and d >= 0:
            S.suspended = False
            log("RESUME", "Basal insulin resumed automatically", "info", "▶️")
    check_alarms()


def check_alarms():
    now = set()
    if S.sensor_ok:
        if S.bg < 55: now.add("URGENT_LOW")
        elif S.bg < low_th: now.add("LOW")
        if S.bg > high_th: now.add("HIGH")
        if trend()[1] < -20: now.add("RAPID_FALL")
    else:
        now.add("SENSOR_LOST")
    if S.occlusion: now.add("OCCLUSION")
    if S.reservoir <= 0: now.add("EMPTY_RESERVOIR")
    elif S.reservoir < 20: now.add("LOW_RESERVOIR")
    if S.battery <= 0: now.add("BATTERY_DEAD")
    elif S.battery < 20: now.add("LOW_BATTERY")
    if S.daily_total >= max_daily: now.add("MAX_DAILY")
    if S.suspended: now.add("SUSPENDED")
    for code in now - S.active:  # log only new alarms
        sev, icon, title, _ = ALARMS[code]
        log(code, title, sev, icon)
    S.active = now


check_alarms()

# --------------------------------------------------------------------------
# Display: header + active alarms
# --------------------------------------------------------------------------
st.title("💉 Insulin Pump Simulator")
st.caption(f"🕒 Pump time: {S.time.strftime('%a %d %b, %H:%M')}  ·  One step = {STEP_MIN} minutes")

for code in sorted(S.active, key=lambda c: SEVERITY_ORDER[ALARMS[c][0]]):
    sev, icon, title, action = ALARMS[code]
    box = {"critical": st.error, "warning": st.warning, "info": st.info}[sev]
    box(f"{icon} **{title}** — {action}")

arrow, delta = trend()
glucose_txt = f"{round(S.bg)} {arrow}" if S.sensor_ok else "--- 📡"
status = "Normal" if low_th <= S.bg <= 180 else ("LOW" if S.bg < low_th else "HIGH")
c = st.columns(6)
c[0].metric("🩸 Glucose (mg/dL)", glucose_txt, f"{delta:+.0f} / 15 min" if S.sensor_ok else None,
            delta_color="off")
c[1].metric("💉 Insulin on board", f"{S.iob:.2f} U")
c[2].metric("⏱️ Basal now", f"{current_basal():.2f} U/hr", "Suspended" if S.suspended else
            (f"Temp {S.temp_basal['pct']}%" if S.temp_basal else "Scheduled"), delta_color="off")
c[3].metric("🧪 Reservoir", f"{S.reservoir:.1f} U")
c[4].metric("🔋 Battery", f"{S.battery:.0f}%")
c[5].metric("📊 Today's insulin", f"{S.daily_total:.1f} U", f"limit {max_daily:.0f} U", delta_color="off")
st.progress(min(S.reservoir / 200, 1.0), text=f"Reservoir {S.reservoir:.0f}/200 U")

home, bolus, basal_tab, hist, alarms, sim = st.tabs(
    ["🏠 Home", "💉 Bolus", "⏱️ Basal", "📈 History", "🚨 Alarms", "🧪 Simulate"])

with home:
    df = pd.DataFrame(S.history[-36:])
    band = alt.Chart(pd.DataFrame({"lo": [low_th], "hi": [180]})).mark_rect(
        opacity=0.15, color="#2BB673").encode(y="lo:Q", y2="hi:Q")
    line = alt.Chart(df).mark_line(color="#3FB8E8", point=True).encode(
        x=alt.X("time:T", title="Time"),
        y=alt.Y("glucose:Q", title="Glucose (mg/dL)", scale=alt.Scale(domain=[40, 350])),
        tooltip=["time:T", "glucose:Q"])
    st.altair_chart(band + line, use_container_width=True)
    st.write(f"**Status:** {status}  ·  **Target range:** {low_th}–180 mg/dL  ·  "
             f"**Carbs on board:** {S.cob:.0f} g")

with bolus:
    st.subheader("🧮 Bolus calculator")
    carbs = st.number_input("🍽️ Carbs to eat (g)", 0, 250, 45, 5)
    food = carbs / icr
    correction = max(0.0, (S.bg - target) / isf)
    suggested = max(0.0, food + correction - S.iob)
    suggested = round(min(suggested, max_bolus) * 20) / 20
    st.table(pd.DataFrame({
        "Part": ["Food bolus", "Correction", "Minus insulin on board", "Suggested dose"],
        "Calculation": [f"{carbs} g ÷ {icr}", f"({round(S.bg)} − {target}) ÷ {isf}", "", f"capped at {max_bolus} U"],
        "Units": [f"{food:.2f}", f"{correction:.2f}", f"−{S.iob:.2f}", f"{suggested:.2f}"]}))
    dose = st.number_input("💉 Dose to deliver (U)", 0.0, float(max_bolus), float(suggested), 0.05)
    kind = st.radio("Bolus type", ["Normal (now)", "Extended (over 2 hours)"], horizontal=True)

    blocked = None
    if S.bg < low_th: blocked = "🔴 Glucose is low. Bolus blocked for safety."
    elif S.occlusion: blocked = "🚫 Occlusion – fix the infusion set first."
    elif S.daily_total + dose > max_daily: blocked = "⛔ This dose would exceed the daily limit."
    elif dose > S.reservoir: blocked = "🧪 Not enough insulin in the reservoir."
    elif S.battery <= 0: blocked = "🪫 Battery is empty."
    if blocked:
        st.error(blocked)
    if st.button("✅ Deliver bolus", type="primary", disabled=bool(blocked) or dose <= 0):
        S.cob += carbs
        if kind.startswith("Normal"):
            was = S.suspended
            S.suspended = False
            got = deliver(dose)
            S.suspended = was
        else:
            S.extended = {"per_step": dose / 24, "steps": 24}
            got = dose
        S.boluses.append({"Time": S.time.strftime("%H:%M"), "Units": round(got, 2),
                          "Carbs (g)": carbs, "Type": kind.split()[0]})
        log("BOLUS", f"{kind.split()[0]} bolus {got:.2f} U for {carbs} g carbs", "info", "💉")
        st.rerun()
    if S.boluses:
        st.caption("Recent boluses")
        st.dataframe(pd.DataFrame(S.boluses[::-1][:10]), hide_index=True, use_container_width=True)

with basal_tab:
    st.subheader("⏱️ Temporary basal & suspend")
    pct = st.slider("Temp basal (% of normal)", 0, 200, 50, 10)
    hours = st.select_slider("Duration (hours)", [0.5, 1, 2, 3, 4, 6, 8], 2)
    col1, col2 = st.columns(2)
    if col1.button("▶️ Start temp basal"):
        S.temp_basal = {"pct": pct, "until": S.time + timedelta(hours=hours)}
        log("TEMP", f"Temp basal {pct}% for {hours} h", "info", "⏱️")
        st.rerun()
    if col2.button("⏸️ Resume delivery" if S.suspended else "⏸️ Suspend delivery"):
        S.suspended = not S.suspended
        S.manual_suspend = S.suspended
        log("SUSPEND", "Delivery resumed by user" if not S.suspended else "Delivery suspended by user",
            "info", "▶️" if not S.suspended else "⏸️")
        st.rerun()

with hist:
    df = pd.DataFrame(S.history)
    vals = df["glucose"]
    a, b, c3, d = st.columns(4)
    a.metric("🎯 Time in range", f"{((vals >= low_th) & (vals <= 180)).mean() * 100:.0f}%")
    b.metric("🔻 Time low", f"{(vals < low_th).mean() * 100:.0f}%")
    c3.metric("🔺 Time high", f"{(vals > 180).mean() * 100:.0f}%")
    d.metric("📊 Average", f"{vals.mean():.0f} mg/dL")
    st.line_chart(df.set_index("time")["glucose"], color="#3FB8E8")

with alarms:
    st.subheader("🚨 Alarm & event log")
    if S.log:
        st.dataframe(pd.DataFrame(S.log).drop(columns="Type"), hide_index=True, use_container_width=True)
    else:
        st.success("✅ No alarms. Pump and glucose are normal.")
    with st.expander("📘 All alarms this pump can raise"):
        st.table(pd.DataFrame([{"": v[1], "Alarm": v[2], "Severity": v[0].title(), "What to do": v[3]}
                               for v in ALARMS.values()]))

with sim:
    st.subheader("🧪 Simulation controls")
    st.caption("Advance time and create real-life events to test the pump's responses.")
    r1 = st.columns(3)
    if r1[0].button("⏩ +5 minutes"): step(); st.rerun()
    if r1[1].button("⏩⏩ +1 hour"):
        for _ in range(12): step()
        st.rerun()
    if r1[2].button("🔄 Reset pump"): init_state(); st.rerun()
    r2 = st.columns(3)
    if r2[0].button("🍕 Eat 60 g (no bolus)"):
        S.cob += 60; log("MEAL", "Ate 60 g carbs without bolus", "info", "🍕"); st.rerun()
    if r2[1].button("🏃 Exercise 1 hour"):
        S.exercise_steps = 12; log("EXERCISE", "Exercise started", "info", "🏃"); st.rerun()
    if r2[2].button("🚫 Block tubing" if not S.occlusion else "🔧 Change infusion set"):
        S.occlusion = not S.occlusion
        if not S.occlusion: log("FIX", "Infusion set changed", "info", "🔧")
        check_alarms(); st.rerun()
    r3 = st.columns(3)
    if r3[0].button("📡 Lose CGM signal" if S.sensor_ok else "📡 Restore CGM signal"):
        S.sensor_ok = not S.sensor_ok; check_alarms(); st.rerun()
    if r3[1].button("🔋 Drain battery to 15%"):
        S.battery = 15; check_alarms(); st.rerun()
    if r3[2].button("🧪 Refill reservoir"):
        S.reservoir = 200; log("REFILL", "Reservoir refilled to 200 U", "info", "🧪"); check_alarms(); st.rerun()
    if st.button("🔋 Charge battery to 100%"):
        S.battery = 100; check_alarms(); st.rerun()

st.divider()
st.caption("⚠️ Educational simulation only. Not a medical device and not for treatment decisions.")

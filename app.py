"""
Coal Consumption and Material Handling Dashboard
Project Statement 4: 500 MW thermal power plant
Run with:  streamlit run app.py
"""
import calendar

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Coal Consumption Model: 500 MW Plant", layout="wide")

KWH_TO_KCAL = 860  # 1 kWh = 860 kCal

# Values given in the problem statement, plus the assumptions we had to make
DEFAULTS = dict(
    cap=500.0, eff=38.0, gcv=3000.0, plf=100.0, hours=8760,
    ash=40.0, fly=80.0, sulphur=0.5, cas=1.1, purity=90.0,
    water=3.5, air=1.3, excess=20.0,
)
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def reset_inputs():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


# ------------------------------------------------------------------ model
def compute(cap_mw, eff, gcv, plf, hours):
    """Core calculation. eff and plf are fractions (0.38, 1.0)."""
    energy_kwh = cap_mw * 1000 * hours * plf
    heat_kwh = energy_kwh / eff
    heat_kcal = heat_kwh * KWH_TO_KCAL
    coal_t = heat_kcal / gcv / 1000
    return dict(
        energy_kwh=energy_kwh, heat_kwh=heat_kwh, heat_kcal=heat_kcal, coal_t=coal_t,
        coal_hr=coal_t / hours, coal_day=coal_t / (hours / 24),
        scc=coal_t * 1000 / energy_kwh, heat_rate=KWH_TO_KCAL / eff,
    )


def coal_only(cap_mw, eff, gcv, plf, hours):
    return compute(cap_mw, eff, gcv, plf, hours)["coal_t"]


def fmt(x, d=0):
    return f"{x:,.{d}f}"


# ---------------------------------------------------------------- sidebar
S = st.session_state
with st.sidebar:
    st.header("Inputs")
    st.button("Reset to given values", on_click=reset_inputs, width="stretch")

    st.subheader("Given in the problem")
    st.number_input("Plant capacity (MW)", 1.0, 5000.0, step=10.0, key="cap")
    st.number_input("Plant efficiency (%)", 5.0, 60.0, step=0.5, key="eff")
    st.number_input("Coal calorific value (kCal/kg)", 500.0, 8000.0, step=50.0, key="gcv")
    st.number_input("Plant load factor (%)", 1.0, 100.0, step=1.0, key="plf")
    st.number_input("Operating hours per year", 1, 8784, step=24, key="hours")

    st.subheader("Assumptions (not given)")
    st.number_input("Ash content of coal (%)", 0.0, 60.0, step=1.0, key="ash")
    st.number_input("Fly ash share of total ash (%)", 0.0, 100.0, step=5.0, key="fly")
    st.number_input("Sulphur in coal (%)", 0.0, 5.0, step=0.1, key="sulphur")
    st.number_input("Ca/S molar ratio in FGD", 0.5, 3.0, step=0.05, key="cas")
    st.number_input("Limestone purity, CaCO3 (%)", 50.0, 100.0, step=1.0, key="purity")
    st.number_input("Specific water use (m3/MWh)", 0.0, 10.0, step=0.1, key="water")
    st.number_input("Air per 1000 kCal of coal (kg)", 0.5, 3.0, step=0.05, key="air")
    st.number_input("Excess air (%)", 0.0, 60.0, step=5.0, key="excess")

cap, eff, gcv, plf, hours = S.cap, S.eff / 100, S.gcv, S.plf / 100, S.hours
r = compute(cap, eff, gcv, plf, hours)
energy_mwh = r["energy_kwh"] / 1000

ash_t = r["coal_t"] * S.ash / 100
mb = {
    "Coal": (r["coal_t"], "t"),
    "Total ash": (ash_t, "t"),
    "Fly ash": (ash_t * S.fly / 100, "t"),
    "Bottom ash": (ash_t * (1 - S.fly / 100), "t"),
    "Limestone": (r["coal_t"] * S.sulphur / 100 * (100 / 32) * S.cas / (S.purity / 100), "t"),
    "Water": (energy_mwh * S.water, "m3"),
    "Combustion air": (r["coal_t"] * S.gcv / 1000 * S.air * (1 + S.excess / 100), "t"),
}
mb_df = pd.DataFrame(
    [
        dict(Material=k, Unit=u, **{"Per year": v, "Per day": v / (hours / 24), "Per hour": v / hours})
        for k, (v, u) in mb.items()
    ]
)

# ------------------------------------------------------------------ page
st.title("Coal consumption and material handling: thermal power plant")
st.caption(
    f"{fmt(cap)} MW plant, {S.eff:g}% efficiency, {fmt(gcv)} kCal/kg coal, {S.plf:g}% load factor. "
    "Change any value in the sidebar and every tab updates."
)

tabs = st.tabs(["Results", "Material balance", "Graphs", "Sensitivity", "Validation", "Data export"])

# ---- Tab 1: results
with tabs[0]:
    c = st.columns(3)
    c[0].metric("Annual coal consumption", f"{r['coal_t'] / 1e6:,.3f} million t", f"{fmt(r['coal_t'])} t", delta_color="off")
    c[1].metric("Coal per day", f"{fmt(r['coal_day'])} t")
    c[2].metric("Coal per hour", f"{r['coal_hr']:,.1f} t")
    c = st.columns(3)
    c[0].metric("Annual energy generation", f"{energy_mwh / 1e6:,.3f} TWh", f"{fmt(energy_mwh)} MWh", delta_color="off")
    c[1].metric("Specific coal consumption", f"{r['scc']:.3f} kg/kWh")
    c[2].metric("Heat rate", f"{fmt(r['heat_rate'])} kCal/kWh")

    st.subheader("Calculation, step by step")
    steps = pd.DataFrame(
        [
            ("1", "Annual electrical energy", "Capacity x 1000 x hours x PLF", f"{fmt(cap)} x 1000 x {fmt(hours)} x {plf:g}", r["energy_kwh"], "kWh"),
            ("2", "Heat input", "Energy / efficiency", f"{r['energy_kwh']:.4e} / {eff:g}", r["heat_kwh"], "kWh"),
            ("3", "Heat input in kCal", "Heat (kWh) x 860", f"{r['heat_kwh']:.4e} x 860", r["heat_kcal"], "kCal"),
            ("4", "Annual coal", "Heat (kCal) / (GCV x 1000)", f"{r['heat_kcal']:.4e} / ({fmt(gcv)} x 1000)", r["coal_t"], "t"),
        ],
        columns=["Step", "Quantity", "Formula", "With your values", "Result", "Unit"],
    )
    steps["Result"] = steps["Result"].map(lambda v: f"{v:,.4e}" if v > 1e7 else f"{v:,.1f}")
    st.dataframe(steps, hide_index=True, width="stretch")

# ---- Tab 2: material balance
with tabs[1]:
    st.subheader("Material balance")
    show = mb_df.copy()
    for col in ("Per year", "Per day", "Per hour"):
        show[col] = show[col].map(lambda v: f"{v:,.1f}")
    st.dataframe(show, hide_index=True, width="stretch")

    left, right = st.columns(2)
    solids = mb_df[mb_df.Material.isin(["Coal", "Total ash", "Fly ash", "Bottom ash", "Limestone"])]
    fig = px.bar(solids, x="Material", y=solids["Per year"] / 1e6, text=(solids["Per year"] / 1e6).round(3),
                 color_discrete_sequence=["#0f766e"])
    fig.update_layout(yaxis_title="Million t per year", xaxis_title=None, height=380, margin=dict(t=30))
    left.plotly_chart(fig, width="stretch")

    with right:
        st.markdown("**Coal handling load**")
        wagon = st.number_input("Wagon capacity (t)", 20.0, 120.0, 58.0, 1.0)
        rake = st.number_input("Wagons per rake", 10, 120, 58, 1)
        stock_days = st.number_input("Coal yard stock (days of full-load use)", 1, 60, 15, 1)
        wagons_day = r["coal_day"] / wagon
        st.metric("Wagons unloaded per day", fmt(wagons_day))
        st.metric("Rakes per day", f"{wagons_day / rake:,.1f}")
        st.metric("Coal yard stock needed", f"{fmt(r['coal_day'] * stock_days)} t")

# ---- Tab 3: graphs
with tabs[2]:
    st.subheader("Monthly coal consumption")
    st.caption("Edit the load factor of each month to see how consumption changes through the year.")
    days = [calendar.monthrange(2026, m)[1] for m in range(1, 13)]
    month_df = pd.DataFrame(
        {"Month": [calendar.month_abbr[m] for m in range(1, 13)], "Days": days, "PLF (%)": [S.plf] * 12}
    )
    edited = st.data_editor(
        month_df, hide_index=True, disabled=["Month", "Days"], width="stretch",
        column_config={"PLF (%)": st.column_config.NumberColumn(min_value=0.0, max_value=100.0, step=1.0)},
    )
    edited["Energy (GWh)"] = cap * 24 * edited["Days"] * edited["PLF (%)"] / 100 / 1000
    edited["Coal (t)"] = edited["Energy (GWh)"] * 1e6 / eff * KWH_TO_KCAL / gcv / 1000
    fig = go.Figure()
    fig.add_bar(x=edited["Month"], y=edited["Coal (t)"] / 1e3, name="Coal (thousand t)", marker_color="#0f766e")
    fig.add_scatter(x=edited["Month"], y=edited["Energy (GWh)"], name="Energy (GWh)", yaxis="y2", mode="lines+markers", line=dict(color="#c2410c"))
    fig.update_layout(yaxis=dict(title="Coal (thousand t)"), yaxis2=dict(title="Energy (GWh)", overlaying="y", side="right"),
                      height=400, margin=dict(t=30), legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Year total from the monthly table: {fmt(edited['Coal (t)'].sum())} t of coal and {fmt(edited['Energy (GWh)'].sum())} GWh.")

    st.subheader("Coal requirement against energy generation")
    caps = np.linspace(100, 1000, 19)
    sweep = pd.DataFrame({"Capacity (MW)": caps})
    sweep["Annual energy (TWh)"] = caps * 1000 * hours * plf / 1e9
    sweep["Annual coal (million t)"] = [coal_only(c_, eff, gcv, plf, hours) / 1e6 for c_ in caps]
    fig = px.line(sweep, x="Annual energy (TWh)", y="Annual coal (million t)", markers=True, color_discrete_sequence=["#0f766e"])
    fig.add_scatter(x=[energy_mwh / 1e6], y=[r["coal_t"] / 1e6], mode="markers", marker=dict(size=14, color="#c2410c", symbol="star"), name="Your plant")
    fig.update_layout(height=380, margin=dict(t=30))
    st.plotly_chart(fig, width="stretch")

# ---- Tab 4: sensitivity
with tabs[3]:
    st.subheader("Effect of efficiency, calorific value and load factor")
    a, b, c3 = st.columns(3)
    e_lo, e_hi = a.slider("Efficiency range (%)", 20, 50, (30, 45))
    g_lo, g_hi = b.slider("Calorific value range (kCal/kg)", 1500, 7000, (2500, 4500), step=100)
    p_lo, p_hi = c3.slider("PLF range (%)", 10, 100, (50, 100))

    def sweep_fig(xs, fn, xlabel, base_x, color):
        ys = [fn(x) / 1e6 for x in xs]
        f = px.line(x=xs, y=ys, labels={"x": xlabel, "y": "Annual coal (million t)"}, color_discrete_sequence=[color])
        f.add_vline(x=base_x, line_dash="dash", line_color="grey")
        f.update_layout(height=320, margin=dict(t=20))
        return f

    a, b, c3 = st.columns(3)
    a.plotly_chart(sweep_fig(np.linspace(e_lo, e_hi, 31), lambda x: coal_only(cap, x / 100, gcv, plf, hours), "Efficiency (%)", S.eff, "#0f766e"), width="stretch")
    b.plotly_chart(sweep_fig(np.linspace(g_lo, g_hi, 41), lambda x: coal_only(cap, eff, x, plf, hours), "Calorific value (kCal/kg)", gcv, "#c2410c"), width="stretch")
    c3.plotly_chart(sweep_fig(np.linspace(p_lo, p_hi, 31), lambda x: coal_only(cap, eff, gcv, x / 100, hours), "PLF (%)", S.plf, "#475569"), width="stretch")

    st.subheader("Efficiency and calorific value together")
    E = np.linspace(e_lo, e_hi, 16)
    G = np.linspace(g_lo, g_hi, 21)
    Z = np.array([[coal_only(cap, e / 100, g, plf, hours) / 1e6 for e in E] for g in G])
    heat = go.Figure(go.Contour(x=E, y=G, z=Z, colorscale="Teal", colorbar=dict(title="Million t/yr")))
    heat.add_scatter(x=[S.eff], y=[gcv], mode="markers", marker=dict(size=13, color="#c2410c", symbol="star"), name="Current")
    heat.update_layout(xaxis_title="Efficiency (%)", yaxis_title="Calorific value (kCal/kg)", height=420, margin=dict(t=20))
    st.plotly_chart(heat, width="stretch")

    st.subheader("Which input matters most (10% change in each)")
    base = r["coal_t"]
    tor = pd.DataFrame(
        {
            "Input": ["Efficiency", "Calorific value", "PLF"],
            "10% lower": [coal_only(cap, eff * 0.9, gcv, plf, hours) - base, coal_only(cap, eff, gcv * 0.9, plf, hours) - base, coal_only(cap, eff, gcv, plf * 0.9, hours) - base],
            "10% higher": [coal_only(cap, eff * 1.1, gcv, plf, hours) - base, coal_only(cap, eff, gcv * 1.1, plf, hours) - base, coal_only(cap, eff, gcv, min(plf * 1.1, 1.0), hours) - base],
        }
    )
    tf = go.Figure()
    tf.add_bar(y=tor["Input"], x=tor["10% lower"] / 1e3, orientation="h", name="10% lower", marker_color="#0f766e")
    tf.add_bar(y=tor["Input"], x=tor["10% higher"] / 1e3, orientation="h", name="10% higher", marker_color="#c2410c")
    tf.update_layout(barmode="relative", xaxis_title="Change in annual coal (thousand t)", height=300, margin=dict(t=20))
    st.plotly_chart(tf, width="stretch")
    st.caption("PLF cannot exceed 100%, so a 10% increase is capped when the plant already runs at full load.")

    st.subheader("Your own scenarios")
    scen = pd.DataFrame(
        {"Scenario": ["Given case", "Better efficiency", "Poorer coal", "Part load"],
         "Efficiency (%)": [S.eff, 42.0, S.eff, S.eff],
         "GCV (kCal/kg)": [gcv, gcv, 2500.0, gcv],
         "PLF (%)": [S.plf, S.plf, S.plf, 75.0]}
    )
    sc = st.data_editor(scen, hide_index=True, num_rows="dynamic", width="stretch")
    sc = sc.dropna()
    sc["Annual coal (t)"] = [coal_only(cap, e / 100, g, p / 100, hours) for e, g, p in zip(sc["Efficiency (%)"], sc["GCV (kCal/kg)"], sc["PLF (%)"])]
    sc["Change vs your plant (%)"] = (sc["Annual coal (t)"] / base - 1) * 100
    st.dataframe(sc.style.format({"Annual coal (t)": "{:,.0f}", "Change vs your plant (%)": "{:+.1f}"}), hide_index=True, width="stretch")

# ---- Tab 5: validation
with tabs[4]:
    st.subheader("Validation")
    hand = cap * 1000 * hours * plf / eff * KWH_TO_KCAL / gcv / 1000
    ok = np.isclose(hand, r["coal_t"])
    v = st.columns(3)
    v[0].metric("Hand calculation", f"{fmt(hand)} t")
    v[1].metric("Model result", f"{fmt(r['coal_t'])} t")
    v[2].metric("Difference", f"{abs(hand - r['coal_t']):,.2f} t")
    (st.success if ok else st.error)("The model matches the hand calculation." if ok else "The model does not match the hand calculation.")

    st.markdown("**Check against reference values**")
    st.caption("Edit the limits to match the book or standard you cite.")
    q = st.columns(2)
    scc_lo = q[0].number_input("Specific coal consumption, lower (kg/kWh)", 0.1, 2.0, 0.60, 0.05)
    scc_hi = q[1].number_input("Specific coal consumption, upper (kg/kWh)", 0.1, 2.0, 0.85, 0.05)
    q = st.columns(2)
    hr_lo = q[0].number_input("Heat rate, lower (kCal/kWh)", 1000, 4000, 2000, 50)
    hr_hi = q[1].number_input("Heat rate, upper (kCal/kWh)", 1000, 4000, 2700, 50)
    checks = pd.DataFrame(
        [
            ("Specific coal consumption (kg/kWh)", f"{r['scc']:.3f}", f"{scc_lo} to {scc_hi}", "Within range" if scc_lo <= r["scc"] <= scc_hi else "Outside range"),
            ("Heat rate (kCal/kWh)", f"{r['heat_rate']:,.0f}", f"{hr_lo} to {hr_hi}", "Within range" if hr_lo <= r["heat_rate"] <= hr_hi else "Outside range"),
            ("Energy balance: heat in = electricity + losses", f"{r['heat_kwh'] - r['energy_kwh']:,.3e} kWh lost", "losses = heat in x (1 - efficiency)", "Consistent" if np.isclose(r["heat_kwh"] - r["energy_kwh"], r["heat_kwh"] * (1 - eff)) else "Check"),
        ],
        columns=["Check", "Your value", "Reference", "Status"],
    )
    st.dataframe(checks, hide_index=True, width="stretch")
    st.markdown("**Suggested references:** P.K. Nag, *Power Plant Engineering*; NPTEL thermal power plant lectures; Central Electricity Authority (CEA) norms for thermal power stations.")

# ---- Tab 6: export
with tabs[5]:
    st.subheader("Download your data")
    summary = pd.DataFrame(
        [
            ("Plant capacity", cap, "MW"), ("Efficiency", S.eff, "%"), ("Calorific value", gcv, "kCal/kg"), ("PLF", S.plf, "%"), ("Operating hours", hours, "h/year"),
            ("Annual energy", r["energy_kwh"], "kWh"), ("Heat input", r["heat_kcal"], "kCal"), ("Annual coal", r["coal_t"], "t"),
            ("Coal per day", r["coal_day"], "t"), ("Coal per hour", r["coal_hr"], "t"), ("Specific coal consumption", r["scc"], "kg/kWh"), ("Heat rate", r["heat_rate"], "kCal/kWh"),
        ],
        columns=["Quantity", "Value", "Unit"],
    )
    d = st.columns(4)
    d[0].download_button("Results (CSV)", summary.to_csv(index=False), "results.csv", "text/csv", width="stretch")
    d[1].download_button("Material balance (CSV)", mb_df.to_csv(index=False), "material_balance.csv", "text/csv", width="stretch")
    d[2].download_button("Monthly data (CSV)", edited.to_csv(index=False), "monthly.csv", "text/csv", width="stretch")
    d[3].download_button("Scenarios (CSV)", sc.to_csv(index=False), "scenarios.csv", "text/csv", width="stretch")
    st.dataframe(summary, hide_index=True, width="stretch")

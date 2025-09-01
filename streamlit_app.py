import streamlit as st
import pandas as pd
import json

# ── 0) PAGE SETUP ────────────────────────────────────────────────
st.set_page_config(page_title="Subject Dashboard", page_icon="📊", layout="wide")
st.title("📘 Subject-wise Performance Overview")

st.caption("The app renders an interactive ECharts dashboard using data from `updated_data.csv`.")

# ── 1) LOAD & PREPARE ────────────────────────────────────────────
# Option: Read local CSV file in repo root (no upload)
try:
    df = pd.read_csv("updated_data.csv")
    st.info("Using local `updated_data.csv` (no file uploaded).")
except Exception as e:
    st.error("Error: No `updated_data.csv` found.")
    st.stop()

# basic hygiene & filters (kept from your original script)
df["Subject"] = df["Subject"].astype(str).str.capitalize()
df = df[~df["Subject"].str.lower().str.contains("overall", na=False)]

if df.empty:
    st.warning("After filtering out rows containing 'overall', the dataset is empty.")
    st.stop()

DEFAULT_SUBJECT = df["Subject"].iloc[0]

df["ScorePerQ"] = (
    (4 * df["Correct"] - df["Incorrect"]) / df["Total Questions"]
).round(2)

# ── 2) SUMMARY CARDS DATA ────────────────────────────────────────
summary = (
    df.groupby("Subject", as_index=False)
      .agg({"Correct": "sum", "Marks": "sum", "Total Questions": "sum"})
      .rename(columns={"Total Questions": "Total"})
)
summary["Accuracy"] = (summary["Correct"] / summary["Total"] * 100).round(2)

cards_html = "".join(
    f"""
    <div class="card">
      <h3>{r.Subject}</h3>
      <p>✅ Accuracy: {r.Accuracy}%</p>
      <p>🎯 Marks&nbsp;&nbsp;: {int(r.Marks)}</p>
      <p>📊 Correct : {int(r.Correct)}</p>
    </div>
    """
    for _, r in summary.iterrows()
)

# ── 3) DATA FOR CHARTS ───────────────────────────────────────────
pie_data = (
    df.groupby("Subject")["Total Questions"].sum()
      .reset_index()
      .rename(columns={"Subject": "name", "Total Questions": "value"})
      .to_dict("records")
)

outer_map = {
    sub: [
        dict(
            name=row["Chapter Name"],
            value=int(row["Total Questions"]),
            correct=int(row["Correct"]),
            incorrect=int(row["Incorrect"]),
            unattempted=int(row["Unattempted"]),
        )
        for _, row in g.iterrows()
    ]
    for sub, g in df.groupby("Subject")
}

bars = (
    df.groupby("Subject")[["Correct", "Incorrect", "Unattempted"]]
      .sum()
      .reset_index()
)

rank_map = {
    sub: sorted(
        (
            {"name": row["Chapter Name"], "score": row["ScorePerQ"]}
            for _, row in g.iterrows()
        ),
        key=lambda x: x["score"],
        reverse=True,
    )
    for sub, g in df.groupby("Subject")
}

# ── 4) BUILD HTML (embedded ECharts) ─────────────────────────────
html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>📊 Subject Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5"></script>
<style>
 body{{background:#f4f6f9;font-family:'Segoe UI',sans-serif;padding:20px}}
 h2{{text-align:center;margin:20px 0}}
 .summary{{display:flex;justify-content:center;flex-wrap:wrap;gap:20px}}
 .card{{background:#fff;padding:16px 20px;border-radius:12px;
        box-shadow:0 2px 8px rgba(0,0,0,.08);width:200px;text-align:center}}
 .grid3{{display:flex;flex-wrap:wrap;gap:30px;justify-content:center;align-items:flex-start}}
 .chart-box{{background:#fff;border-radius:12px;padding:20px;box-shadow:0 2px 8px rgba(0,0,0,.08)}}
 #donutChart{{ width:650px; height:600px; }}
 #barChart  {{ width:650px; height:600px; flex:0 0 650px; }}

 .rankPanel{{width:290px;background:#fbfcff;border:1px solid #e0e4f1}}
 .panelTitle{{font-size:18px;font-weight:600;color:#1a237e;letter-spacing:.3px;margin:0 0 14px}}
 #subSelect{{width:100%;padding:10px 40px 10px 14px;border:1px solid #c5c9d6;border-radius:10px;font-size:15px;background:#ffffff
            linear-gradient(#fff,#fff) left/100% 100% no-repeat,
            url("data:image/svg+xml;utf8,\
<svg xmlns='http://www.w3.org/2000/svg' width='20' height='20' fill='%23333'><path d='M6 8l4 4 4-4'/></svg>")
            right 12px center/16px no-repeat;appearance:none;transition:border .15s, box-shadow .15s;cursor:pointer}}
 #subSelect:hover{{border-color:#9aa4bf}}
 #subSelect:focus{{outline:none;border-color:#1976d2;box-shadow:0 0 0 3px rgba(25,118,210,.2)}}
 #subSelect:disabled{{color:#777;background-color:#f3f6fb}}
 #toggleOrder{{width:100%;padding:8px 10px;border:none;border-radius:20px;background:#1976d2;color:#fff;font-size:14px;cursor:pointer;transition:.15s background}}
 #toggleOrder:hover{{background:#1559a4}}
 #rankList{{margin:0;padding:0 0 0 30px;line-height:1.55;font-size:14px;max-height:520px;overflow-y:auto;list-style:decimal}}
 #rankList li{{padding:4px 0}}
 #rankList li:nth-child(odd){{background:#f3f6fb}}
 #rankList li b{{color:#0d47a1}}
 #rankList li:nth-child(-n+5) b{{color:#00695c;font-weight:600}}
 #rankList li:nth-last-child(-n+5) b{{color:#b71c1c;font-weight:600}}
</style>
</head>
<body>

<h2>📘 Subject-wise Performance Overview</h2>
<div class="summary">{cards_html}</div>

<h2>📘 Click a Subject to View Its Chapters</h2>
<div class="grid3">
  <div class="chart-box" id="donutChart"></div>
  <div class="chart-box" id="barChart"></div>

  <div class="chart-box rankPanel">
    <h3 class="panelTitle">Topic Rankings</h3>
    <select id="subSelect"></select>
    <button id="toggleOrder">Show Weakest ➜</button>
    <ol id="rankList"></ol>
  </div>
</div>

<script>
const pieData   = {json.dumps(pie_data)};
const outerData = {json.dumps(outer_map)};
const rankMap   = {json.dumps(rank_map)};
const barData   = {bars.to_json(orient='records')};

let current = "{DEFAULT_SUBJECT}";

/* ---------- DONUT / SUNBURST ---------- */
const donut = echarts.init(document.getElementById('donutChart'));
function drawOuter(sub){{
  donut.setOption({{
    tooltip:{{trigger:'item',
      formatter:p=>{{
        const d=p.data;
        if(!d||typeof d.value!=='number') return p.name;
        if(p.seriesName==='Subjects')
           return `<b>${{d.name}}</b><br/>Total Q: ${{d.value}}`;
        return `<b>${{d.name}}</b><br/>Q: ${{d.value}}<br/>✔️ ${{d.correct}} ❌ ${{d.incorrect}} ➖ ${{d.unattempted}}`;
      }}
    }},
    series:[
      {{name:'Subjects',type:'pie',radius:['0%','35%'],
        data:pieData,label:{{position:'inside',fontSize:15,fontWeight:'bold'}},
        emphasis:{{scale:false}}}},
      {{name:'Chapters',type:'sunburst',radius:['45%','99%'],
        data:outerData[sub],nodeClick:false,
        label:{{rotate:'radial',fontSize:12,overflow:'truncate'}},
        itemStyle:{{borderWidth:1,borderColor:'#fff'}}}}
    ]
  }});
}}
drawOuter(current);

/* ---------- STACKED BAR ---------- */
const bar = echarts.init(document.getElementById('barChart'));
bar.setOption({{
  tooltip:{{trigger:'axis',axisPointer:{{type:'shadow'}}}},
  legend:{{top:10}},
  dataset:{{source:barData}},
  xAxis:{{type:'category',encode:{{x:'Subject'}},axisLabel:{{rotate:20,fontWeight:'bold'}}}},
  yAxis:{{type:'value',name:'No. of Q'}},
  series:[
    {{type:'bar',stack:'t',encode:{{y:'Correct'}},name:'Correct',itemStyle:{{color:'#6200ea'}},label:{{show:true,pos:'inside'}}}},
    {{type:'bar',stack:'t',encode:{{y:'Incorrect'}},name:'Incorrect',itemStyle:{{color:'#ffca28'}},label:{{show:true,pos:'inside'}}}},
    {{type:'bar',stack:'t',encode:{{y:'Unattempted'}},name:'Unattempted',itemStyle:{{color:'#42a5f5'}},label:{{show:true,pos:'inside'}}}}
  ]
}});

/* ---------- RANKING PANEL ---------- */
const subjNames = Object.keys(rankMap);
let order   = 'desc';
let curSubj = subjNames.includes(current) ? current : subjNames[0];

const sel = document.getElementById('subSelect');
sel.innerHTML = subjNames.map(s=>`<option value="${{s}}">${{s}}</option>`).join('');
sel.value = curSubj;

function renderList(){{
  const data = rankMap[curSubj].slice();
  if(order==='asc') data.reverse();
  const html = data.map(d=>`<li><b>${{d.name}}</b>: ${{d.score}}</li>`).join('');
  document.getElementById('rankList').innerHTML = html;
}}
renderList();

document.getElementById('toggleOrder').onclick = e=>{{
  order = (order==='desc'?'asc':'desc');
  e.target.textContent = (order==='desc'?'Show Weakest ➜':'Show Strongest ➜');
  renderList();
}};
sel.onchange = ()=>{{curSubj=sel.value; renderList();}};

/* sync ranking panel when a subject slice is clicked */
donut.on('click', p => {{
  if (p.seriesName === 'Subjects' && outerData[p.name]) {{
      current   = p.name;
      drawOuter(current);
      sel.value = current;
      curSubj   = current;
      renderList();
  }}
}});
</script>
</body>
</html>
"""

# ── 5) RENDER IN STREAMLIT ───────────────────────────────────────
st.components.v1.html(html, height=1000, scrolling=True)

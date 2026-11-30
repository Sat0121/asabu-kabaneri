#!/usr/bin/env python3
"""tools/kabaneri.template.html と VVV2 の共通CSS から各店のページ(asabu.html・eagle.html …)を、tools/hub.template.html から入口の index.html(店を選ぶ)を作る。"""
import re, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
syms = ""
for f in sorted((ROOT / "vendor/icons").glob("*.svg")):
    paths = "".join(re.findall(r"<path[^>]*/>", f.read_text()))
    syms += f'<symbol id="i-{f.stem}" viewBox="0 -960 960 960">{paths}</symbol>'
sprite = f'<svg width="0" height="0" style="position:absolute" aria-hidden="true">{syms}</svg>'
import json
HALLS = [
  dict(id="asabu", out="asabu.html", data="data.json", name="麻生ハッピー", short="ハッピー",
       whereL="781側の列", whereR="756側の列", headL="781〜815", headR="756〜780", top="", counter="カウンター側", aisle="通路", emptyL="", **{"from": "カウンター側から"}, about="about2_asabu.html"),
  dict(id="eagle", out="eagle.html", data="eagle.json", name="クラブイーグル麻生", short="イーグル",
       whereL="46〜56の島", whereR="57〜68の島", headL="46〜56の島", headR="57〜68の島", top="道路側", counter="中央通路側", aisle="", emptyL="←喫煙所", **{"from": "中央通路側から"}, about="about2_eagle.html"),
  dict(id="n24", out="n24.html", data="n24.json", name="ハッピー二十四軒", short="ハッピー二十四軒",
       whereL="1156〜1165の列", whereR="1133〜1155の列", headL="1156〜1165", headR="1133〜1155", top="", counter="", aisle="通路", emptyL="", **{"from": "下から"}, about="about2_n24.html"),
  dict(id="nishi", out="nishi.html", data="nishi.json", name="ハッピー西町", short="ハッピー西町",
       whereL="1157〜1165の列", whereR="1106〜1113の列", headL="1157〜1165", headR="1106〜1113", top="", counter="", aisle="通路", emptyL="", **{"from": "下から"}, about="about2_nishi.html"),
  dict(id="minami6", out="minami6.html", data="minami6.json", name="ハッピー南6条", short="ハッピー南6条",
       whereL="1017〜1035の列", whereR="876〜1003の列", headL="1017〜1035", headR="876〜1003", top="", counter="", aisle="通路", emptyL="", **{"from": "下から"}, about="about2_minami6.html"),
  dict(id="himawari", out="himawari.html", data="himawari.json", name="豊平ひまわり", short="豊平ひまわり",
       whereL="531〜540の列", whereR="501〜510の列", headL="531〜540", headR="501〜510", top="", counter="", aisle="通路", emptyL="", **{"from": "下から"}, about="about2_himawari.html"),
  dict(id="teine", out="teine.html", data="teine.json", name="ハッピー手稲前田", short="ハッピー手稲前田",
       whereL="1203〜1220の列", whereR="1175〜1202の列", headL="1203〜1220", headR="1175〜1202", top="", counter="", aisle="通路", emptyL="", **{"from": "下から"}, about="about2_teine.html"),
]
for h in HALLS: h.setdefault("short", h["name"])
HALLS[0]["short"] = "麻生ハッピー"; HALLS[1]["short"] = "イーグル麻生"
PAGES = {h["id"]: h["out"] for h in HALLS}
base_css = (ROOT / "tools/vvv2_base.css.html").read_text(encoding="utf-8")
tpl = (ROOT / "tools/kabaneri.template.html").read_text(encoding="utf-8").replace("__BASE_CSS__", base_css)
for H in HALLS:
    sw = "".join(f'<option value="{PAGES[h["id"]]}" data-id="{h["id"]}"{" selected" if h is H else ""}>{h["short"]}</option>' for h in HALLS)
    html = (tpl.replace("__HALL_NAME__", H["name"]).replace("__HALL_SWITCH__", sw)
              .replace("__ABOUT__", (ROOT / "tools" / H["about"]).read_text(encoding="utf-8"))
              .replace("__HALL__", json.dumps({**{k: H.get(k, "") for k in ("id","data","whereL","whereR","headL","headR","top","counter","aisle","emptyL","from")}, "pages": PAGES}, ensure_ascii=False)))
    assert "__" not in html.replace("__proto__", ""), "置換漏れ"
    (ROOT / H["out"]).write_text(html, encoding="utf-8")
    print(H["out"], "を作成", len(html), "bytes")

# 入口(店を選ぶ): 各店の要約をページに埋め込む(オフラインでもすぐ出るように)
hub = []
for H in HALLS:
    d = json.loads((ROOT / H["data"]).read_text(encoding="utf-8"))
    r1 = min(d["units"], key=lambda u: d["units"][u]["rank3"] or 999)
    hub.append(dict(id=H["id"], name=H["name"], page=H["out"], units=len(d["units"]), n=len(d["days"]), asof=d["asof"], avg=d["dayAvg"][-1], ai1=r1))
html = (ROOT / "tools/hub.template.html").read_text(encoding="utf-8").replace("__BASE_CSS__", base_css).replace("__HUB__", json.dumps(hub, ensure_ascii=False))
assert "__" not in html.replace("__proto__", ""), "置換漏れ"
(ROOT / "index.html").write_text(html, encoding="utf-8")
print("index.html(店を選ぶ) を作成", len(html), "bytes")

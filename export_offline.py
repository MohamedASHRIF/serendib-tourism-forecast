"""Build a standalone copy of the verified dashboard from the deployment forest."""

from base64 import b64encode
import json
from pathlib import Path

from sklearn.ensemble import ExtraTreesRegressor

from arrival_data import ROOT
from build_features import features_for
from dashboard import load_dashboard

WEB = ROOT / "web"
OUTPUT = ROOT / "dist" / "Serendib.html"


def export_tree(estimator):
    """A leaf holds one regression value. A branch holds a split and two indices."""
    tree = estimator.tree_
    return [
        [float(tree.value[i, 0, 0])] if tree.children_left[i] < 0 else
        [int(tree.feature[i]), float(tree.threshold[i]),
         int(tree.children_left[i]), int(tree.children_right[i])]
        for i in range(tree.node_count)
    ]


def snapshot(bundle, panel, data):
    model = bundle["model"]
    if not isinstance(model, ExtraTreesRegressor) or model.n_outputs_ != 1:
        raise ValueError("Offline export requires the fitted Extra Trees regressor.")
    if list(model.feature_names_in_) != bundle["features"]:
        raise ValueError("The tree input order does not match the model metadata.")
    row = features_for(panel, data["summary"]["forecast_month"])[0]
    return {
        "data": data,
        "trees": [export_tree(t) for t in model.estimators_],
        "features": bundle["features"],
        "weight": bundle["weight"],
        "offset": bundle["offset"],
        "calendar": {k: row[k] for k in ("season_sin", "season_cos", "days")},
    }


def inline_json(value):
    # A market label must never be able to close the script element.
    return json.dumps(value, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")


def asset(name, mime):
    encoded = b64encode((WEB / name).read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def substitute(text, marker, replacement):
    if text.count(marker) != 1:
        raise ValueError(f"Update the offline exporter for the new template: {marker}")
    return text.replace(marker, replacement)


def render(payload):
    """Reuse the local UI and charts, replacing only their data transport."""
    def read(name):
        return (WEB / name).read_text(encoding="utf-8")

    css = read("style.css")
    for weight in ("Regular", "Bold"):
        font = f"fonts/DM-Sans-{weight}.ttf"
        css = substitute(css, "/" + font, asset(font, "font/ttf"))
    license_text = read("fonts/OFL.txt").replace("*/", "* /")
    css = f"/*\n{license_text}\n*/\n{css}"

    charts = read("charts.js").replace("export function ", "function ")
    client = substitute(read("client.js"), "import {month, plot} from './charts.js';",
                        "const {month, plot} = (() => {\n" + charts + "\nreturn {month, plot};\n})();")
    start = client.index("async function readJSON(")
    end = client.index("function node(", start)
    script = client[:start] + read("offline.js") + "\n" + client[end:]
    script = substitute(script, " · Local model", " · Offline model")
    script = substitute(
        script,
        "Start python app.py from your project folder, then refresh this page at the address printed in the terminal.",
        "The portable copy could not load. Rebuild with python export_offline.py or start the local app.",
    )
    if "fetch(" in script or "</script" in script.lower() or "url('/" in css:
        raise ValueError("The dashboard template has an unsupported external dependency.")

    html = read("index.html").replace('"/mark.svg"', '"' + asset("mark.svg", "image/svg+xml") + '"')
    html = substitute(html, '<link rel="stylesheet" href="/style.css">', f"<style>{css}</style>")
    return substitute(html, '<script type="module" src="/client.js"></script>',
                      '<script type="application/json" id="snapshot">' + inline_json(payload)
                      + '</script>\n  <script type="module">\n' + script + '\n</script>')


def export(path=OUTPUT):
    bundle, panel, data = load_dashboard()
    html = render(snapshot(bundle, panel, data))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path


if __name__ == "__main__":
    print(f"Open {export()} in a browser.")

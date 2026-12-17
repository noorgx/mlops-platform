"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add(
                "text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22
            )

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label,
            x,
            y,
            w,
            h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {
            "cloud": "group_aws_cloud_alt",
            "region": "group_region",
            "vpc": "group_vpc2",
            "public": "group_security_group",
            "private": "group_security_group",
            "az": None,
        }
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon
            else f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label,
            x,
            y,
            30,
            56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label,
            edge=True,
            src=s,
            tgt=t,
            points=points,
        )

    def line(self, s, t, label=""):
        return self.add(
            f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;",
            label,
            edge=True,
            src=s,
            tgt=t,
        )

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate(
            [
                (OURS, "Built in this repo"),
                (EXT, "Outside system / user tool"),
                (DATA, "Data store / queue / cache"),
                (INFRA, "Hosting / CI / network"),
                (RED, "Failure path"),
            ]
        ):
            self.add(
                f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14
            )
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title,
            x,
            y,
            w,
            h,
        )
        self.add(
            "text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
            "<br>".join(fields),
            0,
            26,
            w,
            h - 26,
            parent=cid,
        )
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label,
            x,
            y,
            50,
            90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(
        f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;verticalAlign=bottom;fontColor={color};",
        label,
        edge=True,
    )
    p.cells[-1] = p.cells[-1].replace(
        '<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>'
        if a != b
        # A call to itself: a short loop to the right of the lifeline.
        else f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y - 8}" as="sourcePoint"/><mxPoint x="{xs[a]}" y="{y + 8}" as="targetPoint"/>'
        f'<Array as="points"><mxPoint x="{xs[a] + 40}" y="{y - 8}"/><mxPoint x="{xs[a] + 40}" y="{y + 8}"/></Array></mxGeometry>',
    )


def lifelines(p, cols, top=90, gap=270, x0=60, height=780):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(
            f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, top + 40, 2, height
        )
    return xs


# 1 System context
p = Page("ctx", "1 System context", 1500, 700)
p.title("System context", "Train, serve, monitor and retrain a churn model; fine-tune a text classifier")
ds = p.person("Data scientist", 80, 150)
mle = p.person("ML engineer", 80, 380)
app = p.box("Customer app<br>(asks: will this<br>customer churn?)", 1120, 150, 220, 90, EXT)
sys_ = p.box("<b>MLOps platform</b><br>feature store, registry,<br>serving, drift, retraining", 560, 250, 280, 110, OURS, size=13)
raw = p.box("Source data<br>(CRM, billing, tickets)", 1120, 300, 220, 70, EXT)
registry = p.box("MLflow registry<br>(champion model)", 1120, 430, 220, 60, DATA)
p.arrow(ds, sys_, "define features, train")
p.arrow(mle, sys_, "deploy, watch drift")
p.arrow(raw, sys_, "feature data")
p.arrow(app, sys_, "score(customer_id)")
p.arrow(sys_, app, "churn probability", points=[(900, 230)])
p.arrow(sys_, registry, "register + promote", dashed=True)
pages.append(p)

# 2 Containers
p = Page("cont", "2 Containers", 1850, 860)
p.title("Containers", "Feast + MLflow + Prefect train the model; BentoML serves it; Evidently closes the loop")
src = p.box("Source data<br>(parquet / warehouse)", 60, 150, 200, 70, EXT)
feast_off = p.db("<b>Feast</b> offline<br>(point-in-time join)", 340, 130, 190, 100)
feast_on = p.db("<b>Feast</b> online<br>(sqlite / Redis)", 340, 300, 190, 100)
train = p.box("<b>train</b> (Prefect + LightGBM)<br>get_historical_features,<br>log + register", 620, 130, 250, 100, OURS)
mlflow = p.db("<b>MLflow</b><br>tracking + registry<br>(champion alias)", 960, 130, 200, 110, color=DATA)
pg = p.db("Postgres<br>(MLflow backend)", 960, 320, 200, 80)
s3 = p.db("S3 / artifacts", 1230, 130, 150, 80)
serve = p.box("<b>serving</b> (BentoML)<br>load champion,<br>read online features", 620, 330, 250, 100, OURS)
drift = p.box("<b>drift</b> (Evidently)<br>PSI vs reference,<br>trigger retrain", 620, 540, 250, 90, OURS)
finetune = p.box("<b>finetune</b> (PEFT LoRA)<br>GPU, text classifier<br>vs prompting", 960, 540, 250, 90, OURS)
app = p.box("Customer app", 1300, 345, 160, 60, EXT)
p.arrow(src, feast_off, "materialize")
p.arrow(feast_off, feast_on, "materialize", points=[(435, 250)])
p.arrow(feast_off, train, "training frame")
p.arrow(train, mlflow, "log run + model")
p.arrow(mlflow, pg, "", dashed=True)
p.arrow(mlflow, s3, "artifacts", dashed=True)
p.arrow(mlflow, serve, "champion", color=OURS, points=[(940, 380)])
p.arrow(feast_on, serve, "online features")
p.arrow(serve, app, "churn prob")
p.arrow(drift, train, "retrain on drift", color=RED, points=[(745, 500)])
p.arrow(finetune, mlflow, "log adapter", dashed=True, points=[(1085, 500)])
pages.append(p)

# 3 Deployment (AWS EKS)
p = Page("dep", "3 Deployment (AWS)", 1600, 820)
p.title("Deployment", "EKS: CPU node group runs MLflow + serving, GPU node group (from zero) runs training")
p.aws_group("vpc", "VPC 10.60.0.0/16", 40, 100, 1120, 620, AWS_NET)
p.aws_group("private", "EKS cluster (private subnets)", 80, 150, 1040, 420, AWS_SEC)
p.aws("elastic_kubernetes_service", "EKS", 150, 220, AWS_COMPUTE)
p.group("CPU node group (m6i.large x2-6)", 300, 200, 360, 150, INFRA)
p.box("MLflow", 330, 250, 150, 60, DATA)
p.box("churn-scorer<br>(HPA 2-10)", 500, 250, 140, 60, OURS)
p.group("GPU node group (g5.xlarge, 0-4)", 300, 380, 360, 140, INFRA)
p.box("training /<br>LoRA finetune Job", 330, 420, 300, 70, OURS)
p.aws("rds", "RDS Postgres<br>(MLflow)", 760, 220, AWS_DB)
p.aws("simple_storage_service", "S3<br>(artifacts)", 760, 360, AWS_STORAGE)
p.aws("elastic_container_registry", "ECR<br>(images)", 760, 480, AWS_COMPUTE)
p.box("Customer app<br>(ALB ingress)", 1240, 300, 200, 70, EXT)
p.box("Local dev:<br>Docker Compose (MLflow+PG),<br>Feast sqlite, BentoML, GPU venv", 1240, 460, 280, 110, INFRA)
pages.append(p)

# 4 Data flow
p = Page("flow", "4 Data flow", 1700, 520)
p.title("Data flow", "Point-in-time features to a governed champion, then online serving")
steps = [
    ("Raw events<br>+ labels", EXT),
    ("Feast<br>offline", DATA),
    ("Point-in-time<br>join", OURS),
    ("LightGBM<br>train", OURS),
    ("MLflow<br>run + metrics", DATA),
    ("Promote if<br>AUC beats<br>champion", OURS),
    ("Materialize<br>-> online", OURS),
    ("BentoML<br>score", OURS),
]
prev = None
for i, (t, c) in enumerate(steps):
    b = p.box(t, 60 + i * 200, 180, 160, 90, c)
    if prev:
        p.arrow(prev, b, "")
    prev = b
p.box("Drift monitor (PSI) reads production batch, and on drift re-enters train", 60, 340, 1480, 50, RED)
pages.append(p)

# 5 Sequence (with failure path)
p = Page("seq", "5 Sequence: score a customer", 1500, 900)
cols = [("Customer app", EXT), ("BentoML serving", OURS), ("MLflow registry", DATA), ("Feast online", DATA)]
xs = lifelines(p, cols, top=90, gap=360, height=700)
msg(p, xs, 0, 1, "POST /predict {customer_id}", 150)
msg(p, xs, 1, 2, "load champion (first call, cached)", 210, color=OURS)
msg(p, xs, 1, 3, "get_online_features(customer_id)", 280, color=OURS)
msg(p, xs, 3, 1, "feature vector", 340)
msg(p, xs, 1, 0, "{churn_probability, decision, model_version}", 410)
p.box("Failure path: customer not in online store", xs[1] - 120, 470, 520, 40, RED)
msg(p, xs, 1, 3, "get_online_features(unknown)", 540, color=RED)
msg(p, xs, 3, 1, "null row", 600, color=RED)
msg(p, xs, 1, 0, "{error: unknown customer} (200, no crash)", 670, color=RED)
pages.append(p)

# 6 Use cases
p = Page("uc", "6 Use cases", 1400, 640)
p.group("MLOps platform", 420, 110, 560, 470, OURS)
ds = p.person("Data scientist", 80, 180)
mle = p.person("ML engineer", 80, 420)
cases = [
    ("Define features (Feast)", 150),
    ("Train + register model", 220),
    ("Compare fine-tune vs prompting", 290),
    ("Deploy champion to serving", 360),
    ("Monitor drift", 430),
    ("Auto-retrain on drift", 500),
]
cids = [p.state(t, 560, y, OURS, w=300, h=46) for t, y in cases]
for cid in (cids[0], cids[1], cids[2]):
    p.arrow(ds, cid, "")
for cid in (cids[3], cids[4], cids[5]):
    p.arrow(mle, cid, "")
pages.append(p)

# 7 Module view
p = Page("mod", "7 Modules", 1500, 640)
p.title("Modules", "One feature list shared by training and serving; pipelines are Prefect flows")
m_feat = p.table("feature_repo.features", ["customer entity", "customer_features view", "FEATURES (6 cols)", "FileSource reference.parquet"], 60, 120, OURS, w=260)
m_train = p.table("pipelines.train", ["load_training_frame()", "train_and_log()", "promote_if_better()", "flow: train-churn"], 360, 120, OURS, w=260)
p.table("pipelines.drift", ["population_stability_index()", "evidently_report()", "monitor() -> retrain", "threshold 0.4"], 660, 120, OURS, w=260)
m_serve = p.table("serving.service", ["ChurnScorer (BentoML)", "predict(customer_id)", "load champion", "predict_proba"], 960, 120, OURS, w=260)
p.table("finetune.train_lora", ["LoRA (PEFT)", "DistilBERT SEQ_CLS", "log adapter to MLflow"], 360, 360, OURS, w=260)
p.table("finetune.compare", ["eval_finetuned()", "eval_prompting()", "accuracy / latency / cost"], 660, 360, OURS, w=260)
p.arrow(m_feat, m_train, "FEATURES", dashed=True)
p.arrow(m_feat, m_serve, "FEATURES", dashed=True, points=[(320, 330)])
pages.append(p)

# 8 ERD (MLflow metadata + feature schema)
p = Page("erd", "8 Data model", 1500, 700)
p.title("Data model", "MLflow registry metadata (left) and the Feast feature schema (right)")
e_exp = p.table("experiments", ["experiment_id PK", "name", "artifact_location"], 60, 120, DATA, w=240)
e_runs = p.table("runs", ["run_uuid PK", "experiment_id FK", "status", "metrics: auc, f1"], 60, 300, DATA, w=240)
e_rm = p.table("registered_models", ["name PK", "churn-model", "text-classifier"], 420, 120, DATA, w=240)
e_mv = p.table("model_versions", ["name FK", "version PK", "run_uuid FK", "source"], 420, 320, DATA, w=240)
e_al = p.table("aliases", ["name FK", "alias (champion)", "version FK"], 420, 520, DATA, w=240)
e_cf = p.table("customer_features", ["customer_id PK", "event_timestamp", "tenure, charge, ...", "contract_code"], 900, 120, OURS, w=260)
e_lb = p.table("labels", ["customer_id FK", "event_timestamp", "churn (0/1)"], 900, 360, OURS, w=260)
p.arrow(e_runs, e_exp, "", dashed=True)
p.arrow(e_mv, e_rm, "", dashed=True)
p.arrow(e_al, e_mv, "", dashed=True)
p.arrow(e_mv, e_runs, "run", dashed=True, points=[(690, 380)])
p.arrow(e_lb, e_cf, "join key", dashed=True)
pages.append(p)

# 9 State machines
p = Page("st", "9 State machines", 1500, 560)
p.title("State machines", "Model lifecycle (top) and the retraining loop (bottom)")
d = p.dot(40, 165)
s1 = p.state("registered", 90, 150)
s2 = p.state("champion", 360, 150, DATA)
s3 = p.state("archived", 630, 150)
p.arrow(d, s1, "log + register")
p.arrow(s1, s2, "AUC beats champion")
p.arrow(s2, s3, "newer champion wins", dashed=True)
p.arrow(s1, s3, "never promoted", dashed=True, points=[(165, 260), (705, 260)])
h0 = p.dot(40, 410)
h1 = p.state("serving", 90, 395, DATA)
h2 = p.state("drift watch", 360, 395)
h3 = p.state("retraining", 630, 395, RED)
h4 = p.state("keep / promote", 900, 395, DATA)
p.arrow(h0, h1, "")
p.arrow(h1, h2, "batch arrives")
p.arrow(h2, h3, "PSI > 0.4")
p.arrow(h3, h4, "compare to champion")
p.arrow(h4, h1, "serve winner", dashed=True, points=[(975, 500), (165, 500)])
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text('<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8")
print(f"{OUT}: {len(pages)} pages")

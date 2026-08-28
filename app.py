from flask import Flask, render_template
import db

app = Flask(__name__)
db.init_db()

ROLE_ORDER = ["President", "Vice President", "Neutral", "Vice Scum", "Scum"]


@app.route("/")
def index():
    summary = db.summary_stats()
    ladder = db.current_rank_ladder()
    h2h = db.strategy_head_to_head()
    h2h.sort(key=lambda r: r["avg_finish"])
    return render_template("index.html", summary=summary, ladder=ladder, h2h=h2h, active="ladder")


@app.route("/roles")
def roles():
    dist = db.role_distribution_by_seat()
    seats = sorted(set(r["seat"] for r in dist))
    data_by_role = {role: [0] * len(seats) for role in ROLE_ORDER}
    for row in dist:
        if row["role"] in data_by_role:
            data_by_role[row["role"]][row["seat"]] = row["n"]
    role_counts = db.role_counts_overall()
    return render_template(
        "roles.html",
        seats=seats,
        role_order=ROLE_ORDER,
        data_by_role=data_by_role,
        role_counts=role_counts,
        active="roles",
    )


@app.route("/sweeps")
def sweeps():
    summary = db.summary_stats()
    series = db.sweeps_per_round_series(limit=250)
    return render_template("sweeps.html", summary=summary, series=series, active="sweeps")


@app.route("/strategies")
def strategies():
    h2h = db.strategy_head_to_head()
    h2h.sort(key=lambda r: r["avg_finish"])
    return render_template("strategies.html", h2h=h2h, active="strategies")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5050)

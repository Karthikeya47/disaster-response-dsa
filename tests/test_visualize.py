import json
import re

from drcs.cli import main
from drcs.visualize import replay_payload


def payload_from(html: str) -> dict:
    match = re.search(
        r'<script id="replay-data" type="application/json">(.*?)</script>', html, re.S
    )
    assert match, "payload script missing"
    return json.loads(match.group(1))


def test_demo_writes_a_self_contained_replay_page(tmp_path, capsys):
    out = tmp_path / "demo.html"
    assert main(["demo", "--html", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>")
    assert "<title>" in html
    data = payload_from(html)
    assert {n["id"] for n in data["nodes"]} >= {"CityHospital", "Suburb"}
    assert data["units"] and data["incidents"] and data["log"]
    assert data["end"] >= max(i["resolved_at"] or 0 for i in data["incidents"])
    assert "—" not in html


def test_payload_never_lets_page_text_break_out_of_the_script_tag():
    from drcs.algorithms.dijkstra import dijkstra
    from drcs.demo import demo_scenario
    from drcs.scenario_io import build_simulation
    from drcs.strategies import PriorityGreedy

    city, scen = demo_scenario()
    result = build_simulation(city, scen, PriorityGreedy(), dijkstra).run()
    result.log[0].message = "</script><b>x"
    from drcs.visualize import render_html

    html = render_html(city, result, "t")
    assert "</script><b>" not in html
    assert payload_from(html)["log"][0]["message"] == "</script><b>x"


def test_simulate_accepts_html_output(tmp_path):
    out = tmp_path / "run.html"
    assert (
        main(
            [
                "simulate",
                "--city",
                "examples/city-10.json",
                "--scenario",
                "examples/flood-10.json",
                "--html",
                str(out),
            ]
        )
        == 0
    )
    assert len(payload_from(out.read_text(encoding="utf-8"))["nodes"]) == 100


def test_payload_is_deterministic():
    from drcs.algorithms.dijkstra import dijkstra
    from drcs.demo import demo_scenario
    from drcs.scenario_io import build_simulation
    from drcs.strategies import PriorityGreedy

    def once():
        city, scen = demo_scenario()
        return replay_payload(city, build_simulation(city, scen, PriorityGreedy(), dijkstra).run())

    assert json.dumps(once()) == json.dumps(once())

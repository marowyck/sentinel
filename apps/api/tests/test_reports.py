import json

import pytest
from conftest import make_zip, upload

NASTY = 'def f():\n    return 1\n    "<script>alert(1)</script> ![x](http://evil/x.png)"\n'


@pytest.fixture
def analysis(client, work):
    reply = upload(client, make_zip({"src/<img src=x>.py": NASTY}), name="<b>Shop</b>").json()
    work()
    return reply["active_analysis"]["id"]


def report(client, analysis, kind):
    reply = client.get(f"/api/v1/analyses/{analysis}/report", params={"format": kind})
    assert reply.status_code == 200, reply.text
    assert "attachment" in reply.headers["content-disposition"]
    return reply.content


def test_html_escapes_analysed_code(client, analysis):
    html = report(client, analysis, "html").decode()
    assert "<script>" not in html and "<img" not in html and "<b>Shop" not in html
    for text in ("Methodology", "Limitations", "SNT-SM006", "Health score"):
        assert text in html


def test_pdf_is_a_real_document(client, analysis):
    pdf = report(client, analysis, "pdf")
    assert pdf.startswith(b"%PDF") and len(pdf) > 10_000


def test_json_is_complete(client, analysis):
    data = json.loads(report(client, analysis, "json"))
    assert data["findings"][0]["rule_id"] == "SNT-SM006"
    assert {"methodology", "limitations", "summary", "tools", "thresholds", "score"} <= data.keys()


def test_markdown_cannot_be_injected(client, analysis):
    text = report(client, analysis, "md").decode()
    outside = "".join(text.split("```")[::2])
    assert "![x](" not in outside and "<b>" not in outside.replace("\\<b\\>", "")


def test_unknown_format(client, analysis):
    assert client.get(f"/api/v1/analyses/{analysis}/report?format=exe").status_code == 422

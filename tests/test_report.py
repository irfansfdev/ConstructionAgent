from src.rules import check_residential_plan, plan_report_markdown
from src.report import build_pdf


def test_plan_report_for_passing_design():
    result = check_residential_plan(200, 1100, 3400, 5, 7, 5, 0, 35, 3)
    markdown = plan_report_markdown(result)

    assert "PASS" in markdown
    assert "25-2.1" in markdown
    assert "FAIL" not in markdown


def test_plan_report_shows_front_cos_failure():
    result = check_residential_plan(200, 1100, 3400, 4, 7, 5, 0, 35, 3)
    markdown = plan_report_markdown(result)

    assert "front COS" in result["failed"]
    assert "FAIL" in markdown


def test_plan_report_for_unloaded_plot_size():
    result = check_residential_plan(59.5, 100, 100, 0, 0, 0, 0, 10, 1)

    assert "Data not available" in plan_report_markdown(result)


def test_build_pdf_starts_with_pdf_header():
    pdf = build_pdf(
        "x.png",
        [{"Item": "Plot size", "Read": "200 sq yd", "Converted": "200.0",
          "Evidence": "title block", "Confidence": "high"}],
        None,
        None,
        "",
        "test",
    )
    assert pdf.startswith(b"%PDF")

from service import average_kwh, total_kwh


def test_total_kwh():
    rows = [{"kwh": 10.0}, {"kwh": 20.0}]
    assert total_kwh(rows) == 30.0


def test_average_kwh():
    rows = [{"kwh": 10.0}, {"kwh": 20.0}]
    assert average_kwh(rows) == 15.0

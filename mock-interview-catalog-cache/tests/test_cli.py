import json
from catalog_service.cli import main


def test_quote_json(capsys):
    assert main(['quote', 'NOTEBOOK', '--customer', 'member', '--json']) == 0
    assert json.loads(capsys.readouterr().out)['unit_cents'] == 900


def test_scenario_requests(capsys):
    assert main(['scenario', '--json']) == 0
    responses = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(responses) == 6
    assert [value['customer_id'] for value in responses] == [
        'guest', 'member', 'guest', 'guest', 'member', 'guest']


def test_invalid_request(capsys):
    assert main(['quote', 'NOTEBOOK', '--quantity', '0']) == 2
    assert 'quantity must be' in capsys.readouterr().err

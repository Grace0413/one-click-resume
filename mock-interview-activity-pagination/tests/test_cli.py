import json
from activity_service.cli import main


def test_json(capsys):
    assert main(['list', '--account', 'south', '--limit', '1', '--json']) == 0
    assert json.loads(capsys.readouterr().out)['items'][0]['id'] == 'ticket:201'


def test_all_pages(capsys):
    assert main(['list', '--account', 'south', '--limit', '1', '--all-pages']) == 0
    output = capsys.readouterr().out
    assert 'Page 3' in output and 'End of history' in output


def test_error(capsys):
    assert main(['list', '--limit', '0']) == 2
    assert 'limit must be' in capsys.readouterr().err

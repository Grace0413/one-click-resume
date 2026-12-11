import json

from atlas_search.cli import main


def test_json_output(capsys):
    assert main(['search', 'handbook', '--user', 'sam', '--limit', '2', '--json']) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload['page'] == 1
    assert [item['id'] for item in payload['items']] == ['a01', 'a02']


def test_complete_traversal_output(capsys):
    assert main(['search', 'handbook', '--user', 'sam', '--limit', '3', '--all-pages']) == 0
    output = capsys.readouterr().out
    assert 'Page 3' in output
    assert 'End of results' in output


def test_invalid_request_is_reported(capsys):
    assert main(['search', 'handbook', '--limit', '0']) == 2
    assert 'limit must be' in capsys.readouterr().err

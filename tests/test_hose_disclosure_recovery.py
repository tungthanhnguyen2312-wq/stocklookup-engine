from dataclasses import replace
from io import BytesIO
from types import SimpleNamespace

import pytest

import stocklookup_core.acquisition.hose_public_xhr_and_periodic_series_recon as hose
from stocklookup_core.acquisition.official_acquisition_budget import AcquisitionBudget, AcquisitionBudgetExceeded, AcquisitionLimits
from test_hose_public_xhr_and_periodic_series_recon import _response


def test_measured_slow_route_and_transient_retry_share_budget(monkeypatch):
    now = [0.0]
    budget = AcquisitionBudget(clock=lambda: now[0])
    monkeypatch.setattr(hose.time, 'sleep', lambda seconds: now.__setitem__(0, now[0] + seconds))
    seen = []
    def transport(url, *, _budget):
        seen.append(_budget.timeout())
        now[0] += 50  # retained incident: 41-50 s, beyond old 30 s
        if len(seen) == 1:
            return dict(data=b'', http_status=None, error='TimeoutError')
        return _response(url)
    transport.bounded_transport = True
    url = hose._disclosure_urls('2026-12-02')['market_disclosures']
    result = hose._request_surface(budget, transport, url, surface='market_disclosures', page=1)
    assert result['http_status'] == 200
    assert seen == [90, 90]
    assert budget.requests[0]['retry_classification'] == 'TRANSIENT_SOURCE_FAILURE'
    assert [r['status'] for r in budget.requests] == ['SOURCE_FAILURE', 'RETURNED']
    assert budget.elapsed() == 102
    hose._request_surface(budget, transport, url, surface='stock_master', page=1)
    assert seen[-1] == 30  # no timeout leak to another route


@pytest.mark.parametrize('failure', [
    dict(data=b'', http_status=429, error='HTTPError'),
    dict(data=b'', http_status=503, error='HTTPError'),
    dict(data=b'', http_status=None, error='URLError', error_reason_type='SSLCertVerificationError'),
    dict(data=b'not json', http_status=200),
    dict(data=b'{"success":false}', http_status=200),
    dict(data=b'', http_status=None, error='ValueError', error_message='OFFICIAL_ROUTE_REDIRECT_NOT_ADMITTED'),
])
def test_rate_limit_schema_auth_and_integrity_are_not_retried(failure):
    budget = AcquisitionBudget()
    assert hose._request_surface(budget, lambda url: failure, 'url', surface='market_disclosures', page=1) == failure
    assert len(budget.requests) == 1


def test_retries_exhaust_once_and_preserve_each_failure(monkeypatch):
    monkeypatch.setattr(hose.time, 'sleep', lambda seconds: None)
    budget = AcquisitionBudget()
    response = dict(data=b'', http_status=None, error='URLError', error_reason_type='TimeoutError')
    assert hose._request_surface(budget, lambda url: response, 'url', surface='market_disclosures', page=1) == response
    assert len(budget.requests) == 2
    assert all(r['status'] == 'SOURCE_FAILURE' for r in budget.requests)


@pytest.mark.parametrize('limit,match', [
    (dict(max_requests=1), 'REQUEST_BUDGET_EXHAUSTED'),
    (dict(max_seconds=1), 'WALL_CLOCK_BUDGET_EXHAUSTED'),
    (dict(max_response_bytes=1), 'RESPONSE_BYTE_LIMIT_EXCEEDED'),
])
def test_retry_cannot_bypass_shared_limits(monkeypatch, limit, match):
    monkeypatch.setattr(hose.time, 'sleep', lambda seconds: None)
    budget = AcquisitionBudget(replace(AcquisitionLimits(), **limit))
    def fail(url):
        return dict(data=b'xx', http_status=None, error='TimeoutError')
    with pytest.raises(AcquisitionBudgetExceeded, match=match):
        hose._request_surface(budget, fail, 'url', surface='market_disclosures', page=1)
    assert len(budget.requests) == 1


def test_remaining_deadline_clamps_source_timeout():
    now = [0]
    budget = AcquisitionBudget(clock=lambda: now[0])
    now[0] = 170
    def transport(url, *, _budget):
        assert _budget.timeout() == 10
        now[0] = 180
        return dict(data=b'{}', http_status=200)
    transport.bounded_transport = True
    with pytest.raises(AcquisitionBudgetExceeded, match='WALL_CLOCK_BUDGET_EXHAUSTED'):
        hose._request_surface(budget, transport, 'url', surface='market_disclosures', page=1)
    assert len(budget.requests) == 1


def test_integrity_exception_is_never_retried():
    budget = AcquisitionBudget()
    def fail(url):
        raise ValueError('IMMUTABLE_CONTENT_CONFLICT')
    with pytest.raises(ValueError, match='IMMUTABLE_CONTENT_CONFLICT'):
        hose._request_surface(budget, fail, 'url', surface='market_disclosures', page=1)
    assert len(budget.requests) == 1


def test_body_read_refreshes_remaining_deadline_after_slow_headers():
    now = [0]
    budget = AcquisitionBudget(clock=lambda: now[0])
    timeouts = []
    body = BytesIO(b'{}')
    body.fp = SimpleNamespace(raw=SimpleNamespace(_sock=SimpleNamespace(settimeout=timeouts.append)))
    def transport(url, *, _budget):
        now[0] = 175
        return dict(data=_budget.read(body), http_status=200)
    transport.bounded_transport = True
    hose._request_surface(budget, transport, 'url', surface='market_disclosures', page=1)
    assert timeouts == [5, 5]


def test_recovered_acquisition_passes_native_retained_integrity(tmp_path, monkeypatch):
    import stocklookup_core.evidence.official_corporate_event_incremental_acquisition as acquisition
    import stocklookup_core.evidence.hnx_enumerable_universe_kllh_event_disclosure_scaleout as hnx
    from test_official_corporate_event_incremental_acquisition import _stocklookup_universe, _make_hnx_fetch, _hose_response
    _stocklookup_universe(tmp_path)
    monkeypatch.setattr(hnx, 'fetch', _make_hnx_fetch())
    monkeypatch.setattr(hose.time, 'sleep', lambda seconds: None)
    failures = []
    def fetch(url):
        if 'news/securitiesType' in url and not failures:
            failures.append(url)
            return dict(data=b'', http_status=None, error='TimeoutError')
        return _hose_response(url)
    attempt = acquisition.acquire(tmp_path, session='2026-12-02', hose_fetcher=fetch)
    assert attempt['disposition'] == 'SUCCESS'
    requests = [r for r in attempt['budget_usage']['requests'] if r['surface'] == 'market_disclosures']
    assert [r['status'] for r in requests] == ['SOURCE_FAILURE', 'RETURNED']
    assert acquisition.verify_successful_acquisition(tmp_path, '2026-12-02')['attempt'] == attempt

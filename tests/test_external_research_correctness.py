import copy
import json

import pytest

from stocklookup_core.research import external_research_observations as e


def test_candidate_snapshot_replaces_all_ten_double_scaled_occurrences():
    rows, _ = e.load_snapshot()
    review = json.loads((e.ROOT / 'config/external_research_c3_unit_review.json').read_bytes())
    pin = json.loads((e.ROOT / 'config/external_research_snapshot.json').read_bytes())
    manifest = json.loads((e.ROOT / pin['relative_path'] / 'manifest.json').read_bytes())
    baseline = [json.loads(line) for line in (e.ROOT / 'config/external_research_observations' /
        review['predecessor_rows_sha256'] / 'rows.jsonl').read_bytes().splitlines()]
    assert len(baseline) == 222 and len(rows) == 620
    assert len(review['corrections']) == len(manifest['quarantined']) == 10
    bad_ids = {r['observation_id'] for r in manifest['quarantined']}
    assert not bad_ids & {r['observation_id'] for r in rows}
    assert bad_ids <= {r['observation_id'] for r in baseline}
    expected = {('EVF', 'charter_capital_2026_09_30'): 7605658000000,
       ('TCB', 'fy2025_parent_pat'):25290230000000, ('TCB','fy2025_parent_equity'):170044504000000,
       ('TCB','q3_2026_parent_pat'):7942932000000, ('TCB','ytd9m_2026_parent_pat'):21964072000000,
       ('TCB','ytd9m_2025_parent_pat'):18614668000000, ('TCB','parent_equity_2026_09_30'):187086971000000,
       ('TCB','charter_capital_2026_09_30'):70862404000000,
       ('VCB','fy2025_parent_pat'):35177663000000, ('VCB','fy2025_parent_equity'):224487205000000}
    corrected = [r for r in rows if r['provenance']['generated_by']=='codex-source-review']
    assert {(r['ticker'],r['field']):r['value'] for r in corrected} == expected
    assert all(r['knowledge_available_at']=='2026-12-02' and r['statement_scope'] in {'ISSUER','CONSOLIDATED'} for r in corrected)
    assert all(r['tier']==e.TIER and r['PUBLIC']=='DENY' for r in corrected)
    # Every nonquarantined prior occurrence is conserved byte for byte.
    live = {r['observation_id']:r for r in rows}
    assert all(live[r['observation_id']]==r for r in baseline if r['observation_id'] not in bad_ids)
    context=e.load_context(as_of='2026-12-02')
    assert not any(str(c['old_value']) in e.encoded(context).decode() for c in review['corrections'])
    with pytest.raises(ValueError,match='SESSION_INELIGIBLE'):
        e.load_context(as_of='2026-12-01')


@pytest.mark.parametrize('unit,value,page,expected,rejected', [
    ('VND_MILLION',25290230,'PDF 11; consolidated; VND million',25290230000000,False),
    ('VND',25290230000000,'PDF 11; canonical VND',25290230000000,False),
    ('VND million',25290230000000,'9, 25290230 multiplied by 1000000',None,True),
    ('Triệu VND',7605658000000,'printed 7605658 million, multiplied by 1,000,000',None,True),
])
def test_submitted_already_converted_units_fail_closed_without_scale_guess(unit,value,page,expected,rejected):
    row={'ticker':'TCB','unit':unit,**{k:None for k in e.READING_FIELDS.split()},'fy2025_parent_pat':value,
         'sources':[{'field':'fy2025_parent_pat','url':'https://issuer.example/statements.pdf','page':page}]}
    doc={'schema':'stocklookup.official_statement_reading.v1','generated_by':'test','readings':[row],'not_found':[]}
    accepted,errors=e.admit_document(doc,filename='reading.json',input_sha256='a'*64)
    if rejected:
        assert not accepted and errors[0]['reason']=='UNIT_ALREADY_NORMALIZED_REQUIRES_REVIEW'
    else:
        assert not errors and accepted[0]['value']==expected


def test_compaction_is_lossless_deterministic_and_within_existing_cap(monkeypatch):
    rows,digest=e.load_snapshot()
    compact=e.build_context(rows,snapshot_sha256=digest,as_of='2026-12-02')
    assert compact['projection']=='LOSSLESS_DOCUMENT_PROVENANCE_DICTIONARY_V1'
    assert len(e.encoded(compact))<=524288
    assert compact==e.build_context(list(reversed(rows)),snapshot_sha256=digest,as_of='2026-12-02')
    # Compare against the exact same projection without compression, not a lossy
    # list of numeric fields. Every citation, reader and field locator must agree.
    monkeypatch.setattr(e,'MAX_BYTES',10**7)
    full=e.build_context(rows,snapshot_sha256=digest,as_of='2026-12-02')
    hydrated=e.expand_context(compact)
    full.pop('context_sha256');hydrated.pop('context_sha256')
    assert hydrated==full
    coverage=compact['coverage']
    assert coverage['retained_observations']==620
    assert coverage['selected_observations']+coverage['omitted_observations']==620
    assert coverage['omitted_observations']==len(coverage['omitted'])==15
    assert coverage['selected_tickers']==52


def test_broken_metadata_or_source_reference_is_rejected():
    rows,digest=e.load_snapshot();context=e.build_context(rows,snapshot_sha256=digest,as_of='2026-12-02')
    bad=copy.deepcopy(context);bad['document_provenance'][next(iter(bad['document_provenance']))]['file']='tampered'
    with pytest.raises(ValueError,match='PROVENANCE_REFERENCE_INVALID'):e.expand_context(bad)
    bad=copy.deepcopy(context);bad['source_attribution'][next(iter(bad['source_attribution']))]='https://wrong.example/doc'
    with pytest.raises(ValueError,match='SOURCE_ATTRIBUTION_REFERENCE_INVALID'):e.expand_context(bad)


def test_selected_ticker_consumers_keep_computed_financials_and_headlines():
    rows,digest=e.load_snapshot()
    prices={t:{'value':20000,'unit':'VND/share','session':'2026-12-02','source_identity':'SYNTHETIC_TEST_PRICE'}
            for t in ('HPG','PAN','POW','SSI','EVF','TCB','VCB')}
    context=e.build_context(rows,snapshot_sha256=digest,as_of='2026-12-02',prices=prices,price_session='2026-12-02')
    records={t:{'methods':{'P/E_TTM':{'value':7},'P/B':{'value':1}},'features':{'parent_pat_ttm':{'value':10,'computed':True}}} for t in prices}
    before=copy.deepcopy(records);e.attach_private_context(records,context)
    for t in prices:
        assert records[t]['methods']==before[t]['methods'] and records[t]['features']==before[t]['features']
        if 'bank_kpi_research_context' in records[t]:
            assert records[t]['bank_kpi_research_context']['computed'] is False
            assert all(isinstance(u,str) for r in records[t]['bank_kpi_research_context']['observations'] for u in r['source_urls'])
    assert e.FAMILY in records['HPG']['research_method_families']
    from stocklookup_core.valuation.provider_research_valuation import project_surface
    assert project_surface(context,'PUBLIC_DASHBOARD')['status']=='WITHHELD'


def test_all_ten_earnings_leads_warn_only_from_recovery_date():
    from stocklookup_core.valuation import current_valuation_denominator_integrity as q
    for t in ('HPG','PAN','POW','NVL','PNJ','FPT','GVR','VIC','VHM','SSI'):
        assert q.non_recurring_research_warnings(t,session='2026-12-01')==[]
        warnings=q.non_recurring_research_warnings(t,session='2026-12-02')
        assert len(warnings)==1 and warnings[0]['never_adjust_multiples'] is True
        methods={'P/E_TTM':{'value':7}}
        q.bind_valuation_consistency(methods,ticker=t,share={},price={},market_cap={},session='2026-12-02')
        assert methods['P/E_TTM']['value']==7
        assert methods['P/E_TTM']['normalized_pe']['value'] is None


def test_versioned_review_metadata_never_overwrites_retained_rows(tmp_path):
    from tests.test_external_research_observations import broker
    source=tmp_path/'input.json'
    source.write_bytes(e.encoded({'schema':'stocklookup.broker_forecast_observation.v1',
        'generated_by':'test','observations':[broker()],'not_found':[]}))
    target,manifest=e.write_snapshot([(source,None)],tmp_path/'config/store')
    pin=tmp_path/'config/pin.json'
    pin.write_bytes(e.encoded({'contract_version':e.CONTRACT,'relative_path':target.relative_to(tmp_path).as_posix(),
        'rows_sha256':manifest['rows_sha256'],'manifest_sha256':e.sha((target/'manifest.json').read_bytes())}))
    original={p.name:p.read_bytes() for p in target.iterdir()}
    first,_=e.write_snapshot([],tmp_path/'config/versions',base_pin=pin,research_conflicts=[{'reason':'A'}])
    second,_=e.write_snapshot([],tmp_path/'config/versions',base_pin=pin,research_conflicts=[{'reason':'B'}])
    assert first!=second
    assert (first/'rows.jsonl').read_bytes()==(second/'rows.jsonl').read_bytes()==original['rows.jsonl']
    assert {p.name:p.read_bytes() for p in target.iterdir()}==original
    assert json.loads((first/'manifest.json').read_bytes())['predecessor_snapshot']==json.loads(pin.read_bytes())
    with pytest.raises(ValueError,match='QUARANTINE_IDENTITY_INVALID'):
        e.write_snapshot([],tmp_path/'config/versions',base_pin=pin,quarantines=[{'observation_id':'unknown'}])
    with pytest.raises(ValueError,match='QUARANTINE_REQUIRES_PREDECESSOR'):
        e.write_snapshot([],tmp_path/'config/versions',quarantines=[{'observation_id':'unknown'}])

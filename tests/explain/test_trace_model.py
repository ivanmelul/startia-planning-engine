import dataclasses

import pytest

from planning.explain import CandidateTrace, Rejection


def _cand(rejection=None):
    return CandidateTrace("L1", 0, None, None, 10.0, rejection, 100.0, 1, 1, {}, False, ())


def test_a_candidate_is_valid_exactly_when_it_has_no_rejection():
    assert _cand().valid is True
    assert _cand(Rejection("ship_date", "A", "L1", 30.0, 20.0)).valid is False


def test_the_record_is_immutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        _cand().line_id = "L2"

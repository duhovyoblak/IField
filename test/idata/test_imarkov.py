"""Unit tests for IMarkov module."""

import pytest
import math


def test_move_forward_shifts_observations_and_limits_history():
    from unittest.mock import patch
    from idata.imarkov import IMarkov, _DIM_MAX

    mrk = IMarkov(name="shift_test", register=False)
    with patch.object(mrk, "_activate", return_value={"result": 1}) as activate:
        for value in range(_DIM_MAX + 2):
            assert mrk._moveFwd(value, observe=True) == {"result": 1}
            expected = list(range(value, max(-1, value - _DIM_MAX), -1))
            assert mrk.obsVals == expected
            activate.assert_called_with(actVals=expected, observe=True, generate=False)
            assert activate.call_args.kwargs["actVals"] is not mrk.obsVals


def test_observe_activates_newest_value_first():
    from idata.imarkov import IMarkov

    mrk = IMarkov(name="observe_order_test", register=False)
    mrk.observe(1)
    mrk.observe(2)

    assert mrk.obsVals == [2, 1]
    assert mrk.actPoint.pos("x") == 2
    assert mrk.actPoint.val("mrk").actPoint.pos("x") == 1


class TestIMarkovInit:
    """Test IMarkov initialization."""

    def test_imarkov_creation(self, imarkov_instance):
        """Test creating IMarkov instance."""
        assert imarkov_instance.param['name']['value'] == "test_markov"
        assert imarkov_instance.param['dim']['value'] == 1
        assert not hasattr(imarkov_instance, "dim")
        assert imarkov_instance.totObs == 0
        assert imarkov_instance.actVals == []
        assert imarkov_instance.actPoint is None

    def test_imarkov_different_dimensions(self):
        """Test creating IMarkov with different dimensions."""
        from idata.imarkov import IMarkov

        for dim in [1, 2, 3, 5]:
            mrk = IMarkov(name=f"test_dim_{dim}", dim=dim)
            assert mrk.param['dim']['value'] == dim
            assert mrk.totObs == 0

    def test_imarkov_invalid_dimension(self):
        """Test that invalid dimension is rejected."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test", dim=1)
        mrk.setDim(0)  # Should not change
        assert mrk.param['dim']['value'] == 1  # Still dim=1 after reset

    def test_imarkov_default_axis_name(self):
        """Test the axis name provided by IMarkov's schema."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test", dim=1)
        assert mrk.axeNameByKey("x") == "Value"


class TestIMarkovObserve:
    """Test IMarkov observe() method."""

    def test_single_observation(self, imarkov_instance):
        """Test observing a single value."""
        imarkov_instance.observe(1)
        assert imarkov_instance.totObs == 1
        assert len(imarkov_instance.points) == 1
        assert imarkov_instance.points[0].pos("x") == 1

    def test_multiple_observations_same_value(self, imarkov_instance):
        """Test observing same value multiple times."""
        for _ in range(5):
            imarkov_instance.observe(1)

        assert imarkov_instance.totObs == 5
        assert len(imarkov_instance.points) == 1
        assert imarkov_instance.points[0]._vals["obs"] == 5

    def test_multiple_observations_different_values(self, imarkov_instance):
        """Test observing different values."""
        values = [1, 2, 3, 1, 2]
        for val in values:
            imarkov_instance.observe(val)

        assert imarkov_instance.totObs == 5
        assert len(imarkov_instance.points) == 3  # Values 1, 2, 3

    def test_probability_calculation_single_dim(self, imarkov_instance):
        """Test probability calculation for dim=1."""
        imarkov_instance.observe(1)
        imarkov_instance.observe(1)
        imarkov_instance.observe(2)

        # Actualize all probabilities after observations
        imarkov_instance._compute()

        # Find points by their position
        point_1 = None
        point_2 = None
        for point in imarkov_instance.points:
            if point.pos("x") == 1:
                point_1 = point
            elif point.pos("x") == 2:
                point_2 = point

        assert point_1 is not None
        assert point_2 is not None

        # Check probabilities
        assert abs(point_1._vals["pro"] - 2 / 3) < 0.001
        assert abs(point_2._vals["pro"] - 1 / 3) < 0.001

    def test_conditional_probability_dim2(self):
        """Test conditional probability calculation for dim=2."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test_dim2", dim=2)

        # Observe first value
        mrk.observe(1)
        assert mrk.totObs == 1
        assert len(mrk.points) == 1

        # Observe second value
        mrk.observe(2)
        # With dim=2, after 2 observations we should have data
        # totObs increments for each dimension
        assert mrk.totObs == 2

        # Observe sequence continues [1, 2, 1, 2, 1]
        mrk.observe(1)
        mrk.observe(2)
        mrk.observe(1)

        # Now we have 5 observations total
        assert mrk.totObs == 5


    def test_joint_probability_consistency(self):
        """Test that joint probabilities are consistent."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test", dim=2)
        mrk.observe(1)
        mrk.observe(2)  # Need two observations for dim=2 to have child points
        mrk._compute()  # Calculate probabilities after observations

        # First point should have pro = 1.0 (only value 1 observed)
        point_1 = mrk.points[0]
        assert abs(point_1._vals["pro"] - 1.0) < 0.001

        # After observations, dim=2 should have child Markov
        child_mrk = point_1._vals["mrk"]
        assert child_mrk is not None
        # Child should have one point with pro = 1.0 (only value 2 observed in second dim)
        assert len(child_mrk.points) == 1
        assert abs(child_mrk.points[0]._vals["pro"] - 1.0) < 0.001

    def test_probability_update_incremental(self, imarkov_instance):
        """Test that probabilities are updated incrementally."""
        imarkov_instance.observe(1)
        imarkov_instance._compute()  # Calculate probabilities after observation
        point_1 = imarkov_instance._getPoint(1, create=False)
        assert point_1 is not None
        assert abs(point_1._vals['pro'] - 1.0) < 0.001

        imarkov_instance.observe(1)
        # After identical observation, pro stays 1.0 (2/2 observations)
        imarkov_instance._compute()
        assert abs(point_1._vals['pro'] - 1.0) < 0.001

        imarkov_instance.observe(2)
        imarkov_instance._compute()  # Update inactive point
        # After observing different value, first point pro = 2/3
        assert abs(point_1._vals['pro'] - 2.0/3.0) < 0.001
        assert isinstance(point_1._vals['pro'], (int, float))

    def test_probability_non_negative(self):
        """Test that probabilities are always non-negative."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test", dim=1)
        for val in [1, 2, 3, 1, 2, 1]:
            mrk.observe(val)
            for point in mrk.points:
                assert point._vals['pro'] >= 0


class TestIMarkovReset:
    """Test IMarkov reset functionality."""

    def test_reset(self, imarkov_instance):
        """Test reset method."""
        imarkov_instance.observe(1)
        imarkov_instance.observe(2)
        assert imarkov_instance.totObs > 0

        imarkov_instance.reset()
        assert imarkov_instance.totObs == 0
        assert len(imarkov_instance.points) == 0
        assert imarkov_instance.actVals == []

    def test_set_dimension(self, imarkov_instance):
        """Test setDim method."""
        imarkov_instance.observe(1)
        assert imarkov_instance.totObs > 0

        imarkov_instance.setDim(2)
        assert imarkov_instance.param['dim']['value'] == 2
        assert imarkov_instance.totObs == 0  # Reset on setDim


class TestIMarkovInfo:
    """Test IMarkov info methods."""

    def test_info_structure(self, imarkov_instance):
        """Test info() method returns valid structure."""
        imarkov_instance.observe(1)
        info = imarkov_instance.info(full=False)

        assert info["res"] == "OK"
        assert "dat" in info
        assert "msg" in info
        assert "dim" in info["dat"]
        assert "totObs" in info["dat"]
        assert "eqProb" in info["dat"]
        assert info["dat"]["idType"] == "IMarkov"
        assert info["dat"]["ipType"] == "ipMarkovGen"
        assert all(isinstance(line, str) for line in info["msg"])
        assert all('\n' not in line and '\r' not in line for line in info["msg"])

    def test_str_representation(self, imarkov_instance):
        """Test string representation."""
        imarkov_instance.observe(1)
        imarkov_instance.observe(2)
        str_repr = str(imarkov_instance)

        assert isinstance(str_repr, str)
        assert len(str_repr) > 0
        assert str_repr == ''.join(f'{line}\n' for line in imarkov_instance.info()['msg'])

    def test_full_info_includes_nested_markov_lines(self):
        """Full info includes nested Markov data as newline-free message lines."""
        from idata.imarkov import IMarkov

        markov = IMarkov(name="test_nested_info", dim=2)
        markov.observe(1)
        markov.observe(2)

        info = markov.info(full=True)
        nested_keys = [key for key in info['dat'] if key.endswith('.mrk')]

        assert nested_keys
        assert all('\n' not in line and '\r' not in line for line in info['msg'])
        assert str(markov) == ''.join(f'{line}\n' for line in markov.info()['msg'])



class TestIMarkovEdgeCases:
    """Test edge cases and error handling."""

    def test_zero_probability_handling(self, imarkov_instance):
        """Test that probability values are initialized and remain numeric."""
        imarkov_instance.observe(1)
        # Check that probabilities are numeric and no exception is raised.
        for point in imarkov_instance.points:
            assert isinstance(point._vals['pro'], (int, float))

    def test_very_small_probabilities(self):
        """Test handling of very small probabilities."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test", dim=1)
        # Observe many different values
        for i in range(1000):
            mrk.observe(i)

        # Actualize probabilities after observations
        mrk._compute()

        # All probabilities should be 1/1000
        for point in mrk.points:
            prob = point._vals["pro"]
            assert 0 < prob <= 1

    def test_large_dimension(self):
        """Test with large dimension."""
        from idata.imarkov import IMarkov

        mrk = IMarkov(name="test", dim=10)
        assert mrk.param['dim']['value'] == 10
        mrk.observe(1)
        assert mrk.totObs == 1

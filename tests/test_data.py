"""Tests for file parsing, background mapping and the determination of the moment."""
import numpy as np
import pytest

from conftest import CONSTANTS, POINTS, write_mpms3, write_mpms5
from src.data import Measurement, MPMS3RawDataFile, MPMSRawDataFile

MOMENTS = [p[2] for p in POINTS]


@pytest.mark.parametrize("direct", [True, False])
def test_background_subtraction_recovers_moment(mpms3_files, direct):
    m = Measurement(*mpms3_files, CONSTANTS["MPMS3"], "MPMS3", direct)
    np.testing.assert_allclose(m.moment, MOMENTS, rtol=5e-3)
    np.testing.assert_allclose(m.moment_fixed_ctr, MOMENTS, rtol=5e-3)


def test_mpms3_header(mpms3_files):
    rdf = MPMS3RawDataFile(mpms3_files[0])
    assert (rdf.sample_mass, rdf.sample_holder, rdf.sample_holder_detail) == ("10", "Quartz", "Standard")
    assert rdf.sample_density is None


def test_density_and_molar_mass_survive_reload(mpms3_files, tmp_path):
    for rdf in (MPMS3RawDataFile(mpms3_files[0]),
                MPMSRawDataFile(write_mpms5(tmp_path / "a.dc.raw", POINTS))):
        rdf.set_sample_density(6.5)
        rdf.set_sample_density(7.5)
        rdf.set_sample_molar_mass(123.4)
        again = type(rdf)(rdf.filename)
        assert (float(again.sample_density), float(again.sample_molar_mass)) == (7.5, 123.4)


def test_jump_at_start_of_scan_is_removed_completely(tmp_path):
    clean = MPMS3RawDataFile(write_mpms3(tmp_path / "a.rw.dat", POINTS[:1]))[0]
    jump = MPMS3RawDataFile(write_mpms3(tmp_path / "b.rw.dat", POINTS[:1], jump_after=4))[0]
    assert jump.jump_corrected and not clean.jump_corrected
    np.testing.assert_allclose(jump.raw_voltage, clean.raw_voltage, atol=0.02)


def test_indirect_mapping_uses_closest_negative_field(tmp_path):
    sample = write_mpms3(tmp_path / "s.rw.dat", [(10.0, -1000.0, 1e-4)])
    background = write_mpms3(tmp_path / "b.rw.dat", [(10.0, H, 0) for H in (-1001.5, -1000.1, -998.5)], False)
    m = Measurement(sample, background, CONSTANTS["MPMS3"], "MPMS3", False)
    assert m[0].background_rdp.field == -1000.1


def test_direct_mapping_counts_samples_without_background(tmp_path):
    sample = write_mpms3(tmp_path / "s.rw.dat", POINTS)
    background = write_mpms3(tmp_path / "b.rw.dat", POINTS[:4], False)
    m = Measurement(sample, background, CONSTANTS["MPMS3"], "MPMS3", True)
    assert (len(m), m.nr_not_matching_datapoints) == (4, 2)


def test_closest_datapoint_with_constant_field(mpms3_files):
    m = Measurement(*mpms3_files, CONSTANTS["MPMS3"])
    index = m.get_closest_datapoint_subset(1000.0, MOMENTS[4], np.arange(len(m)),
                                           temperature_dependent=False, return_index=True)
    assert index == 4


def test_mpms5_moment_and_header(tmp_path):
    m = Measurement(write_mpms5(tmp_path / "a.dc.raw", POINTS), None, CONSTANTS["MPMS"], "MPMS")
    np.testing.assert_allclose(m.moment, MOMENTS, rtol=1e-3)
    rdf = m.sample_rdf
    assert (rdf.sample_material, rdf.sample_mass, rdf.sample_comment) == ("Test", "4.000", "H perp c")
    assert (rdf[0].device, rdf[0].pos_shift) == ("MPMS", 0.0)


@pytest.mark.parametrize("jump_after", [4, 30])
def test_mpms5_jump_correction_acts_on_voltage(tmp_path, jump_after):
    clean = MPMSRawDataFile(write_mpms5(tmp_path / "a.dc.raw", POINTS[:1]))[0]
    jump = MPMSRawDataFile(write_mpms5(tmp_path / "b.dc.raw", POINTS[:1], jump_after))[0]
    assert jump.jump_corrected and jump.temperature == clean.temperature
    offset = jump.raw_voltage - clean.raw_voltage
    np.testing.assert_allclose(offset, offset[0], atol=0.01)

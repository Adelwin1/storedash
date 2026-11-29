import math

from app.services.road_matrix import (
    _calibrated_duration_seconds,
)


def test_urban_calibration_prevents_unrealistic_fast_route():
    # 6.28 km at the 24 km/h Kumasi bootstrap reference is
    # approximately 15.7 minutes. A public-OSRM estimate of
    # 8 minutes should therefore be raised to the urban floor.
    calibrated = _calibrated_duration_seconds(
        distance_meters=6280.0,
        osrm_duration_seconds=8.0 * 60.0,
    )

    assert math.isclose(
        calibrated / 60.0,
        15.7,
        abs_tol=0.1,
    )


def test_calibration_keeps_slower_osrm_route_with_small_buffer():
    calibrated = _calibrated_duration_seconds(
        distance_meters=6280.0,
        osrm_duration_seconds=20.0 * 60.0,
    )

    assert math.isclose(
        calibrated / 60.0,
        21.6,
        abs_tol=0.1,
    )

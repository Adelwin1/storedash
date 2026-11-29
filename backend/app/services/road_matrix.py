from __future__ import annotations

from dataclasses import (
    asdict,
    dataclass,
)

import json
import math
import ssl
import urllib.request

import certifi


OSRM_BASE = (
    "https://router.project-osrm.org"
)

MAX_MATRIX_POINTS = 60

# Public OSRM is distance-aware but not traffic-aware. In dense Kumasi
# operations it can materially understate elapsed driving time.
#
# Until StoreDash has enough observed route history or a live-traffic
# provider, use a conservative urban calibration shared by BOTH
# customer quoting and dispatch planning.
URBAN_REFERENCE_SPEED_KPH = 24.0
OSRM_TIME_SAFETY_MULTIPLIER = 1.08


@dataclass(
    frozen=True
)
class RoadPoint:
    key: str
    latitude: float
    longitude: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(
    frozen=True
)
class RoadMatrix:
    points: tuple[
        RoadPoint,
        ...
    ]

    distance_meters: tuple[
        tuple[
            float,
            ...
        ],
        ...
    ]

    duration_seconds: tuple[
        tuple[
            float,
            ...
        ],
        ...
    ]

    provider: str

    # Public OSRM does NOT provide live traffic.
    traffic_aware: bool

    def to_dict(self) -> dict:
        return {
            "points": [
                point.to_dict()
                for point in self.points
            ],

            "distance_meters": [
                list(row)
                for row
                in self.distance_meters
            ],

            "duration_seconds": [
                list(row)
                for row
                in self.duration_seconds
            ],

            "provider":
                self.provider,

            "traffic_aware":
                self.traffic_aware,
        }


def _matrix_value(
    value,
) -> float:

    if value is None:
        return float("inf")

    return float(value)


def _calibrated_duration_seconds(
    *,
    distance_meters: float,
    osrm_duration_seconds: float,
) -> float:
    """
    Bootstrap urban travel-time calibration for Kumasi launch routes.

    Public OSRM does not include live congestion. We therefore keep the
    OSRM route geometry but do not allow its travel time to imply an
    unrealistically high urban average speed.

    The calibration is deliberately centralized here so quote pricing
    and dispatch use the same road-time facts.
    """

    if (
        not math.isfinite(
            distance_meters
        )
        or
        not math.isfinite(
            osrm_duration_seconds
        )
    ):
        return float("inf")

    if distance_meters <= 0:
        return 0.0

    speed_floor_seconds = (
        distance_meters
        / (
            URBAN_REFERENCE_SPEED_KPH
            * 1000.0
            / 3600.0
        )
    )

    osrm_buffered_seconds = (
        max(
            osrm_duration_seconds,
            0.0,
        )
        * OSRM_TIME_SAFETY_MULTIPLIER
    )

    return max(
        speed_floor_seconds,
        osrm_buffered_seconds,
    )


def get_road_matrix(
    points: list[
        RoadPoint
    ],
) -> RoadMatrix:
    """
    Gets road distance/time between every pair of points.

    The planner is deliberately separate from OSRM so StoreDash
    can later replace this provider with a traffic-aware provider
    without rewriting the batching algorithm.
    """

    if len(points) < 2:
        raise ValueError(
            "Road matrix needs at least two points."
        )

    if (
        len(points)
        > MAX_MATRIX_POINTS
    ):
        raise ValueError(
            "Too many route points for one matrix request. "
            f"Maximum supported by StoreDash right now: "
            f"{MAX_MATRIX_POINTS}."
        )

    coordinates = ";".join(
        (
            f"{float(point.longitude):.7f},"
            f"{float(point.latitude):.7f}"
        )
        for point in points
    )

    url = (
        f"{OSRM_BASE}"
        f"/table/v1/driving/"
        f"{coordinates}"
        "?annotations=duration,distance"
    )

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent":
                "StoreDash-MVP/1.0 "
                "(internal logistics application)",
        },
    )

    context = (
        ssl.create_default_context(
            cafile=
                certifi.where()
        )
    )

    with urllib.request.urlopen(
        request,
        timeout=20,
        context=context,
    ) as response:

        data = json.loads(
            response
            .read()
            .decode(
                "utf-8"
            )
        )

    if data.get("code") != "Ok":
        raise ValueError(
            "Road-matrix request failed: "
            f"{data.get('code', 'unknown')}"
        )

    raw_distances = (
        data.get("distances")
    )

    raw_durations = (
        data.get("durations")
    )

    if (
        not raw_distances
        or
        not raw_durations
    ):
        raise ValueError(
            "Road service returned no usable matrix."
        )

    distances = tuple(
        tuple(
            _matrix_value(
                value
            )
            for value
            in row
        )
        for row
        in raw_distances
    )

    raw_duration_values = tuple(
        tuple(
            _matrix_value(
                value
            )
            for value
            in row
        )
        for row
        in raw_durations
    )

    durations = tuple(
        tuple(
            _calibrated_duration_seconds(
                distance_meters=
                    distances[
                        row_index
                    ][
                        column_index
                    ],

                osrm_duration_seconds=
                    raw_duration_values[
                        row_index
                    ][
                        column_index
                    ],
            )
            for column_index
            in range(
                len(
                    points
                )
            )
        )
        for row_index
        in range(
            len(
                points
            )
        )
    )

    return RoadMatrix(
        points=
            tuple(points),

        distance_meters=
            distances,

        duration_seconds=
            durations,

        provider=
            "osrm-kumasi-bootstrap-v1",

        traffic_aware=
            False,
    )

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

from app.config import get_settings

EARTH_RADIUS_METERS = 6_371_000.0


def haversine_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance in metres between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_METERS * c, 2)


@dataclass
class GpsVerificationResult:
    passed: bool
    status: str  # "Passed" | "Failed Verification" | "Pending Retry"
    reason: Optional[str]
    college_distance_before: float
    college_distance_after: float
    distance_between_captures: float
    allowed_radius_meters: float
    same_location_max_meters: float
    max_accuracy_meters: float

    def to_dict(self) -> dict:
        return asdict(self)


def verify_gps_captures(
    *,
    college_lat: float,
    college_lon: float,
    allowed_radius_meters: float,
    before_lat: float,
    before_lon: float,
    before_accuracy: Optional[float],
    before_timestamp: datetime,
    after_lat: float,
    after_lon: float,
    after_accuracy: Optional[float],
    after_timestamp: datetime,
) -> GpsVerificationResult:
    """Validate before/after GPS coordinates against the college geofence and same-location rule."""
    settings = get_settings()
    max_accuracy = float(settings.MAX_GPS_ACCURACY_METERS)
    same_loc_max = float(settings.SAME_LOCATION_MAX_DISTANCE_METERS)

    dist_before = haversine_distance_meters(college_lat, college_lon, before_lat, before_lon)
    dist_after = haversine_distance_meters(college_lat, college_lon, after_lat, after_lon)
    dist_between = haversine_distance_meters(before_lat, before_lon, after_lat, after_lon)

    def _fail(status_label: str, reason: str) -> GpsVerificationResult:
        return GpsVerificationResult(
            passed=False,
            status=status_label,
            reason=reason,
            college_distance_before=dist_before,
            college_distance_after=dist_after,
            distance_between_captures=dist_between,
            allowed_radius_meters=float(allowed_radius_meters),
            same_location_max_meters=same_loc_max,
            max_accuracy_meters=max_accuracy,
        )

    # Coordinate range sanity
    for label, lat, lon in [
        ("Before photo", before_lat, before_lon),
        ("After photo", after_lat, after_lon),
    ]:
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0) or (lat == 0.0 and lon == 0.0):
            return _fail(
                "Pending Retry",
                f"{label} GPS coordinates are missing or invalid. Please retry with location enabled.",
            )

    # Accuracy threshold check
    if before_accuracy is not None and before_accuracy > max_accuracy:
        return _fail(
            "Pending Retry",
            f"Before-photo GPS accuracy ({before_accuracy:.1f} m) exceeds the {max_accuracy:.0f} m threshold. Move to an open area and retry.",
        )
    if after_accuracy is not None and after_accuracy > max_accuracy:
        return _fail(
            "Pending Retry",
            f"After-photo GPS accuracy ({after_accuracy:.1f} m) exceeds the {max_accuracy:.0f} m threshold. Move to an open area and retry.",
        )

    # Timestamp sanity check
    b_ts = before_timestamp if before_timestamp.tzinfo else before_timestamp.replace(tzinfo=timezone.utc)
    a_ts = after_timestamp if after_timestamp.tzinfo else after_timestamp.replace(tzinfo=timezone.utc)
    if a_ts < b_ts:
        return _fail(
            "Failed Verification",
            "After-activity capture timestamp cannot be earlier than the before-activity capture timestamp.",
        )

    # College geofence check (both photos must be within registered college radius)
    if dist_before > allowed_radius_meters or dist_after > allowed_radius_meters:
        return _fail(
            "Failed Verification",
            (
                "Your activity was captured outside your college's permitted area. "
                f"Before photo is {dist_before:.1f} m and After photo is {dist_after:.1f} m from campus "
                f"(allowed radius: {allowed_radius_meters:.0f} m). Please perform the activity within the approved location."
            ),
        )

    # Same-location proximity check
    if dist_between > same_loc_max:
        return _fail(
            "Failed Verification",
            (
                f"Before and After photographs were captured {dist_between:.1f} m apart, exceeding the "
                f"{same_loc_max:.0f} m same-location limit. Both photographs must document the same spot."
            ),
        )

    return GpsVerificationResult(
        passed=True,
        status="Passed",
        reason=None,
        college_distance_before=dist_before,
        college_distance_after=dist_after,
        distance_between_captures=dist_between,
        allowed_radius_meters=float(allowed_radius_meters),
        same_location_max_meters=same_loc_max,
        max_accuracy_meters=max_accuracy,
    )

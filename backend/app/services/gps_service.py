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


def _is_valid_coord(lat: Optional[float], lon: Optional[float]) -> bool:
    if lat is None or lon is None:
        return False
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return False
    if lat == 0.0 and lon == 0.0:
        return False
    return True


@dataclass
class GpsVerificationResult:
    passed: bool
    status: str  # "Passed" | "Failed Verification"
    reason: Optional[str]
    college_distance_before: Optional[float]
    college_distance_after: Optional[float]
    distance_between_captures: Optional[float]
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
    before_lat: Optional[float],
    before_lon: Optional[float],
    before_accuracy: Optional[float],
    before_timestamp: datetime,
    after_lat: Optional[float],
    after_lon: Optional[float],
    after_accuracy: Optional[float],
    after_timestamp: datetime,
    max_accuracy_meters: Optional[float] = None,
) -> GpsVerificationResult:
    """Validate before/after GPS coordinates separately against the college geofence and same-location rule."""
    settings = get_settings()
    max_accuracy = (
        float(max_accuracy_meters)
        if max_accuracy_meters is not None
        else float(settings.MAX_GPS_ACCURACY_METERS)
    )
    same_loc_max = float(settings.SAME_LOCATION_MAX_DISTANCE_METERS)

    if not _is_valid_coord(before_lat, before_lon):
        return GpsVerificationResult(
            passed=False,
            status="Failed Verification",
            reason="Before-photo GPS coordinates are missing or invalid. Please enable location services and capture again.",
            college_distance_before=None,
            college_distance_after=None,
            distance_between_captures=None,
            allowed_radius_meters=float(allowed_radius_meters),
            same_location_max_meters=same_loc_max,
            max_accuracy_meters=max_accuracy,
        )

    if not _is_valid_coord(after_lat, after_lon):
        dist_b = haversine_distance_meters(college_lat, college_lon, float(before_lat), float(before_lon))
        return GpsVerificationResult(
            passed=False,
            status="Failed Verification",
            reason="After-photo GPS coordinates are missing or invalid. Please enable location services and capture again.",
            college_distance_before=dist_b,
            college_distance_after=None,
            distance_between_captures=None,
            allowed_radius_meters=float(allowed_radius_meters),
            same_location_max_meters=same_loc_max,
            max_accuracy_meters=max_accuracy,
        )

    b_lat, b_lon = float(before_lat), float(before_lon)
    a_lat, a_lon = float(after_lat), float(after_lon)

    dist_before = haversine_distance_meters(college_lat, college_lon, b_lat, b_lon)
    dist_after = haversine_distance_meters(college_lat, college_lon, a_lat, a_lon)
    dist_between = haversine_distance_meters(b_lat, b_lon, a_lat, a_lon)

    def _fail(reason: str) -> GpsVerificationResult:
        return GpsVerificationResult(
            passed=False,
            status="Failed Verification",
            reason=reason,
            college_distance_before=dist_before,
            college_distance_after=dist_after,
            distance_between_captures=dist_between,
            allowed_radius_meters=float(allowed_radius_meters),
            same_location_max_meters=same_loc_max,
            max_accuracy_meters=max_accuracy,
        )

    # Accuracy threshold check (separate for before & after)
    if before_accuracy is not None and before_accuracy > max_accuracy:
        return _fail(
            f"GPS accuracy is insufficient: Before-photo accuracy ({before_accuracy:.1f} m) exceeds the {max_accuracy:.0f} m threshold. Move to an open area and capture again."
        )
    if after_accuracy is not None and after_accuracy > max_accuracy:
        return _fail(
            f"GPS accuracy is insufficient: After-photo accuracy ({after_accuracy:.1f} m) exceeds the {max_accuracy:.0f} m threshold. Move to an open area and capture again."
        )

    # Timestamp sanity & 30-minute Before-to-After validity window check
    b_ts = before_timestamp if before_timestamp.tzinfo else before_timestamp.replace(tzinfo=timezone.utc)
    a_ts = after_timestamp if after_timestamp.tzinfo else after_timestamp.replace(tzinfo=timezone.utc)
    if a_ts < b_ts:
        return _fail(
            "After-activity capture timestamp cannot be earlier than the before-activity capture timestamp."
        )
    max_window_minutes = int(settings.BEFORE_AFTER_MAX_MINUTES)
    elapsed_seconds = (a_ts - b_ts).total_seconds()
    if elapsed_seconds > max_window_minutes * 60:
        return _fail(
            f"The {max_window_minutes}-minute validity window between Before and After photos has expired "
            f"({elapsed_seconds / 60:.1f} minutes elapsed). Please capture a fresh Before Activity photo."
        )

    # College geofence check (both photos must be within registered college radius)
    if dist_before > allowed_radius_meters or dist_after > allowed_radius_meters:
        return _fail(
            "Location is outside the college area. "
            f"Before photo is {dist_before:.1f} m and After photo is {dist_after:.1f} m from campus "
            f"(allowed radius: {allowed_radius_meters:.0f} m). Please perform the activity within the approved campus perimeter."
        )

    # Same-location proximity check (factoring in reported GPS uncertainty so standing in the same spot
    # does not falsely fail due to normal Wi-Fi/indoor coordinate jitter)
    uncertainty_allowance = 0.5 * (
        (float(before_accuracy) if before_accuracy is not None else 0.0)
        + (float(after_accuracy) if after_accuracy is not None else 0.0)
    )
    effective_same_loc_max = min(250.0, same_loc_max + uncertainty_allowance)
    if dist_between > effective_same_loc_max:
        return GpsVerificationResult(
            passed=False,
            status="Failed Verification",
            reason=(
                f"Before and After photographs were captured {dist_between:.1f} m apart, exceeding the "
                f"{effective_same_loc_max:.0f} m same-location limit (base {same_loc_max:.0f} m + GPS accuracy buffer). "
                "Both photographs must document the same spot."
            ),
            college_distance_before=dist_before,
            college_distance_after=dist_after,
            distance_between_captures=dist_between,
            allowed_radius_meters=float(allowed_radius_meters),
            same_location_max_meters=round(effective_same_loc_max, 1),
            max_accuracy_meters=max_accuracy,
        )

    return GpsVerificationResult(
        passed=True,
        status="Passed",
        reason=None,
        college_distance_before=dist_before,
        college_distance_after=dist_after,
        distance_between_captures=dist_between,
        allowed_radius_meters=float(allowed_radius_meters),
        same_location_max_meters=round(effective_same_loc_max, 1),
        max_accuracy_meters=max_accuracy,
    )

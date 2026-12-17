const EARTH_RADIUS_METERS = 6371000;

export function haversineMeters(lat1, lon1, lat2, lon2) {
  if (
    lat1 == null ||
    lon1 == null ||
    lat2 == null ||
    lon2 == null ||
    Number.isNaN(Number(lat1)) ||
    Number.isNaN(Number(lon1)) ||
    Number.isNaN(Number(lat2)) ||
    Number.isNaN(Number(lon2))
  ) {
    return null;
  }

  const toRad = (deg) => (deg * Math.PI) / 180;
  const phi1 = toRad(Number(lat1));
  const phi2 = toRad(Number(lat2));
  const dPhi = toRad(Number(lat2) - Number(lat1));
  const dLambda = toRad(Number(lon2) - Number(lon1));

  const a =
    Math.sin(dPhi / 2) ** 2 +
    Math.cos(phi1) * Math.cos(phi2) * Math.sin(dLambda / 2) ** 2;
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return Math.round(EARTH_RADIUS_METERS * c * 10) / 10;
}

export function formatCoords(lat, lon) {
  if (lat == null || lon == null) return "Unavailable";
  return `${Number(lat).toFixed(5)}, ${Number(lon).toFixed(5)}`;
}

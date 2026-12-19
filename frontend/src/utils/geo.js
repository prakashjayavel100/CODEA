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

export function getReadableGeolocationError(err) {
  if (!err) return "Unable to retrieve GPS location.";
  if (err.code === 1) {
    return "Location permission was denied. Please allow location access in your browser site settings and try again.";
  }
  if (err.code === 2) {
    return "Device location is currently unavailable. Check OS Location Services or step near a window/outdoors.";
  }
  if (err.code === 3) {
    return "GPS request timed out. Please try again in an open area or check device location services.";
  }
  return err.message || "Failed to acquire GPS coordinates.";
}

export function getEffectiveSameLocationLimit(beforeAcc, afterAcc, baseLimit = 50) {
  const b = beforeAcc != null && !Number.isNaN(Number(beforeAcc)) ? Number(beforeAcc) : 0;
  const a = afterAcc != null && !Number.isNaN(Number(afterAcc)) ? Number(afterAcc) : 0;
  return Math.round(Math.min(250, baseLimit + 0.5 * (b + a)));
}

function requestSinglePosition(options) {
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(resolve, reject, options);
  });
}

function sampleBestHighAccuracyPosition({ sampleMs = 3500, targetAccuracy = 25, timeoutMs = 8000 } = {}) {
  return new Promise((resolve, reject) => {
    let best = null;
    let settled = false;
    let watchId = null;
    let sampleTimer = null;
    let hardTimer = null;

    const cleanup = () => {
      if (watchId != null && typeof navigator.geolocation.clearWatch === "function") {
        navigator.geolocation.clearWatch(watchId);
        watchId = null;
      }
      if (sampleTimer) clearTimeout(sampleTimer);
      if (hardTimer) clearTimeout(hardTimer);
    };

    const finishWithBest = () => {
      if (settled) return;
      settled = true;
      cleanup();
      if (best) {
        resolve(best);
      } else {
        const timeoutErr = new Error("High-accuracy GPS timed out.");
        timeoutErr.code = 3;
        reject(timeoutErr);
      }
    };

    hardTimer = setTimeout(finishWithBest, timeoutMs);

    watchId = navigator.geolocation.watchPosition(
      (pos) => {
        if (settled) return;
        const acc = pos?.coords?.accuracy ?? Number.POSITIVE_INFINITY;
        const bestAcc = best?.coords?.accuracy ?? Number.POSITIVE_INFINITY;
        if (!best || acc < bestAcc) {
          best = pos;
        }
        if (acc <= targetAccuracy) {
          finishWithBest();
          return;
        }
        if (!sampleTimer) {
          sampleTimer = setTimeout(finishWithBest, sampleMs);
        }
      },
      (err) => {
        if (settled) return;
        if (err?.code === 1) {
          settled = true;
          cleanup();
          reject(err);
          return;
        }
        if (!best) {
          settled = true;
          cleanup();
          reject(err);
        } else {
          finishWithBest();
        }
      },
      {
        enableHighAccuracy: true,
        timeout: timeoutMs,
        maximumAge: 0,
      }
    );
  });
}

export async function getBestEffortCurrentPosition() {
  if (typeof navigator === "undefined" || !navigator.geolocation) {
    const unsupported = new Error(
      "Geolocation is not supported by this browser. Use localhost or HTTPS in a modern browser."
    );
    unsupported.code = 0;
    throw unsupported;
  }

  try {
    const pos = await sampleBestHighAccuracyPosition();
    return {
      latitude: pos.coords.latitude,
      longitude: pos.coords.longitude,
      accuracy: pos.coords.accuracy ?? null,
      timestamp: new Date(pos.timestamp || Date.now()).toISOString(),
      fallbackUsed: false,
    };
  } catch (err) {
    if (err?.code === 1) {
      const denied = new Error(getReadableGeolocationError(err));
      denied.code = 1;
      throw denied;
    }

    try {
      const fallbackPos = await requestSinglePosition({
        enableHighAccuracy: false,
        timeout: 12000,
        maximumAge: 60000,
      });
      return {
        latitude: fallbackPos.coords.latitude,
        longitude: fallbackPos.coords.longitude,
        accuracy: fallbackPos.coords.accuracy ?? null,
        timestamp: new Date(fallbackPos.timestamp || Date.now()).toISOString(),
        fallbackUsed: true,
      };
    } catch (fallbackErr) {
      const wrapped = new Error(getReadableGeolocationError(fallbackErr));
      wrapped.code = fallbackErr?.code ?? 0;
      throw wrapped;
    }
  }
}

export async function reverseGeocodeCoords(lat, lng) {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 4500);
    const url = `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(
      lat
    )}&lon=${encodeURIComponent(lng)}`;
    const res = await fetch(url, { signal: controller.signal });
    clearTimeout(timer);
    if (!res.ok) return null;
    const data = await res.json();
    const addr = data?.address || {};
    const cityCandidate =
      addr.city || addr.town || addr.village || addr.municipality || addr.county || addr.state_district || "";
    const stateCandidate = addr.state || "";
    const streetParts = [addr.amenity, addr.building, addr.road, addr.suburb, addr.neighbourhood]
      .filter(Boolean)
      .slice(0, 3);
    const fullAddress =
      streetParts.length > 0
        ? streetParts.join(", ")
        : (data?.display_name || "").split(",").slice(0, 3).join(",").trim();

    return {
      address: fullAddress.trim().slice(0, 220),
      city: String(cityCandidate).trim().slice(0, 90),
      state: String(stateCandidate).trim().slice(0, 90),
    };
  } catch {
    return null;
  }
}

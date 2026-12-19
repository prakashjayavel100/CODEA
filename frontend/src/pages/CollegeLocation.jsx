import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Crosshair, MapPin, Save, Search } from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import CollegeMap from "../components/maps/CollegeMap";
import { useAuth } from "../context/AuthContext";
import { collegeApi, extractErrorMessage } from "../services/api";
import {
  formatCoords,
  getBestEffortCurrentPosition,
  reverseGeocodeCoords,
} from "../utils/geo";

export default function CollegeLocation() {
  const { refreshProfile } = useAuth();
  const [locationData, setLocationData] = useState(null);
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [radius, setRadius] = useState(300);
  const [maxAccuracy, setMaxAccuracy] = useState(300);
  const [address, setAddress] = useState("");
  const [city, setCity] = useState("");
  const [state, setState] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [locatingGps, setLocatingGps] = useState(false);
  const [searching, setSearching] = useState(false);
  const [gpsAccuracy, setGpsAccuracy] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await collegeApi.getLocation();
        if (!active) return;
        setLocationData(res);
        setLat(res.latitude);
        setLng(res.longitude);
        setRadius(res.allowed_radius_meters || 300);
        setMaxAccuracy(res.max_gps_accuracy_meters || 150);
        setAddress(res.address || "");
        setCity(res.city || "");
        setState(res.state || "");
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Unable to load college location settings."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  const handleGeocodeSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setSearching(true);
    setError("");
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&addressdetails=1&limit=1&q=${encodeURIComponent(
        searchQuery.trim()
      )}`;
      const res = await fetch(url);
      const list = await res.json();
      if (!Array.isArray(list) || list.length === 0) {
        setError("Location not found on OpenStreetMap. Try a broader query or click directly on the map.");
        return;
      }
      const match = list[0];
      setLat(Number(Number(match.lat).toFixed(6)));
      setLng(Number(Number(match.lon).toFixed(6)));
      if (match.display_name) {
        setAddress(match.display_name.slice(0, 220));
      }
      const addrObj = match.address || {};
      const cityVal =
        addrObj.city || addrObj.town || addrObj.village || addrObj.municipality || addrObj.county || "";
      const stateVal = addrObj.state || "";
      if (cityVal && cityVal.trim().length >= 2) setCity(cityVal.trim().slice(0, 90));
      if (stateVal && stateVal.trim().length >= 2) setState(stateVal.trim().slice(0, 90));
      setSuccess("Map pin moved to search result. Click 'Save Location Settings' to apply.");
    } catch {
      setError("Address search is unavailable right now. Click on the map or enter coordinates directly.");
    } finally {
      setSearching(false);
    }
  };

  const persistLocationUpdate = async ({
    nextLat,
    nextLng,
    nextAddress,
    nextCity,
    nextState,
  }) => {
    const safeRadius = Math.min(5000, Math.max(50, Number(radius) || 300));
    const safeAccuracy = Math.min(1000, Math.max(20, Number(maxAccuracy) || 300));
    const cleanAddress = (nextAddress ?? address).trim();
    const cleanCity = (nextCity ?? city).trim();
    const cleanState = (nextState ?? state).trim();

    const updated = await collegeApi.updateLocation({
      latitude: Number(nextLat),
      longitude: Number(nextLng),
      allowed_radius_meters: safeRadius,
      max_gps_accuracy_meters: safeAccuracy,
      address: cleanAddress.length >= 3 ? cleanAddress : undefined,
      city: cleanCity.length >= 2 ? cleanCity : undefined,
      state: cleanState.length >= 2 ? cleanState : undefined,
    });
    setLocationData(updated);
    setLat(updated.latitude);
    setLng(updated.longitude);
    setRadius(updated.allowed_radius_meters);
    setMaxAccuracy(updated.max_gps_accuracy_meters);
    setAddress(updated.address || "");
    setCity(updated.city || "");
    setState(updated.state || "");
    await refreshProfile();
    return updated;
  };

  const handleUseCurrentGps = async () => {
    setError("");
    setSuccess("");
    setLocatingGps(true);
    try {
      const pos = await getBestEffortCurrentPosition();
      const nextLat = Number(pos.latitude.toFixed(6));
      const nextLng = Number(pos.longitude.toFixed(6));
      setLat(nextLat);
      setLng(nextLng);
      setGpsAccuracy(pos.accuracy != null ? Math.round(pos.accuracy) : null);

      const resolved = await reverseGeocodeCoords(nextLat, nextLng);
      const nextAddress = resolved?.address && resolved.address.length >= 3 ? resolved.address : address;
      const nextCity = resolved?.city && resolved.city.length >= 2 ? resolved.city : city;
      const nextState = resolved?.state && resolved.state.length >= 2 ? resolved.state : state;

      if (resolved?.address && resolved.address.length >= 3) setAddress(resolved.address);
      if (resolved?.city && resolved.city.length >= 2) setCity(resolved.city);
      if (resolved?.state && resolved.state.length >= 2) setState(resolved.state);

      const updated = await persistLocationUpdate({
        nextLat,
        nextLng,
        nextAddress,
        nextCity,
        nextState,
      });

      const accuracyText =
        pos.accuracy != null ? ` (±${Math.round(pos.accuracy)} m accuracy)` : "";
      const accHint =
        pos.accuracy != null && pos.accuracy > (updated.max_gps_accuracy_meters || 300)
          ? ` Note: your indoor device reported ±${Math.round(
              pos.accuracy
            )} m accuracy, which is higher than your ${Math.round(
              updated.max_gps_accuracy_meters || 300
            )} m limit — raise Max GPS Accuracy Limit above ${Math.round(
              pos.accuracy
            )} m if testing from this device.`
          : "";
      setSuccess(
        `Current GPS location updated & saved to Admin Dashboard: ${updated.latitude.toFixed(
          5
        )}, ${updated.longitude.toFixed(5)}${accuracyText} — ${updated.address}, ${updated.city}.${accHint}`
      );
    } catch (err) {
      setError(
        err?.response
          ? extractErrorMessage(err, "GPS coordinates were captured, but failed to save to server.")
          : err?.message ||
              "Could not read current GPS location. Please allow location access or click on the map."
      );
    } finally {
      setLocatingGps(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const updated = await persistLocationUpdate({
        nextLat: Number(lat),
        nextLng: Number(lng),
      });
      setSuccess(
        `Saved campus coordinates (${updated.latitude.toFixed(5)}, ${updated.longitude.toFixed(
          5
        )}) with a ${Math.round(updated.allowed_radius_meters)}m geofence radius.`
      );
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to update college location settings."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Loading campus geofence map..." />;
  }

  return (
    <div className="space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          <MapPin className="h-3.5 w-3.5" />
          Campus Geofence Configuration
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          College Location Settings
        </h1>
        <p className="text-sm text-sage-muted mt-1">
          Click anywhere on the map, search an address, or enter coordinates to configure your permitted campus radius (default 300 metres). Past submission snapshots remain preserved.
        </p>
      </div>

      {error && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-red-700 border-red-200 bg-red-50 text-sm">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-forest border-emerald-200 bg-emerald-50 text-sm">
          <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{success}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="eco-card p-5 lg:col-span-2 space-y-4">
          <form onSubmit={handleGeocodeSearch} className="flex flex-col sm:flex-row gap-2.5">
            <div className="relative flex-1">
              <Search className="h-4 w-4 text-sage-muted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search college name or street address..."
                className="eco-input pl-10"
              />
            </div>
            <button type="submit" disabled={searching} className="eco-btn-secondary text-xs shrink-0">
              {searching ? "Searching..." : "Locate on Map"}
            </button>
            <button
              type="button"
              disabled={locatingGps || saving}
              onClick={handleUseCurrentGps}
              className="eco-btn-primary text-xs shrink-0"
            >
              <Crosshair className="h-4 w-4" />
              {locatingGps ? "Updating GPS..." : "Use My GPS & Save"}
            </button>
          </form>

          <CollegeMap
            collegeLat={lat}
            collegeLng={lng}
            collegeName={locationData?.college_name || "Registered Campus"}
            radiusMeters={radius}
            selectable={true}
            onSelectLocation={({ latitude, longitude }) => {
              setLat(latitude);
              setLng(longitude);
              setSuccess("");
            }}
            heightClass="h-96"
          />

          <p className="text-xs text-sage-muted">
            Tip: Click anywhere on the map above to reposition your campus center marker.
          </p>
        </div>

        <form onSubmit={handleSave} className="eco-card p-6 space-y-4 h-fit">
          <h2 className="font-display text-lg font-bold text-ink">Geofence Parameters</h2>

          <div>
            <label htmlFor="loc-address" className="block text-xs font-semibold text-ink mb-1">
              Campus Address
            </label>
            <input
              id="loc-address"
              type="text"
              required
              minLength={3}
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="eco-input"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="loc-city" className="block text-xs font-semibold text-ink mb-1">
                City
              </label>
              <input
                id="loc-city"
                type="text"
                minLength={2}
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="eco-input"
              />
            </div>
            <div>
              <label htmlFor="loc-state" className="block text-xs font-semibold text-ink mb-1">
                State
              </label>
              <input
                id="loc-state"
                type="text"
                minLength={2}
                value={state}
                onChange={(e) => setState(e.target.value)}
                className="eco-input"
              />
            </div>
          </div>

          {locationData && (
            <div className="rounded-xl border border-sage-border bg-sage/35 px-3 py-2 text-[11px] text-sage-muted space-y-0.5">
              <p className="font-semibold text-ink">Saved on Admin Dashboard</p>
              <p className="font-mono">
                {formatCoords(locationData.latitude, locationData.longitude)}
                {gpsAccuracy != null ? ` · Last GPS fix ±${gpsAccuracy} m` : ""}
              </p>
              <p className="truncate">
                {locationData.address}, {locationData.city}, {locationData.state}
              </p>
            </div>
          )}

          <div>
            <label htmlFor="loc-lat" className="block text-xs font-semibold text-ink mb-1">
              College Latitude
            </label>
            <input
              id="loc-lat"
              type="number"
              step="0.000001"
              min="-90"
              max="90"
              required
              value={lat}
              onChange={(e) => setLat(e.target.value)}
              className="eco-input font-mono"
            />
          </div>

          <div>
            <label htmlFor="loc-lng" className="block text-xs font-semibold text-ink mb-1">
              College Longitude
            </label>
            <input
              id="loc-lng"
              type="number"
              step="0.000001"
              min="-180"
              max="180"
              required
              value={lng}
              onChange={(e) => setLng(e.target.value)}
              className="eco-input font-mono"
            />
          </div>

          <div>
            <label htmlFor="loc-radius" className="block text-xs font-semibold text-ink mb-1">
              Permitted GPS Radius (metres)
            </label>
            <input
              id="loc-radius"
              type="number"
              min="50"
              max="5000"
              step="10"
              required
              value={radius}
              onChange={(e) => setRadius(e.target.value)}
              className="eco-input"
            />
            <p className="text-[11px] text-sage-muted mt-1">
              Default is 300 metres. Students outside this circular perimeter cannot receive automatic approval.
            </p>
          </div>

          <div>
            <label htmlFor="loc-accuracy" className="block text-xs font-semibold text-ink mb-1">
              Max GPS Accuracy Limit (metres)
            </label>
            <input
              id="loc-accuracy"
              type="number"
              min="20"
              max="1000"
              step="10"
              required
              value={maxAccuracy}
              onChange={(e) => setMaxAccuracy(e.target.value)}
              className="eco-input"
            />
            <p className="text-[11px] text-sage-muted mt-1">
              Allows indoor/Wi-Fi fixes up to this accuracy tolerance (300 m recommended for laptops &amp; classrooms; 50–100 m for strict outdoor GPS).
            </p>
          </div>

          <button type="submit" disabled={saving} className="eco-btn-primary w-full py-3">
            <Save className="h-4 w-4" />
            <span>{saving ? "Saving Location..." : "Save Location Settings"}</span>
          </button>
        </form>
      </div>
    </div>
  );
}

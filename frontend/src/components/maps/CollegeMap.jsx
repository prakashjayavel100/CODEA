import { useEffect, useRef } from "react";
import L from "leaflet";

function makePinIcon(color, label) {
  return L.divIcon({
    className: "custom-eco-pin",
    html: `<div style="display:flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:9999px;background:${color};color:#fff;font-size:11px;font-weight:700;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,0.3);">${label}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -14],
  });
}

export default function CollegeMap({
  collegeLat,
  collegeLng,
  collegeName = "Registered College",
  radiusMeters = 300,
  beforePoint = null,
  afterPoint = null,
  selectable = false,
  onSelectLocation = null,
  heightClass = "h-72",
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const initialLat = Number(collegeLat) || 12.9716;
    const initialLng = Number(collegeLng) || 77.5946;

    const map = L.map(containerRef.current, {
      center: [initialLat, initialLng],
      zoom: 16,
      scrollWheelZoom: false,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const handleClick = (e) => {
      if (selectable && onSelectLocation) {
        onSelectLocation({
          latitude: Number(e.latlng.lat.toFixed(6)),
          longitude: Number(e.latlng.lng.toFixed(6)),
        });
      }
    };

    map.on("click", handleClick);
    return () => {
      map.off("click", handleClick);
    };
  }, [selectable, onSelectLocation]);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();

    const lat = Number(collegeLat);
    const lng = Number(collegeLng);
    if (Number.isNaN(lat) || Number.isNaN(lng)) return;

    const boundsPoints = [[lat, lng]];

    // College geofence circle
    L.circle([lat, lng], {
      radius: Number(radiusMeters) || 300,
      color: "#246B45",
      fillColor: "#78A95B",
      fillOpacity: 0.16,
      weight: 2,
    }).addTo(group);

    // College marker
    L.marker([lat, lng], { icon: makePinIcon("#246B45", "C") })
      .bindPopup(
        `<strong>${collegeName}</strong><br/>Allowed radius: ${Math.round(Number(radiusMeters) || 300)} m`
      )
      .addTo(group);

    if (beforePoint?.latitude != null && beforePoint?.longitude != null) {
      const bLat = Number(beforePoint.latitude);
      const bLng = Number(beforePoint.longitude);
      boundsPoints.push([bLat, bLng]);
      L.marker([bLat, bLng], { icon: makePinIcon("#D97706", "B") })
        .bindPopup(
          `<strong>Before Activity</strong><br/>${bLat.toFixed(5)}, ${bLng.toFixed(5)}${
            beforePoint.distance != null ? `<br/>Distance from campus: ${beforePoint.distance} m` : ""
          }`
        )
        .addTo(group);
    }

    if (afterPoint?.latitude != null && afterPoint?.longitude != null) {
      const aLat = Number(afterPoint.latitude);
      const aLng = Number(afterPoint.longitude);
      boundsPoints.push([aLat, aLng]);
      L.marker([aLat, aLng], { icon: makePinIcon("#0284C7", "A") })
        .bindPopup(
          `<strong>After Activity</strong><br/>${aLat.toFixed(5)}, ${aLng.toFixed(5)}${
            afterPoint.distance != null ? `<br/>Distance from campus: ${afterPoint.distance} m` : ""
          }`
        )
        .addTo(group);
    }

    if (boundsPoints.length > 1) {
      map.fitBounds(boundsPoints, { padding: [36, 36], maxZoom: 17 });
    } else {
      map.setView([lat, lng], 16);
    }
  }, [collegeLat, collegeLng, collegeName, radiusMeters, beforePoint, afterPoint]);

  return (
    <div className="space-y-2">
      <div
        ref={containerRef}
        className={`w-full ${heightClass} rounded-xl border border-sage-border overflow-hidden z-0`}
      />
      <div className="flex flex-wrap items-center gap-4 text-[11px] text-sage-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full bg-[#246B45] inline-block" />
          College ({Math.round(Number(radiusMeters) || 300)}m Geofence)
        </span>
        {beforePoint && (
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#D97706] inline-block" />
            Before Capture
          </span>
        )}
        {afterPoint && (
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-full bg-[#0284C7] inline-block" />
            After Capture
          </span>
        )}
      </div>
    </div>
  );
}

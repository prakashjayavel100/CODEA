import { useEffect, useState } from "react";
import { resolveAssetUrl } from "../../services/api";

function getInitials(name = "") {
  const parts = name
    .replace(/\(Demo\)/gi, "")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return "GS";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export default function Avatar({ name, src, size = "md", className = "" }) {
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [src]);

  const sizeMap = {
    sm: "h-8 w-8 text-xs",
    md: "h-10 w-10 text-sm",
    lg: "h-14 w-14 text-lg",
    xl: "h-20 w-20 text-2xl",
  };

  const resolved = resolveAssetUrl(src);
  const showImage = Boolean(resolved) && !imgError;

  if (showImage) {
    return (
      <img
        src={resolved}
        alt={name || "Student avatar"}
        onError={() => setImgError(true)}
        className={`${sizeMap[size] || sizeMap.md} rounded-full object-cover border border-sage-border bg-sage ${className}`}
      />
    );
  }

  return (
    <div
      aria-label={name || "Student avatar"}
      className={`${sizeMap[size] || sizeMap.md} rounded-full bg-forest text-white font-semibold flex items-center justify-center shrink-0 border border-forest-dark/15 ${className}`}
    >
      {getInitials(name)}
    </div>
  );
}

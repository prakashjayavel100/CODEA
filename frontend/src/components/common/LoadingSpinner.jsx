import { Leaf } from "lucide-react";

export default function LoadingSpinner({ label = "Loading..." }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      <div className="h-10 w-10 rounded-full bg-sage border border-sage-border flex items-center justify-center animate-pulse mb-3">
        <Leaf className="h-5 w-5 text-forest" />
      </div>
      <p className="text-sm font-medium text-sage-muted">{label}</p>
    </div>
  );
}

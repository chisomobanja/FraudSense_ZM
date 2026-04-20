export function Spinner({ size = 20 }: { size?: number }) {
  return (
    <div
      style={{ width: size, height: size }}
      className="border-2 border-elevated border-t-fraud rounded-full animate-spin"
    />
  );
}

export function PageLoader() {
  return (
    <div className="flex items-center justify-center h-64">
      <div className="text-center">
        <Spinner size={32} />
        <p className="text-text-muted text-sm mt-3">Loading...</p>
      </div>
    </div>
  );
}

export function ArchitecturalGrid() {
  return (
    <svg aria-hidden="true" viewBox="0 0 840 760" preserveAspectRatio="xMidYMid slice" className="grid-fade absolute inset-y-0 left-0 h-full w-[57%]">
      <defs>
        <pattern id="architectural-grid" width="80" height="80" patternUnits="userSpaceOnUse">
          <path d="M80 0H0V80" fill="none" stroke="var(--color-sage)" strokeOpacity="0.45" strokeWidth="1" />
          <circle cx="0" cy="0" r="1.5" fill="var(--color-sage)" fillOpacity="0.45" />
        </pattern>
        <linearGradient id="architectural-fade" x1="0" x2="1" y1="0" y2="1">
          <stop offset="0%" stopColor="var(--color-sage)" stopOpacity="0.45" />
          <stop offset="100%" stopColor="var(--color-base)" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect width="840" height="760" fill="url(#architectural-grid)" />
      <path d="M520 0V760M0 510H840" fill="none" stroke="url(#architectural-fade)" strokeWidth="1" />
    </svg>
  );
}

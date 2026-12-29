import { Search, Star, X } from "lucide-react";

const SEVERITIES = ["all", "critical", "high", "medium", "low"];
const STATUSES = ["all", "open", "investigating", "confirmed", "false_positive", "suppressed", "duplicate"];

const selectClass =
  "h-10 border border-line bg-void/80 px-2 font-mono text-xs uppercase text-cyan focus:border-cyan focus:outline-none";

function prettyStatus(value) {
  return value.replace(/_/g, " ");
}

/**
 * Analyst control bar: free-text search, severity and triage filters, and a
 * watchlist toggle. All filtering happens client-side in App so every panel
 * (grid, list, map) stays in sync.
 */
export default function FilterBar({
  filters,
  onChange,
  onClear,
  visibleCount,
  totalCount,
  watchlistCount,
}) {
  const update = (patch) => onChange({ ...filters, ...patch });
  const isFiltering =
    filters.query !== "" ||
    filters.severity !== "all" ||
    filters.status !== "all" ||
    filters.watchlistOnly;

  return (
    <section className="border border-line bg-void/70 px-4 py-3 shadow-panel backdrop-blur-md">
      <div className="flex flex-wrap items-center gap-3">
        <label className="relative flex min-w-[220px] flex-1 items-center">
          <Search size={15} className="pointer-events-none absolute left-3 text-slate-500" aria-hidden="true" />
          <span className="sr-only">Search alerts</span>
          <input
            type="search"
            value={filters.query}
            onChange={(event) => update({ query: event.target.value })}
            placeholder="Search user, alert id, city, country, or reason"
            className="h-10 w-full border border-line bg-void/80 pl-9 pr-3 font-mono text-xs text-white placeholder:text-slate-500 focus:border-cyan focus:outline-none"
          />
        </label>

        <label className="flex items-center gap-2">
          <span className="font-mono text-[11px] uppercase text-slate-400">Severity</span>
          <select
            aria-label="Filter by severity"
            value={filters.severity}
            onChange={(event) => update({ severity: event.target.value })}
            className={selectClass}
          >
            {SEVERITIES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2">
          <span className="font-mono text-[11px] uppercase text-slate-400">Status</span>
          <select
            aria-label="Filter by triage status"
            value={filters.status}
            onChange={(event) => update({ status: event.target.value })}
            className={selectClass}
          >
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {prettyStatus(value)}
              </option>
            ))}
          </select>
        </label>

        <button
          type="button"
          onClick={() => update({ watchlistOnly: !filters.watchlistOnly })}
          aria-pressed={filters.watchlistOnly}
          className={`inline-flex h-10 items-center gap-2 border px-3 font-mono text-xs uppercase transition ${
            filters.watchlistOnly
              ? "border-amber bg-amber/20 text-amber"
              : "border-line text-slate-300 hover:border-amber/60 hover:text-amber"
          }`}
        >
          <Star size={15} className={filters.watchlistOnly ? "fill-amber" : ""} />
          Watchlist ({watchlistCount})
        </button>

        {isFiltering && (
          <button
            type="button"
            onClick={onClear}
            className="inline-flex h-10 items-center gap-1 border border-line px-3 font-mono text-xs uppercase text-slate-300 transition hover:border-cyan hover:text-cyan"
          >
            <X size={14} />
            Clear
          </button>
        )}

        <div className="ml-auto font-mono text-xs text-cyan" aria-live="polite">
          {visibleCount}/{totalCount} alerts shown
        </div>
      </div>
    </section>
  );
}

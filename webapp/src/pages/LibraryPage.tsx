import { Package, Search, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { apiPost } from "../lib/api";

export default function LibraryPage() {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"footprint" | "symbol">("footprint");
  const [results, setResults] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<any>(null);
  const [error, setError] = useState("");
  const [filterPkg, setFilterPkg] = useState("");
  const detailRef = useRef<HTMLDivElement>(null);

  const search = useCallback(async () => {
    if (!query.trim()) return;
    setLoading(true);
    setSelected(null);
    setError("");
    const tool =
      mode === "footprint" ? "lib_find_footprint" : "lib_find_symbol";
    try {
      const res = await apiPost(`/api/v1/control/${tool}`, {
        query,
        limit: 50,
      });
      setResults(res?.data?.results || []);
      if (!res?.success) setError(res?.message || "Search failed");
    } catch (e) {
      setResults([]);
      setError(String(e));
    }
    setLoading(false);
  }, [query, mode]);

  const showDetail = useCallback((item: any) => {
    setSelected(item);
    setTimeout(
      () => detailRef.current?.scrollIntoView({ behavior: "smooth" }),
      100,
    );
  }, []);

  const filtered = results.filter((r: any) => {
    const name = `${r.library}:${r.name}`.toLowerCase();
    if (filterPkg && !name.includes(filterPkg.toLowerCase())) return false;
    return true;
  });

  useEffect(() => {
    if (query) search();
  }, [mode]);

  return (
    <div className="flex gap-4 h-full">
      {/* Main panel */}
      <div className="flex-1 min-w-0">
        <h1 className="text-2xl font-bold mb-4">Component Library</h1>

        {/* Mode + search */}
        <div className="flex gap-2 mb-3">
          {["footprint", "symbol"].map((m) => (
            <button
              key={m}
              onClick={() => setMode(m as any)}
              className={`px-3 py-1.5 rounded text-xs ${mode === m ? "bg-emerald-700 text-white" : "bg-gray-800 text-gray-400"}`}
            >
              {m === "footprint" ? "Footprints" : "Symbols"}
            </button>
          ))}
        </div>

        {/* Parametric filter bar */}
        <div className="flex gap-2 mb-3 flex-wrap">
          <div className="flex items-center gap-1">
            <Search className="w-3.5 h-3.5 text-gray-500" />
            <input
              className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1.5 text-xs w-48"
              placeholder={
                mode === "footprint"
                  ? "Search footprints..."
                  : "Search symbols..."
              }
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && search()}
            />
          </div>
          <input
            className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1.5 text-xs w-24"
            placeholder="Name filter"
            value={filterPkg}
            onChange={(e) => setFilterPkg(e.target.value)}
          />
          <button
            onClick={search}
            disabled={!query || loading}
            className="px-3 py-1.5 bg-emerald-700 hover:bg-emerald-600 disabled:bg-gray-700 text-white rounded text-xs"
          >
            Search
          </button>
        </div>

        {/* Results */}
        {loading && (
          <div className="text-gray-500 text-sm py-4">Searching...</div>
        )}
        {error && <div className="text-red-400 text-sm py-4">{error}</div>}
        {!loading && !error && filtered.length === 0 && query && (
          <div className="text-gray-500 text-sm py-4">
            No components found for "{query}"
          </div>
        )}
        {!loading && !query && (
          <div className="text-gray-500 text-sm py-4">
            Enter a search term above to browse the component library.
          </div>
        )}

        <div className="grid grid-cols-2 gap-2">
          {filtered.map((r: any) => {
            const id = `${r.library}:${r.name}`;
            const active =
              selected && `${selected.library}:${selected.name}` === id;
            return (
              <button
                key={id}
                onClick={() => showDetail(r)}
                className={`text-left bg-gray-900 border ${active ? "border-emerald-600" : "border-gray-800"} rounded-lg p-3 hover:border-gray-600 transition-colors`}
              >
                <div className="flex items-center gap-2">
                  <Package className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                  <span className="text-sm font-mono truncate">{r.name}</span>
                </div>
                <p className="text-xs text-gray-500 mt-1 truncate">
                  {r.library}
                </p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Detail panel */}
      {selected && (
        <div
          ref={detailRef}
          className="w-80 shrink-0 bg-gray-900 border border-gray-800 rounded-lg p-4 overflow-y-auto max-h-[calc(100vh-12rem)]"
        >
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-sm truncate">{selected.name}</h2>
            <button
              onClick={() => setSelected(null)}
              className="text-gray-500 hover:text-white p-1"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="space-y-2 text-xs">
            <div>
              <span className="text-gray-500">Library:</span>{" "}
              <span className="text-gray-200">{selected.library}</span>
            </div>
            <div>
              <span className="text-gray-500">KiCad name:</span>{" "}
              <span className="text-gray-200 font-mono break-all">
                {selected.library}:{selected.name}
              </span>
            </div>
            <p className="text-gray-500 pt-2">
              Manufacturer, stock, price and datasheet are not implemented.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

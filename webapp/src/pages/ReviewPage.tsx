import { Circle, RefreshCw, Send } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiGet, apiPost } from "../lib/api";

export default function ReviewPage() {
  const { id } = useParams<{ id: string }>();
  const [review, setReview] = useState<any>(null);
  const [annotations, setAnnotations] = useState<any[]>([]);
  const [comment, setComment] = useState("");
  const [sev, setSev] = useState("info");
  const [xMm, setXMm] = useState("0");
  const [yMm, setYMm] = useState("0");
  const [layer, setLayer] = useState("F.Cu");

  const refresh = useCallback(async () => {
    if (!id) return;
    try {
      const d = await apiGet(`/api/v1/review/${id}`);
      setReview(d.review);
      setAnnotations(d.annotations || []);
    } catch {}
  }, [id]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const addAnnotation = async () => {
    if (!comment.trim()) return;
    try {
      await apiPost(`/api/v1/review/${id}/annotate`, {
        x_mm: Number(xMm),
        y_mm: Number(yMm),
        layer,
        comment,
        severity: sev,
      });
      setComment("");
      refresh();
    } catch {}
  };

  const sevColor: Record<string, string> = {
    critical: "text-red-400",
    major: "text-amber-400",
    minor: "text-blue-400",
    info: "text-gray-400",
  };

  // Fit the plot to the annotations, at least 20 mm wide, same scale on both axes.
  const xs = annotations.map((a) => a.x_mm);
  const ys = annotations.map((a) => a.y_mm);
  const span = annotations.length
    ? Math.max(
        20,
        (Math.max(...xs) - Math.min(...xs)) * 1.4,
        (Math.max(...ys) - Math.min(...ys)) * 1.4 * 2,
      )
    : 20;
  const midX = xs.length ? (Math.max(...xs) + Math.min(...xs)) / 2 : 0;
  const midY = ys.length ? (Math.max(...ys) + Math.min(...ys)) / 2 : 0;

  return (
    <div data-testid="review-page" className="flex gap-4 h-full">
      {/* Board view */}
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between mb-4">
          <h1 className="text-2xl font-bold">
            {review?.board_name || "Design Review"}
          </h1>
          <button
            onClick={refresh}
            className="text-gray-400 hover:text-white p-1"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>

        {/* Annotation positions, to scale */}
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4 mb-4">
          <svg
            viewBox={`${midX - span / 2} ${midY - span / 4} ${span} ${span / 2}`}
            className="w-full h-64 bg-zinc-950 rounded"
          >
            {annotations.map((a) => (
              <g key={a.id}>
                <circle
                  cx={a.x_mm}
                  cy={a.y_mm}
                  r={span / 80}
                  fill="none"
                  stroke={
                    a.severity === "critical"
                      ? "#f87171"
                      : a.severity === "major"
                        ? "#fbbf24"
                        : "#60a5fa"
                  }
                  strokeWidth={span / 250}
                />
                <text
                  x={a.x_mm + span / 50}
                  y={a.y_mm + span / 150}
                  fill="#e2e8f0"
                  fontSize={span / 45}
                >
                  {a.comment.slice(0, 20)}
                </text>
              </g>
            ))}
          </svg>
          <div className="text-xs text-gray-500 mt-2">
            Annotation positions in board millimetres, to scale. The board
            itself is not drawn here; open it on the PCB page.
          </div>
        </div>

        {/* Add annotation */}
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold mb-3">Add Annotation</h3>
          <div className="grid grid-cols-4 gap-2 mb-2 text-xs">
            <input
              className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1.5"
              placeholder="X (mm)"
              type="number"
              value={xMm}
              onChange={(e) => setXMm(e.target.value)}
            />
            <input
              className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1.5"
              placeholder="Y (mm)"
              type="number"
              value={yMm}
              onChange={(e) => setYMm(e.target.value)}
            />
            <select
              value={layer}
              onChange={(e) => setLayer(e.target.value)}
              className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1.5"
            >
              <option>F.Cu</option>
              <option>B.Cu</option>
              <option>F.SilkS</option>
            </select>
            <select
              value={sev}
              onChange={(e) => setSev(e.target.value)}
              className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1.5"
            >
              <option value="info">Info</option>
              <option value="minor">Minor</option>
              <option value="major">Major</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <div className="flex gap-2">
            <input
              className="flex-1 bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-3 py-2 text-sm"
              placeholder="Annotation comment..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && addAnnotation()}
            />
            <button
              onClick={addAnnotation}
              disabled={!comment.trim()}
              className="bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 text-white rounded px-3 py-2"
            >
              <Send className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Sidebar */}
      <div className="w-72 shrink-0 space-y-4">
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold mb-2">AI Audit</h3>
          <p className="text-xs text-gray-500">
            Not implemented. Run the design rule check on the PCB page instead.
          </p>
        </div>

        {/* Annotation list */}
        <div className="bg-gray-900 border border-gray-800 rounded-lg p-4">
          <h3 className="text-sm font-semibold mb-3">
            Annotations ({annotations.length})
          </h3>
          {annotations.length === 0 ? (
            <p className="text-xs text-gray-500">No annotations yet.</p>
          ) : (
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {annotations.map((a) => (
                <div key={a.id} className="text-xs bg-gray-800 rounded p-2">
                  <div
                    className={`flex items-center gap-1 ${sevColor[a.severity] || "text-gray-400"}`}
                  >
                    <Circle className="w-2 h-2 fill-current" /> {a.severity}
                  </div>
                  <p className="text-gray-300 mt-1">{a.comment}</p>
                  <p className="text-gray-500 mt-0.5">
                    {a.x_mm}, {a.y_mm}mm on {a.layer}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

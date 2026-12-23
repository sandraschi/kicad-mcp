import { useEffect, useRef, useState } from "react";
import { API_BASE, apiPost } from "../lib/api";
import { useConnection } from "../store/connection";

export default function PcbViewer3D({
  boardName,
  onBoardChange,
}: {
  boardName: string;
  onBoardChange: (name: string) => void;
}) {
  const mountRef = useRef<HTMLDivElement>(null);
  const [boards, setBoards] = useState<string[]>([]);
  const [glbUrl, setGlbUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const connected = useConnection((s) => s.state === "connected");

  useEffect(() => {
    if (!connected) return;
    apiPost("/api/v1/board/preview", {})
      .then((d) => {
        if (d.boards) setBoards(d.boards.map((b: any) => b.name));
      })
      .catch((e) => setError(String(e)));
  }, [connected]);

  const loadBoard = async (name: string) => {
    onBoardChange(name);
    setError("");
    setGlbUrl(null);
    if (!name) return;
    setLoading(true);
    try {
      const r = await apiPost(
        `/api/v1/board/preview?file_name=${encodeURIComponent(name)}`,
      );
      if (r.success) setGlbUrl(`${API_BASE}${r.glb_url}`);
      else setError(r.error || "3D export failed");
    } catch (e) {
      setError(String(e));
    }
    setLoading(false);
  };

  useEffect(() => {
    if (!mountRef.current || !glbUrl) return;
    const el = mountRef.current;
    let controls: any,
      renderer: any,
      resizeObserver: any,
      animId = 0;

    async function init() {
      const THREE = await import("three");
      const OCMod: any = await import(
        "three/examples/jsm/controls/OrbitControls"
      );
      const OC = OCMod.OrbitControls;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x0a0a0f);

      const camera = new THREE.PerspectiveCamera(
        45,
        el.clientWidth / el.clientHeight,
        0.1,
        1000,
      );
      camera.position.set(80, 60, 80);

      renderer = new THREE.WebGLRenderer({ antialias: true });
      renderer.setSize(el.clientWidth, el.clientHeight);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
      renderer.shadowMap.enabled = true;
      el.appendChild(renderer.domElement);

      controls = new OC(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.dampingFactor = 0.05;
      controls.minDistance = 10;
      controls.maxDistance = 500;

      // Lights
      scene.add(new THREE.AmbientLight(0x404060, 0.6));
      const dir = new THREE.DirectionalLight(0xffffff, 1.5);
      dir.position.set(50, 80, 50);
      scene.add(dir);
      const dir2 = new THREE.DirectionalLight(0x8888ff, 0.4);
      dir2.position.set(-50, 30, -50);
      scene.add(dir2);

      // Load GLB
      try {
        const GLTFMod: any = await import(
          "three/examples/jsm/loaders/GLTFLoader"
        );
        const loader = new GLTFMod.GLTFLoader();
        const gltf = await new Promise<any>((resolve, reject) => {
          loader.load(glbUrl, resolve, undefined, reject);
        });
        gltf.scene.traverse((node: any) => {
          if (node.isMesh) {
            node.castShadow = true;
            node.receiveShadow = true;
          }
        });
        const box = new THREE.Box3().setFromObject(gltf.scene);
        const center = box.getCenter(new THREE.Vector3());
        gltf.scene.position.sub(center as any);
        const size = box.getSize(new THREE.Vector3()).length();
        if (size > 0) {
          // KiCad writes metres, so a board is only about 0.1 units wide.
          camera.position.set(size * 0.8, size * 0.8, size * 0.8);
          camera.near = size / 100;
          camera.far = size * 100;
          camera.updateProjectionMatrix();
          controls.minDistance = size / 10;
          controls.maxDistance = size * 10;
          controls.target.set(0, 0, 0);
        }
        scene.add(gltf.scene);
      } catch (e) {
        setError(`Could not load the 3D model: ${e}`);
      }

      function animate() {
        animId = requestAnimationFrame(animate);
        controls.update();
        renderer.render(scene, camera);
      }
      animate();

      resizeObserver = new ResizeObserver(() => {
        camera.aspect = el.clientWidth / el.clientHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(el.clientWidth, el.clientHeight);
      });
      resizeObserver.observe(el);
    }

    init();

    return () => {
      cancelAnimationFrame(animId);
      if (resizeObserver) resizeObserver.disconnect();
      if (controls) controls.dispose();
      if (renderer) {
        renderer.dispose();
        if (renderer.domElement?.parentElement === el)
          el.removeChild(renderer.domElement);
      }
    };
  }, [glbUrl]);

  return (
    <div>
      <div className="flex items-center gap-2 mb-2">
        <select
          value={boardName}
          onChange={(e) => loadBoard(e.target.value)}
          className="bg-zinc-800 text-zinc-100 border border-zinc-600 rounded px-2 py-1 text-xs flex-1"
        >
          <option value="">Select a board to preview...</option>
          {boards.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>
        {loading && (
          <span className="text-xs text-gray-500">Loading GLB...</span>
        )}
      </div>
      {error && <div className="px-3 pb-2 text-xs text-red-400">{error}</div>}
      <div
        ref={mountRef}
        className="w-full h-72 rounded-lg overflow-hidden bg-zinc-950"
      />
    </div>
  );
}

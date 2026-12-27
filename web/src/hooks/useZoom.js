import { useEffect, useRef, useState } from "react";
import { MAX, move, reveal, whole, zoom } from "../lib/zoom.js";

// Ctrl + scroll or a trackpad pinch zooms at the pointer, and dragging moves a zoomed map. A plain scroll still moves the page.
export function useZoom(box) {
  const svg = useRef(null);
  const drag = useRef(null);
  const [view, setView] = useState(() => whole(box));

  useEffect(() => {
    const node = svg.current;
    const onWheel = (e) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault(); // React's own wheel listener is passive and cannot stop the browser's page zoom
      const at = new DOMPoint(e.clientX, e.clientY).matrixTransform(node.getScreenCTM().inverse());
      const step = Math.max(-30, Math.min(30, e.deltaY)); // a mouse wheel sends far bigger steps than a trackpad
      setView((was) => zoom(box, was, Math.exp(-step / 100), [at.x, at.y]));
    };
    node.addEventListener("wheel", onWheel, { passive: false });
    return () => node.removeEventListener("wheel", onWheel);
  }, [box]);

  const handlers = {
    onPointerDown: (e) => (drag.current = { x: e.clientX, y: e.clientY, view, moved: false }),
    onPointerMove: (e) => {
      const from = drag.current;
      if (!from || !e.buttons || from.view.k === 1) return;
      const [dx, dy] = [from.x - e.clientX, from.y - e.clientY];
      if (!from.moved && Math.hypot(dx, dy) < 5) return;
      from.moved = true;
      svg.current.setPointerCapture(e.pointerId);
      const scale = svg.current.getScreenCTM().a;
      setView(move(box, from.view, dx / scale, dy / scale));
    },
    // The click that ends a drag must not choose a room.
    onClickCapture: (e) => drag.current?.moved && e.stopPropagation(),
  };

  return {
    svg,
    view,
    handlers,
    viewBox: [view.x, view.y, box[2] / view.k, box[3] / view.k].join(" "),
    canIn: view.k < MAX,
    canOut: view.k > 1,
    zoomBy: (times) => setView((was) => zoom(box, was, times)),
    reset: () => setView(whole(box)),
    show: (point) => setView((was) => reveal(box, was, point)),
  };
}

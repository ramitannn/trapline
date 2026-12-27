import { useEffect, useRef, useState } from "react";
import { MAX, move, reveal, whole, zoom } from "../lib/zoom.js";

// Scrolling over the map zooms at the pointer, and dragging moves it. Scrolling down on the whole map moves the page,
// so the map never traps the reader. One finger moves the page too, until the map is zoomed.
export function useZoom(box) {
  const svg = useRef(null);
  const drag = useRef(null);
  const [view, setView] = useState(() => whole(box));
  const zoomed = view.k > 1;
  const latest = useRef(view);
  latest.current = view;

  useEffect(() => {
    const node = svg.current;
    const onWheel = (e) => {
      const out = e.deltaY > 0;
      if (!e.deltaY || (out && latest.current.k === 1 && !e.ctrlKey)) return;
      e.preventDefault(); // React's own wheel listener is passive and cannot stop the page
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
      if (!from || !e.buttons || (e.pointerType === "touch" && !zoomed)) return;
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
    canOut: zoomed,
    canReset: zoomed || view.x !== box[0] || view.y !== box[1],
    zoomBy: (times) => setView((was) => zoom(box, was, times)),
    reset: () => setView(whole(box)),
    show: (point) => setView((was) => reveal(box, was, point)),
  };
}

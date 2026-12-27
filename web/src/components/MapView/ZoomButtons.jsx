// aria-disabled keeps the keyboard focus on a button that has reached its limit.
export default function ZoomButtons({ k, canIn, canOut, canReset, zoomBy, reset }) {
  return (
    <div className="zoom" role="group" aria-label="Map zoom">
      <button type="button" aria-label="Zoom out" aria-disabled={!canOut} onClick={() => zoomBy(1 / 1.5)}>
        &minus;
      </button>
      <button type="button" aria-label="Show the whole map" aria-disabled={!canReset} onClick={reset}>
        {Math.round(100 * k)}%
      </button>
      <button type="button" aria-label="Zoom in" aria-disabled={!canIn} onClick={() => zoomBy(1.5)}>
        +
      </button>
    </div>
  );
}

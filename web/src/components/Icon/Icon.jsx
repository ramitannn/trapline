import "./Icon.css";

// The project's own mark, drawn by us: two anchors with a wire between them. Always beside the name, so a screen reader skips it.
export default function Icon() {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3.5 4v16M20.5 4v16M3.5 12H8M16 12h4.5" />
      <path className="solid" d="M12 6.5l5.5 5.5-5.5 5.5L6.5 12z" />
    </svg>
  );
}

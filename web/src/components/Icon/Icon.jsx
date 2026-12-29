import "./Icon.css";

// Our own line drawings on a 24 by 24 grid, keyed by tool id, agent name or group name, and the project's own mark: the lines, then any solid parts. None is traced from game art.
const ICONS = {
  Trapline: ["M3.5 4v16M20.5 4v16M3.5 12H8M16 12h4.5", "M12 6.5l5.5 5.5-5.5 5.5L6.5 12z"],
  Agents: "M8.5 8a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0M5 20c0-4 3-6 7-6s7 2 7 6",
  Weapons: "M6 12a6 6 0 1 0 12 0a6 6 0 1 0-12 0M12 2.5v6M12 15.5v6M2.5 12h6M15.5 12h6",
  Killjoy: "M19.5 7.5a5 5 0 0 1-6.6 6.2L7 19.6a1.9 1.9 0 0 1-2.7-2.7l5.9-5.9a5 5 0 0 1 6.2-6.6L13.5 7.3l.6 2.6 2.6.6z",
  setup: ["M2 2.5h13V8h7v13.5H8.5V15H2z", "M4.7 8.7a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0M14.8 10.8h4.4v4.4h-4.4zM12.4 14.4l2.6 4.6H9.8z"],
  turret: ["M15 8.5h6.5M9.5 12v3.5M9.5 15.5L5 21M9.5 15.5L14 21", "M5 4h9a1.8 1.8 0 0 1 1.8 1.8v5.4A1.8 1.8 0 0 1 14 13H5a1.8 1.8 0 0 1-1.8-1.8V5.8A1.8 1.8 0 0 1 5 4z"],
  alarmbot: ["M7.5 15v-1.5a4.5 4.5 0 0 1 9 0V15zM7.5 13.5L4 12l-1.8 7M16.5 13.5L20 12l1.8 7M9 15l-1.8 2.2.6 3.8M15 15l1.8 2.2-.6 3.8M9.7 6a3.3 3.3 0 0 1 4.6 0M7.5 3.4a6.4 6.4 0 0 1 9 0", "M10.6 12.4a1.4 1.4 0 1 0 2.8 0a1.4 1.4 0 1 0-2.8 0"],
  nanoswarm: ["M9.5 10.5h5a2 2 0 0 1 2 2V19a2.5 2.5 0 0 1-2.5 2.5h-4A2.5 2.5 0 0 1 7.5 19v-6.5a2 2 0 0 1 2-2zM10 10.5v-3h4v3", "M7.5 14.5h9v3h-9zM10.8 3.2a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0M5.5 4.8a1.1 1.1 0 1 0 2.2 0a1.1 1.1 0 1 0-2.2 0M16.3 4.8a1.1 1.1 0 1 0 2.2 0a1.1 1.1 0 1 0-2.2 0M2.4 9a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0M19.2 9a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0M2.9 14.5a0.9 0.9 0 1 0 1.8 0a0.9 0.9 0 1 0-1.8 0M19.3 14.5a0.9 0.9 0 1 0 1.8 0a0.9 0.9 0 1 0-1.8 0"],
  operator: ["M15 13.2h7.5M22.5 12v2.4M9 9.5V12M12.8 9.5V12M18 13.2l-1.5 5M18 13.2l1.5 5", "M1 12.8L6.5 12H15v2.6h-4.4L9.6 18H7.2l.5-3L1.5 17.6zM6.2 6.6l2 .6h5.4l2-.6v3.4l-2-.6H8.2l-2 .6z"],
};

// Always beside its name, so a screen reader skips it.
export default function Icon({ name }) {
  const [lines, solid] = [ICONS[name]].flat();
  return lines ? (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={lines} />
      {solid && <path className="solid" d={solid} />}
    </svg>
  ) : null;
}

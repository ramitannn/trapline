import "./Icon.css";

// Our own line drawings on a 24 by 24 grid, keyed by tool id, agent name or group name. None is traced from game art.
const ICONS = {
  Agents: "M8.5 8a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0M5 20c0-4 3-6 7-6s7 2 7 6",
  Weapons: "M6 12a6 6 0 1 0 12 0a6 6 0 1 0-12 0M12 2.5v6M12 15.5v6M2.5 12h6M15.5 12h6",
  Killjoy: "M19.5 7.5a5 5 0 0 1-6.6 6.2L7 19.6a1.9 1.9 0 0 1-2.7-2.7l5.9-5.9a5 5 0 0 1 6.2-6.6L13.5 7.3l.6 2.6 2.6.6z",
  setup: "M9.5 5.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0M3 17.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0M16 17.5a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0M10.8 7.7l-4 7.6M13.2 7.7l4 7.6M8 17.5h8",
  turret: "M5.5 5h8a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 4 10.5v-4A1.5 1.5 0 0 1 5.5 5zM15 8.5h6.5M9.5 12v3.5M9.5 15.5L5 21M9.5 15.5L14 21",
  alarmbot: "M5 17a7 7 0 0 1 14 0zM10.5 14a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0M7.5 17v3M16.5 17v3M9.5 6.5a3.6 3.6 0 0 1 5 0M7 3.8a7.2 7.2 0 0 1 10 0",
  nanoswarm: "M12 2.5l8.2 4.75v9.5L12 21.5l-8.2-4.75v-9.5zM10.4 8.5a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0-3.2 0M7.2 14a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0-3.2 0M13.6 14a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0-3.2 0",
  operator: "M1.5 18.5V13H14v3H8zM14 14.5h8.5M11 16v3.5M5.5 8.5h9M10 8.5V13",
};

// Always beside its name, so a screen reader skips it.
export default function Icon({ name }) {
  return ICONS[name] ? (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  ) : null;
}

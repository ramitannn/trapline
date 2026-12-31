import { useEffect, useState } from "react";
import { clock } from "../../lib/findings.js";

const STEP = 50; // ms

// A play button and a slider for the seconds after the barriers drop. time is null while every kill shows at once.
// `speed` is times real time, `last` the button at the end: its name, whether it is on, and what it does.
export default function Playback({ time, end, title, going, speed, last, onTime }) {
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => onTime((t) => (t === null ? t : Math.min(end, t + (speed * STEP) / 1000))), STEP);
    return () => clearInterval(timer);
  }, [playing, end]);
  useEffect(() => {
    if (time === null || time >= end) setPlaying(false);
  }, [time, end]);

  const at = Math.floor(time ?? 0);
  const toggle = () => {
    if (!playing && (time === null || time >= end)) onTime(0);
    setPlaying(!playing);
  };
  return (
    <div className="playback" role="group" aria-label="Time after the barriers drop">
      <button type="button" className="play" aria-label={playing ? "Pause" : "Play"} onClick={toggle}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d={playing ? "M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" : "M8 5l11 7-11 7z"} />
        </svg>
      </button>
      <input type="range" min="0" max={end} step="1" value={at} aria-label="Seconds after the barriers drop" aria-valuetext={time === null ? "All kills" : `${at} seconds`} onChange={(e) => onTime(Number(e.target.value))} />
      <button type="button" className="all" aria-pressed={last.on} onClick={last.act}>
        {last.name}
      </button>
      <p>
        {title && <b>{title}. </b>}
        {time === null ? "Press play to see every round at once, from the moment the barriers drop." : `${at}s after the barriers drop (clock ${clock(at)}). ${going}`}
      </p>
    </div>
  );
}

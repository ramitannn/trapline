import { useEffect, useState } from "react";

// Loads the file that analysis/export_web.py writes. Returns { data, error }; both are null while loading.
export function useScouting() {
  const [state, setState] = useState({ data: null, error: null });
  useEffect(() => {
    const stop = new AbortController();
    fetch(`${import.meta.env.BASE_URL}data/scouting.json`, { signal: stop.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`status ${r.status}`))))
      .then((data) => setState({ data, error: null }))
      .catch((error) => stop.signal.aborted || setState({ data: null, error }));
    return () => stop.abort();
  }, []);
  return state;
}

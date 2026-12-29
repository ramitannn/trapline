import { useEffect, useState } from "react";

// Loads a file that analysis/export_web.py writes. Returns { data, error }; both are null while loading, and stay null without a name.
export function useData(name) {
  const [state, setState] = useState({});
  useEffect(() => {
    if (!name) return;
    const stop = new AbortController();
    fetch(`${import.meta.env.BASE_URL}data/${name}.json`, { signal: stop.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`status ${r.status}`))))
      .then((data) => setState({ name, data }))
      .catch((error) => stop.signal.aborted || setState({ name, error }));
    return () => stop.abort();
  }, [name]);
  return state.name === name ? { data: state.data || null, error: state.error || null } : { data: null, error: null };
}

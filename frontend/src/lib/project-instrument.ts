export const PROJECT_INSTRUMENTS = ["gravity", "mt", "profiles", "waveform", "joint", "magnetic-flightline"] as const;
export type ProjectInstrument = typeof PROJECT_INSTRUMENTS[number];

export function projectInstrument(value: string | null): ProjectInstrument {
  return PROJECT_INSTRUMENTS.find(item => item === value) ?? "gravity";
}

export function withProjectInstrument(current: URLSearchParams, instrument: ProjectInstrument): URLSearchParams {
  const next = new URLSearchParams(current);
  if (instrument === "gravity") next.delete("instrument");
  else next.set("instrument", instrument);
  return next;
}

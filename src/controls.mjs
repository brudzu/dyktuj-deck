// Steam Deck HID button bank, report bytes 9.7, 10.0, 13.1 and 13.2.
// Raw input observation only. A mapping in Steam Input still reaches the game.
export function pressed(packet, key) {
  switch (key) {
    case "L4": return Boolean(packet.ulUpperButtons & (1 << 9));
    case "R4": return Boolean(packet.ulUpperButtons & (1 << 10));
    case "L5": return Boolean(packet.ulButtons & (1 << 15));
    case "R5": return Boolean(packet.ulButtons & (1 << 16));
    default: return false;
  }
}

export function buttonHandler(onAction, clock = globalThis) {
  const keys = new Map();
  function clear() {
    keys.forEach(v => clock.clearTimeout(v.timer));
    keys.clear();
  }
  function handle(packets, prefs) {
    for (const packet of packets) {
      for (const action of ["recordKey", "shotKey"]) {
        const id = packet.unControllerIndex + "-" + action;
        const down = pressed(packet, prefs[action]);
        const key = keys.get(id);
        if (!down && key) {
          clock.clearTimeout(key.timer);
          keys.delete(id);
        }
        if (down && !key) {
          const state = {timer: undefined};
          keys.set(id, state);
          if (action === "recordKey" && prefs.hold)
            state.timer = clock.setTimeout(() => onAction(action), 500);
          else onAction(action);
        }
      }
    }
  }
  return {handle, clear};
}

export function timeline(note) {
  // At equal timestamps, show the frame just above the corresponding phrase.
  return [...note.shots, ...note.segments].sort((a, b) => a.ms - b.ms);
}

export function duration(ms) {
  const t = Math.floor(ms / 1000);
  return [Math.floor(t / 60), t % 60].map(n => String(n).padStart(2, "0")).join(":");
}

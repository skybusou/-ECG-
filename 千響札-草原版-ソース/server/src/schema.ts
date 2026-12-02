// No database tables. The commentary mechanism's tables (game_state,
// commentaries, commentary_requests, commentary_spawn_guard) were
// dropped by the remove_commentary_tables migration when the whole
// Muse commentary system — panel, requests, preparation, and the
// commentary-only interval auto-save — was removed from this artifact.
// The game keeps no server-side state.

export {};

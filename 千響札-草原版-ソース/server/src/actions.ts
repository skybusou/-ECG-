// This artifact publishes no server actions. The Muse commentary
// mechanism that used to live here (commentary display, tap-to-request,
// event-driven preparation with its spawn safety guards, and the
// commentary-only interval auto-save) has been removed entirely: the
// game runs fully in the client engine, and the board, animation, and
// log carry the whole match. The tables it used are dropped by the
// remove_commentary_tables migration.

import type { ActionsModule } from "@hatch/space-sdk";

export const Actions = {} satisfies ActionsModule;

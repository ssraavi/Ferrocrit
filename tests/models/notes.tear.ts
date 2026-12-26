/** Overlapping writes keep every note and vote they confirmed. */
import {
  assert, choice, expect, g, generated, host, test, type Choice,
} from "@anomaly/tear/mbt";
import { Server, type Note, type Reply } from "./server";

type Act =
  | { op: "create"; title: string }
  | { op: "vote" | "remove" | "get"; id: number };
interface Snap { notes: Note[]; count: number }
/** Votes confirmed per note; the server only shows the totals. */
interface State { votes: Record<string, number> }

function send(server: Server, act: Act): Promise<Reply> {
  switch (act.op) {
    case "create":
      return server.call(
        "POST", "/notes", JSON.stringify({ title: act.title }),
      );
    case "vote": return server.call("POST", `/notes/${act.id}/vote`);
    case "remove": return server.call("DELETE", `/notes/${act.id}`);
    case "get": return server.call("GET", `/notes/${act.id}`);
  }
}

const app = host<Server, Act, Reply, Snap>({
  open: () => Server.start(),
  act: send,
  observe: async (server) => ({
    notes: await server.notes(),
    count: (await server.call("GET", "/count")).json as number,
  }),
  close: (server) => server.stop(),
});

const id = g.int(1, 4);

export default test<Act, State, { app: typeof app }>({
  id: "notes",
  maxSteps: 10,
  concurrency: 4,
  hosts: { app },
  state: () => ({ votes: {} }),
  choices(): Choice<Act>[] {
    return [
      generated("create", g.object({
        op: g.constant("create" as const),
        title: g.element(["a", "b", "c", "é"]),
      }), 3),
      generated("vote", g.object({ op: g.constant("vote" as const), id }), 3),
      generated("remove", g.object({
        op: g.constant("remove" as const), id,
      })),
      generated("get", g.object({ op: g.constant("get" as const), id })),
    ];
  },
  act(w, act) {
    w.hosts.app.send(act);
  },
  reply(w, sent, raw) {
    const act = sent.action;
    const { status, json } = raw as Reply;
    const known = { create: [201, 409], vote: [200], remove: [200],
      get: [200, 404] }[act.op];
    assert(known.includes(status), `${act.op}-status`, `got ${status}`);
    if (act.op === "create" && status === 201) {
      expect((json as Note).title, "created-title").toEqual(act.title);
    }
    if (act.op === "vote") {
      const key = String(act.id);
      w.state.votes[key] = (w.state.votes[key] ?? 0) + (json as number);
    }
    if (act.op === "get" && status === 200) {
      expect((json as Note).id, "got-id").toEqual(act.id);
    }
  },
  check(w) {
    const { notes, count } = w.snapshots.app;
    expect(count, "count-matches-list").toEqual(notes.length);
    const titles = new Set(notes.map((note) => note.title));
    expect(titles.size, "titles-unique").toEqual(notes.length);
    for (const note of notes) {
      const confirmed = w.state.votes[String(note.id)] ?? 0;
      expect(note.votes, "votes-kept").toEqual(confirmed);
    }
  },
});

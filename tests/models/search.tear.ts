/** Lookups and pages return exactly the notes they describe. */
import {
  assert, expect, g, generated, host, knownBug, test, type Choice,
} from "@anomaly/tear/mbt";
import { Server, type Note, type Reply } from "./server";

type Lookup = "contains" | "icontains" | "starts" | "ends";
interface Find {
  op: "list" | "count" | "first";
  lookup: Lookup;
  needle: string | null;
  limit: string | null;
  offset: string | null;
}
type Act = { op: "create"; title: string } | Find;
interface Snap { notes: Note[] }

/** What each lookup means, on ASCII letters. */
const MATCHES: Record<Lookup, (title: string, needle: string) => boolean> = {
  contains: (title, needle) => title.includes(needle),
  icontains: (title, needle) =>
    title.toLowerCase().includes(needle.toLowerCase()),
  starts: (title, needle) => title.startsWith(needle),
  ends: (title, needle) => title.endsWith(needle),
};

/** Whether a page bound exceeds what SQLite can hold. */
function tooLarge(bound: string | null): boolean {
  return bound !== null && BigInt(bound) >= 2n ** 63n;
}

function target(find: Find): string {
  const query = new URLSearchParams({ lookup: find.lookup });
  for (const key of ["needle", "limit", "offset"] as const) {
    const value = find[key];
    if (value !== null) query.set(key, value);
  }
  const path = find.op === "list" ? "/notes" : `/${find.op}`;
  return `${path}?${query}`;
}

const app = host<Server, Act, Reply, Snap>({
  open: () => Server.start(),
  act: (server, act) => act.op === "create"
    ? server.call("POST", "/notes", JSON.stringify({ title: act.title }))
    : server.call("GET", target(act)),
  observe: async (server) => ({ notes: await server.notes() }),
  close: (server) => server.stop(),
});

// Wildcards, quotes, a backslash, two-unit characters and a NUL.
const PIECES = ["a", "A", "ab", "%", "_", "\\", "'", "é", "😀", "\0", " "];
const text = g.element([...PIECES, "a%b", "a_b", "aéb", "x\0y", "😀a"]);
const bound = g.option(g.element([
  "0", "1", "2", "9223372036854775807", "9223372036854775808",
  "18446744073709551615",
]));

export default test<Act, Record<string, never>, { app: typeof app }>({
  id: "search",
  maxSteps: 8,
  hosts: { app },
  state: () => ({}),
  choices(): Choice<Act>[] {
    return [
      generated("create", g.object({
        op: g.constant("create" as const), title: text,
      })),
      generated("find", g.object({
        op: g.element(["list", "count", "first"] as const),
        lookup: g.element(
          ["contains", "icontains", "starts", "ends"] as const,
        ),
        needle: g.option(text),
        limit: bound,
        offset: bound,
      })),
    ];
  },
  act(w, act) {
    w.hosts.app.send(act);
  },
  reply(w, sent, raw) {
    const act = sent.action;
    const { status, json } = raw as Reply;
    if (act.op === "create") {
      assert([201, 409].includes(status), "create-status", `got ${status}`);
      return;
    }
    if (status === 500 && [act.limit, act.offset].some(tooLarge)) {
      knownBug("page-above-i64");
    }
    expect(status, "find-status").toEqual(200);
    const { needle } = act;
    const matching = (w.snapshots.app?.notes ?? []).filter(
      (note) => needle === null || MATCHES[act.lookup](note.title, needle),
    );
    const from = Number(act.offset ?? 0);
    const page = matching.slice(from, from + Number(act.limit ?? Infinity));
    const expected = {
      list: page, count: page.length, first: page[0] ?? null,
    }[act.op];
    if (JSON.stringify(json) === JSON.stringify(expected)) return;
    if (act.op === "first" && act.limit === "0") {
      knownBug("first-ignores-limit-zero");
    }
    const texts = [needle ?? "", ...matching.map((note) => note.title)];
    if (act.lookup === "icontains" && texts.some((t) => t.includes("\0"))) {
      knownBug("icontains-stops-at-nul");
    }
    expect(json, `${act.op}-result`).toEqual(expected);
  },
});
